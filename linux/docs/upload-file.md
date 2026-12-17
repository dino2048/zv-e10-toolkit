# File upload (`upload-file`)

[简体中文](upload-file.zh-CN.md) | **English**

`upload-file` transfers one 1–1,048,576 byte (up to 1 MiB) regular file into an
authenticated service session and stores it under `/setting/zv*/` (e.g.
`/setting/zvc/`, `/setting/zvm/`) on the camera. It exists for projects that
deploy on-camera plugin components; it is not a general arbitrary-path writer.

## Requirements

- System 2.02 (`terminal` backend) or 2.03 (`jiritsu` backend), with
  `--owner-authorized-write`.
- `state.json` contains an `upload` object (`action: upload-file`). Without it,
  callers should fall back to their own chunked transfer.

## Usage

```sh
.venv/bin/python -B host/zve10_terminal_client.py --session-dir <session> \
  --upload-file ./zvc_fl4.ko --upload-dest /setting/zvc/zvc_fl4.ko --upload-mode 600
```

On Windows PowerShell, pass the camera path directly; Git Bash rewrites
`/setting/...` into a Windows path.

A successful reply contains the destination, byte count, SHA-256 and
`readback: true`.

## Checks and scope

- The destination must be one or two simple path segments under
  `/setting/zv*/`; `..`, symlinks and other directories are refused.
- The client stages the payload in the private session directory; the server
  checks length (up to 1 MiB) and SHA-256, then transfers it in <=60 KiB chunks:
  on 2.03 via verified Jiritsu `SET_FILE2` into the session RAM directory; on
  2.02 via FileControl WRITE (`pFunc 0xff01`). Files are staged into a sibling
  temporary file under `/setting/zv*/`, verified by camera-side SHA-256 on
  multi-chunk uploads, promoted atomically with `mv -f`, and read back byte for
  byte by the host.
- A rejected request (path, size or hash) returns a structured error without
  closing the session; a transfer or readback failure stops as an unknown
  state and is not retried automatically.
- The action writes only the requested `/setting/zvc/` file. It does not touch
  `/usr`, Backup properties or partitions.

## Measured

- 2026-11-27, Windows 10, ZV-E10 2.02 (`30110_05.2025031501`, terminal) and 2.03
  (`30110_06.2026060501`, Jiritsu): a 38,832-byte single-chunk file transferred
  and was read back in about 0.37 seconds on 2.02 and 1.3 seconds on 2.03.
- 2026-12-17, Windows 10, ZV-E10 2.03 (`30110_06.2026060501`, Jiritsu): a
  153,600-byte (150 KiB) 3-chunk upload staged atomically, passed camera-side
  SHA-256 verification and byte-for-byte host readback in 2.55 seconds (FW 2.02
  multi-chunk path is covered by offline unit tests).
