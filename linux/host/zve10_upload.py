#!/usr/bin/env python3
"""Owner-authorized single-file upload into an existing service session.

The host stages one file inside the private session directory and submits an
``upload-file`` request.  The camera receives it through the backend's verified
transfer (Jiritsu SET_FILE2 in <=60 KiB chunks, or FileControl WRITE on the
2.02 terminal backend), stages into a sibling temporary file under
``/setting/zv*/``, verifies whole-file integrity before atomic ``mv``
promotion, and reads the final file back to compare byte for byte.

Scope is deliberately narrow:

* destination must be a simple file (optionally in one subdirectory) under
  ``/setting/zv*/`` (e.g. ``/setting/zvc/``, ``/setting/zvm/``) — the
  project-data directories used by on-camera plugins;
* payload is 1..1048576 bytes (1 MiB), transferred in <=60 KiB verified chunks;
* host checks the staged payload against the provided SHA-256;
* multi-chunk uploads also verify the camera-side SHA-256 before atomic ``mv``;
* the final file is read back from the camera and compared byte for byte;
* write mode must be enabled on the session.

The action never accepts an arbitrary path and never follows a symlink; the
client removes its own staged host copy.
"""
import hashlib
import re
from pathlib import Path

import zve10_common as common

CHUNK_BYTES = 60 * 1024
MAX_BYTES = 1024 * 1024
SINGLE_READBACK_LIMIT = 256 * 1024
DEST_RE = re.compile(
    r"/setting/zv[a-z0-9_-]{1,14}/(?:[A-Za-z0-9][A-Za-z0-9._-]{0,63}/)?[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
)
TOKEN_RE = re.compile(r"[0-9a-f]{32}\.bin")
SHA_RE = re.compile(r"[0-9a-f]{64}")
MODES = ("600", "644", "755")


def _validate(request, session: Path):
    dest = request.get("dest")
    if not isinstance(dest, str) or len(dest) > 160 or not DEST_RE.fullmatch(dest):
        raise ValueError("dest must be a simple file under /setting/zv*/")
    if any(part in (".", "..") for part in dest.split("/")):
        raise ValueError("dest must not contain dot segments")
    mode = request.get("mode", "644")
    if mode not in MODES:
        raise ValueError("mode must be 600, 644 or 755")
    source = request.get("source")
    if not isinstance(source, str) or not TOKEN_RE.fullmatch(source):
        raise ValueError("invalid upload token")
    digest = request.get("sha256")
    if not isinstance(digest, str) or not SHA_RE.fullmatch(digest.lower()):
        raise ValueError("sha256 must be 64 hex characters")
    uploads = session / "uploads"
    if uploads.is_symlink() or not uploads.is_dir():
        raise ValueError("session upload directory is missing")
    staged = uploads / source
    if staged.is_symlink() or not staged.is_file():
        raise ValueError("staged upload payload is missing")
    data = staged.read_bytes()
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("upload size must be 1..%d bytes" % MAX_BYTES)
    if hashlib.sha256(data).hexdigest() != digest.lower():
        raise ValueError("upload sha256 mismatch")
    return dest, mode, data


def _run_checked(camera, command: str, timeout: int = 60) -> str:
    result = common.command(camera.dev, "upload", command, timeout)
    if result["exit_code"]:
        raise RuntimeError("camera write failed: " + result.get("output", "").strip())
    return result.get("output", "")


def _best_effort_rm(camera, *paths: str) -> None:
    targets = " ".join(common.shquote(p) for p in paths if p)
    if not targets:
        return
    try:
        common.command(camera.dev, "upload-cleanup", "busybox rm -f " + targets, 30)
    except Exception:  # noqa: BLE001
        pass


def _verify_staged_sha(camera, staged_path: str, expected_sha: str) -> None:
    out = _run_checked(camera, "busybox sha256sum " + common.shquote(staged_path)).strip()
    if not re.fullmatch(r"[0-9a-f]{64}\s+\S+", out) or out.split()[0] != expected_sha:
        raise RuntimeError("staged upload sha256 mismatch; destination untouched")


