#!/usr/bin/env python3
"""Owner-authorized single-file upload into an existing service session.

The host stages one file inside the private session directory and submits an
``upload-file`` request.  The camera receives it through the backend's verified
transfer (Jiritsu SET_FILE2, the same path used for the temporary root loader),
so a tens-of-kilobytes file costs one USB transfer instead of hundreds of
200-character shell commands.

Scope is deliberately narrow:

* destination must be a simple file (optionally in one subdirectory) under
  ``/setting/zv*/`` (e.g. ``/setting/zvc/``, ``/setting/zvm/``) — the
  project-data directories used by on-camera plugins;
* payload is 1..65536 bytes, checked against the host-provided SHA-256;
* the staged copy is read back from the camera and compared byte for byte;
* write mode must be enabled on the session.

The action never accepts an arbitrary path and never follows a symlink; the
client removes its own staged host copy.
"""
import hashlib
import re
from pathlib import Path

import zve10_common as common

MAX_BYTES = 65536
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

    if jiritsu:
        from zve10_jiritsu import upload_verified

        temporary = ram + "/upload-" + request["source"][:-4]
        upload_verified(camera, temporary, data)
        command = (
            "busybox cp %s %s && busybox chmod %s %s && busybox rm -f %s"
            % (common.shquote(temporary), common.shquote(dest), mode,
               common.shquote(dest), common.shquote(temporary))
        )
    else:
        # 2.02 terminal backend: one FileControl WRITE (pFunc 0xff01, cmd 1)
        # carries the whole file, instead of hundreds of shell chunks.
        camera.writeFile(dest, data)
        command = "busybox chmod %s %s" % (mode, common.shquote(dest))
    result = common.command(camera.dev, "upload", command, 60)
    if result["exit_code"]:
        raise RuntimeError("camera write failed: " + result.get("output", "").strip())
    _, readback = common.read_path(camera, dest)
    if readback != data:
        raise RuntimeError("upload readback mismatch; stop and review the file")
    return {
        "action": "upload-file",
        "dest": dest,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "mode": mode,
        "readback": True,
    }
