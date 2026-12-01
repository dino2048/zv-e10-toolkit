#!/usr/bin/env python3
"""Inspect or reset the Jiritsu loader workspace without starting a shell.

``inspect`` is strictly read-only: it mounts the firmware workspace, then reads
the three loader files the toolkit creates. ``reset`` overwrites run.sh with a
cleanup script, re-writes the built-in loader to trigger it, and confirms the
three paths are gone. Only the three fixed paths are touched.

Use ``reset`` only after removing the battery for at least 30 seconds, so no
RAM shell from an earlier session is still running, and pass
``--confirm-cold-boot`` to acknowledge that.

Usage:
  python -B host/zve10_loader_workspace.py inspect --firmware 2.03
  python -B host/zve10_loader_workspace.py reset --firmware 2.03 --confirm-cold-boot
"""
import argparse
import hashlib
import json
import time

import zve10_common as common
import zve10_jiritsu as jit

PATHS = ('/tmp/jiritsu/run.sh', '/tmp/jiritsu/libJit.so', '/tmp/jiritsu/out.txt')
LOADER = PATHS[1]
ABSENT = '0x10000006'

# Delete run.sh last, then keep the child process alive until the host finishes
# its GET_FILE readback and the camera is power-cycled. Exiting the child first
# reproducibly causes subsequent GET_FILE calls to time out over USB (see
# JiritsuBackend.close()).
CLEANUP = (
    b'#!/bin/sh\n'
    b'cd /\n'
    b'rm -f /tmp/jiritsu/libJit.so /tmp/jiritsu/out.txt /tmp/jiritsu/run.sh\n'
    b'while :; do sleep 60; done\n'
)


def load_loader():
    data = (common.ROOT / 'helpers/jiritsu-shell/launch.so').read_bytes()
    if len(data) != 440 or hashlib.sha256(data).hexdigest() != jit.PAYLOAD_SHA:
        raise RuntimeError('Unknown root loader; rebuild/check its source')
    return data


def read_or_none(camera, path):
    try:
        return jit.read_file(camera, path, 65536)
    except RuntimeError as exc:
        if ABSENT in str(exc):
            return None
        raise


def prepare(camera, firmware):
    expected = jit.FIRMWARES[firmware]
    for _ in range(2):
        if jit.read_file(camera, '/version.txt', 64) != expected:
            raise RuntimeError('Two exact firmware-version reads required')
    jit.jcmd(camera, 2, b'\x00\x00')          # MOUNT before any file access


def inspect_workspace(camera):
    rows = []
    for path in PATHS:
        data = read_or_none(camera, path)
        row = {
            'path': path,
            'exists': data is not None,
            'bytes': len(data) if data is not None else 0,
            'sha256': hashlib.sha256(data).hexdigest() if data is not None else '',
        }
        if path == LOADER and data is not None:
            row['matches_loader'] = row['sha256'] == jit.PAYLOAD_SHA
        rows.append(row)
    return rows


def reset_workspace(camera, timeout=20.0, sleep=0.5):
    before = inspect_workspace(camera)
    remaining = [row for row in before if row['exists']]
    if not remaining:
        return {'result': 'nothing-to-reset', 'before': before, 'remaining': []}

    loader = next(row for row in before if row['path'] == LOADER)
    if loader['exists'] and not loader.get('matches_loader'):
        raise RuntimeError(
            'Existing libJit.so does not match the built-in loader; refusing to overwrite'
        )

    data = load_loader()
    # run.sh does not trigger anything by itself, so verify this write.
    jit.upload_verified(camera, PATHS[0], CLEANUP)
    # Mirror start(): the loader is triggered by writing libJit.so (15 + 16).
    # Command 18 is not part of the initial load. Skip the readback here
    # because the cleanup script may remove the file before GET_FILE runs.
    jit.jcmd(camera, 15, b'\0' + LOADER.encode('ascii') + b'\0')
    jit.jcmd(camera, 16, b'\0\xff\0' + data)

    deadline = time.monotonic() + timeout
    while True:
        remaining = [row['path'] for row in inspect_workspace(camera) if row['exists']]
        if not remaining:
            return {
                'result': 'reset-ok',
                'requires_power_cycle': True,
                'before': before,
                'remaining': [],
            }
        if time.monotonic() >= deadline:
            return {'result': 'reset-unconfirmed', 'before': before, 'remaining': remaining}
        time.sleep(sleep)


def require_confirmation(args):
    if args.mode == 'reset' and not args.confirm_cold_boot:
        raise SystemExit(
            'Refusing to reset: remove the battery for at least 30 seconds first, '
            'then rerun with --confirm-cold-boot'
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=('inspect', 'reset'))
    ap.add_argument('--firmware', choices=tuple(jit.FIRMWARES), default='2.03')
    ap.add_argument('--driver', default='libusb')
    ap.add_argument('--timeout', type=float, default=20.0)
    ap.add_argument('--confirm-cold-boot', action='store_true',
                    help='required for reset: battery removed for at least 30 seconds')
    args = ap.parse_args()
    require_confirmation(args)

    def run(camera):
        prepare(camera, args.firmware)
        if args.mode == 'inspect':
            result = {'mode': 'inspect', 'files': inspect_workspace(camera)}
        else:
            result = reset_workspace(camera, timeout=args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get('result') == 'reset-unconfirmed':
            raise SystemExit(1)

    common.connect(run, args.driver)


if __name__ == '__main__':
    main()
