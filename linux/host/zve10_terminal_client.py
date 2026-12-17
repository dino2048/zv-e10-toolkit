#!/usr/bin/env python3
"""Client for the owner-authorized service terminal.

Start the server first with ``scripts/run_terminal.sh`` (one administrator
popup), then run this client in another terminal:

    .venv/bin/python host/zve10_terminal_client.py

The server writes a pointer to ``session/latest.txt``.  Commands are
single-line ASCII.  In the default read-only mode the server enforces a small
allow-list; ``--owner-authorized-write`` must be passed to the server to lift
it.  ``exit`` or ``quit`` closes the session.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

import zve10_common as common


def resolve(session_arg: str | None) -> Path:
    if session_arg:
        return Path(session_arg).resolve()
    pointer = common.ROOT / "session" / "latest.txt"
    if not pointer.is_file():
        raise SystemExit("no session pointer; run scripts/run_terminal.sh first")
    return Path(pointer.read_text(encoding="utf-8").strip()).resolve()


def read_state(session: Path) -> dict:
    path = session / "state.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_request(request_json=None, request_file=None) -> dict:
    """Read one JSON object; utf-8-sig also accepts PowerShell 5 UTF-8 files."""
    if (request_json is None) == (request_file is None):
        raise ValueError('Choose exactly one JSON request or --request-file')
    text = (Path(request_file).read_text(encoding='utf-8-sig')
            if request_file is not None else request_json)
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError('Request must be a JSON object')
    return payload


def submit(session: Path, payload: dict, timeout: float = 45.0) -> dict:
    if not isinstance(payload, dict):
        raise ValueError('Request must be a JSON object')
    name = uuid.uuid4().hex + ".json"
    temp = session / "requests" / ("." + name + ".tmp")
    temp.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    temp.replace(session / "requests" / name)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = session / "responses" / name
        if response.is_file():
            return json.loads(response.read_text(encoding="utf-8"))
        state = read_state(session)
        if state.get("state") in ("closed", "failed"):
            detail = state.get("error") or state.get("close_reason") or ""
            return {"error": "session ended (%s): %s" % (state.get("state"), detail)}
        time.sleep(0.15)
    return {"error": "timed out waiting for the camera"}


def stage_upload(session: Path, source: Path, dest: str, mode: str,
                 timeout: float = 45.0) -> dict:
    """Place one local file in the private session and ask the camera to store it.

    Only the session directory is used as the host staging area; the server
    validates the destination and reads the payload back before answering.
    """
    data = Path(source).read_bytes()
    if not 0 < len(data) <= 1048576:
        raise ValueError('upload size must be 1..1048576 bytes')
    uploads = session / 'uploads'
    uploads.mkdir(mode=0o700, exist_ok=True)
    name = uuid.uuid4().hex + '.bin'
    staged = uploads / name
    staged.write_bytes(data)
    try:
        os.chmod(staged, 0o600)
    except OSError:
        pass
    try:
        return submit(session, {
            'action': 'upload-file',
            'source': name,
            'dest': dest,
            'sha256': hashlib.sha256(data).hexdigest(),
            'mode': mode,
        }, timeout)
    finally:
        try:
            staged.unlink()
        except OSError:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session-dir", help="session directory (default: session/latest.txt)")
    requests = parser.add_mutually_exclusive_group()
    requests.add_argument("--request-json", help="submit one structured action and exit")
    requests.add_argument('--request-file', type=Path, help='read one UTF-8 JSON request file')
    parser.add_argument("--timeout", type=float, default=45.0)
    requests.add_argument('--cancel-backup', action='store_true',
                        help='request cancellation at the next data-block boundary')
    requests.add_argument('--upload-file', type=Path,
                        help='upload one local file (1..1048576 bytes) through the session')
    parser.add_argument('--upload-dest',
                        help='camera path for --upload-file, e.g. /setting/zvc/file.bin')
    parser.add_argument('--upload-mode', choices=('600', '644', '755'), default='644',
                        help='file mode for the uploaded file (default: 644)')
    args = parser.parse_args()
    if (args.upload_file is None) != (args.upload_dest is None):
        parser.error('--upload-file and --upload-dest must be used together')
    payload = None
    if args.request_json is not None or args.request_file is not None:
        try:
            payload = load_request(args.request_json, args.request_file)
        except (OSError, ValueError) as exc:
            parser.error('Invalid request: ' + str(exc))
    session = resolve(args.session_dir)
    if args.cancel_backup:
        state = read_state(session)
        if state.get('action') != 'raw-backup' or state.get('state') != 'executing':
            raise SystemExit('No executing raw backup in this session')
        marker = session / 'cancel-backup'
        with marker.open('x') as stream:
            stream.write('cancel\n')
        print('Cancellation requested; wait for the backup result and cleanup.')
        return

    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        state = read_state(session)
        if state.get("state") == "ready":
            break
        if state.get("state") in ("closed", "failed"):
            raise SystemExit("session unavailable: " + json.dumps(state, ensure_ascii=False))
        time.sleep(0.5)
    else:
        raise SystemExit("session was not ready within 60 seconds")

    if args.upload_file is not None:
        try:
            result = stage_upload(session, args.upload_file, args.upload_dest,
                                  args.upload_mode, args.timeout)
        except (OSError, ValueError) as exc:
            raise SystemExit('upload failed before submission: ' + str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if "error" in result or "refused" in result:
            raise SystemExit(1)
        return

    if payload is not None:
        result = submit(session, payload, timeout=args.timeout)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if "error" in result or "refused" in result:
            raise SystemExit(1)
        return

    state = read_state(session)
    print("connected; mode: " + ("read-write" if state.get("write_mode") else "read-only"),
          flush=True)
    print("commands are single-line ASCII; 'exit' closes the session", flush=True)

    while True:
        try:
            line = input("zve10:/ # ")
        except EOFError:
            line = "exit"
        except KeyboardInterrupt:
            print()
            submit(session, {"action": "close"})
            print("close request sent")
            break
        line = line.strip()
        if not line:
            continue
        if line in ("exit", "quit"):
            submit(session, {"action": "close"})
            print("session closed")
            break
        response = submit(session, {"action": "shell", "command": line})
        if "refused" in response:
            print("[refused] " + str(response["refused"]))
            continue
        if "error" in response:
            print("[error] " + str(response["error"]))
            continue
        text = response.get("output", "")
        print(text, end="" if text.endswith("\n") else "\n")
        if response.get("exit_code"):
            print("[exit %s]" % response["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