def dispatch(camera, request, session: Path, write_mode: bool, backend):
    try:
        if request.get("action") != "upload-file":
            raise ValueError("Unknown upload action")
        if not write_mode:
            raise ValueError("upload-file requires --owner-authorized-write")
        ram = getattr(backend, "ram", None) if backend is not None else None
        jiritsu = isinstance(ram, str) and ram.startswith("/tmp_network/zve10-")
        if not jiritsu and getattr(camera, "writeFile", None) is None:
            raise ValueError("upload-file is not supported by this backend")
        dest, mode, data = _validate(request, Path(session))
    except ValueError as exc:
        # A rejected request is a caller error, not an unknown camera state:
        # answer it without tearing down the authenticated session.
        return {"action": "upload-file", "error": str(exc)}

    token = request["source"][:-4]
    expected_sha = hashlib.sha256(data).hexdigest()
    tmp_dest = dest + ".zvu-" + token[:8]
    chunks = [data[i:i + CHUNK_BYTES] for i in range(0, len(data), CHUNK_BYTES)]

    if jiritsu:
        from zve10_jiritsu import upload_verified

        temporary = ram + "/upload-" + token
        if len(chunks) == 1:
            upload_verified(camera, temporary, chunks[0])
            command = (
                "busybox cp %s %s && busybox chmod %s %s && busybox mv -f %s %s && busybox rm -f %s"
                % (common.shquote(temporary), common.shquote(tmp_dest), mode,
                   common.shquote(tmp_dest), common.shquote(tmp_dest),
                   common.shquote(dest), common.shquote(temporary))
            )
            try:
                _run_checked(camera, command)
            except Exception:
                _best_effort_rm(camera, temporary, tmp_dest)
                raise
        else:
            fast_poll = False
            try:
                _run_checked(camera, "sleep 0.01 && ZV_POLL=0.02")
                fast_poll = True
                _run_checked(camera, "busybox rm -f " + common.shquote(tmp_dest))
                for index, chunk in enumerate(chunks):
                    upload_verified(camera, temporary, chunk)
                    if index == 0:
                        step = "busybox cp %s %s && busybox rm -f %s" % (
                            common.shquote(temporary), common.shquote(tmp_dest),
                            common.shquote(temporary),
                        )
                    else:
                        step = "busybox cat %s >> %s && busybox rm -f %s" % (
                            common.shquote(temporary), common.shquote(tmp_dest),
                            common.shquote(temporary),
                        )
                    _run_checked(camera, step)
                _verify_staged_sha(camera, tmp_dest, expected_sha)
                _run_checked(
                    camera,
                    "busybox chmod %s %s && busybox mv -f %s %s"
                    % (mode, common.shquote(tmp_dest), common.shquote(tmp_dest),
                       common.shquote(dest)),
                )
            except Exception:
                _best_effort_rm(camera, temporary, tmp_dest)
                raise
            finally:
                if fast_poll:
                    try:
                        common.command(camera.dev, "upload-poll", "ZV_POLL=1", 30)
                    except Exception:  # noqa: BLE001
                        pass
    else:
        # 2.02 terminal backend: FileControl WRITE (pFunc 0xff01, cmd 1).
        chunk_tmp = dest + ".zvc-" + token[:8]
        try:
            if len(chunks) == 1:
                camera.writeFile(tmp_dest, chunks[0])
            else:
                _run_checked(camera, "busybox rm -f %s %s" % (
                    common.shquote(tmp_dest), common.shquote(chunk_tmp),
                ))
                for index, chunk in enumerate(chunks):
                    camera.writeFile(chunk_tmp, chunk)
                    if index == 0:
                        step = "busybox mv -f %s %s" % (
                            common.shquote(chunk_tmp), common.shquote(tmp_dest),
                        )
                    else:
                        step = "busybox cat %s >> %s && busybox rm -f %s" % (
                            common.shquote(chunk_tmp), common.shquote(tmp_dest),
                            common.shquote(chunk_tmp),
                        )
                    _run_checked(camera, step)
                _verify_staged_sha(camera, tmp_dest, expected_sha)
            _run_checked(
                camera,
                "busybox chmod %s %s && busybox mv -f %s %s"
                % (mode, common.shquote(tmp_dest), common.shquote(tmp_dest),
                   common.shquote(dest)),
            )
        except Exception:
            _best_effort_rm(camera, chunk_tmp, tmp_dest)
            raise

    if jiritsu and len(data) > SINGLE_READBACK_LIMIT and hasattr(backend, "read_regular_chunks"):
        readback = backend.read_regular_chunks(dest, len(data), chunk_kib=256)
    else:
        _, readback = common.read_path(camera, dest)
    if readback != data:
        raise RuntimeError("upload readback mismatch; stop and review the file")
    return {
        "action": "upload-file",
        "dest": dest,
        "bytes": len(data),
        "chunks": len(chunks),
        "sha256": expected_sha,
        "mode": mode,
        "readback": True,
    }
