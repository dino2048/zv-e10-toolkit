# Jiritsu shell and slow raw backup

**English** | [简体中文](jiritsu.zh-CN.md)

Jiritsu is a temporary execution backend for the service shell and raw backups on camera system 2.03. It uploads a temporary loader without installing a boot service. See the [session workflow](agent-workflow.md) for connection/cleanup and [compatibility and validation](validation.md) for platforms and backup timings.

| System | Backend | Evidence |
|---|---|---|
| 2.02 `30110_05.2025031501` | existing terminal / FileControl | Full double raw backup previously tested, about 12 MiB/s |
| 2.03 `30110_06.2026060501` | Jiritsu | Persistent shell; complete user+B0/B1 single pass with 4 MiB chunks, 940.956 seconds / 1.989 MiB/s |
| 2.02 | optional Jiritsu | Not yet camera-tested as this backend |

The old terminal command path failed on the tested 2.03 device. FileControl returned `0x80` with zero data even after terminal enable. This is a result on that device/session, not proof of a universal firmware protocol removal.

## Start one connection

From `linux/`, after setup:

```sh
./scripts/run_terminal.sh --backend jiritsu --firmware 2.03 --owner-authorized-exec --idle-timeout 3600
.venv/bin/python -B host/zve10_terminal_client.py
```

Wait for `state.json` to say `ready`. Default command restrictions still apply. Add `--owner-authorized-write` to the server only for owner-approved write operations. Commands use one persistent shell; this is not a PTY. Replies are limited to 64 KiB. Do not terminate or replace the shell with `exit`, `exec`, `kill`, `trap` or `return`; the client's `exit` closes the service instead.

Starting this backend **temporarily writes our 440-byte loader and script to the camera service workspace**. The loader has assembly source and a reproducible build in `helpers/jiritsu-shell/`; its hash matches the camera-tested binary. Commands/results/chunks live in a unique verified `/tmp_network` tmpfs directory. There is no boot-time installation. This is not a zero-camera-write backup method.

After two exact firmware-version reads, startup sends the firmware's MOUNT command (`2`, payload `00 00`) before checking existing loader files or uploading anything. The firmware creates `/tmp/jiritsu` if needed and mounts its service workspace. Initialization failure stops startup and reports the command/status; it does not trigger an upload retry. Normal cleanup removes the uploaded files and retains the mountpoint directory, which may persist across power removal.

Older toolkits omitted this initialization. On the analyzed 2.03 firmware, SET_FILE2 status `0x10000004` means its workspace mount failed before opening the destination file. A missing mountpoint is one possible cause, not a diagnosis for every camera. Preserve the full error if initialization also fails; do not format the workspace. The startup change has offline regression coverage; it has not yet been validated on the community camera reporting this failure.

## Slow raw backup

In a second terminal on the same session:

```sh
.venv/bin/python -B host/zve10_terminal_client.py --timeout 3600 --request-json '{"action":"raw-backup","passes":1}'
# Recommended before installation: two independent reads, dedicated RAM buffer.
.venv/bin/python -B host/zve10_terminal_client.py --timeout 7200 --request-json '{"action":"raw-backup","passes":2,"chunk_kib":4096}'
# Single-pass alternative: dedicated 8 MiB RAM buffer, 4 MiB chunks.
.venv/bin/python -B host/zve10_terminal_client.py --timeout 3600 --request-json '{"action":"raw-backup","passes":1,"chunk_kib":4096}'
# Optional: passes=2 for two independent full reads; use client --timeout 7200.
```

Scope: the entire Linux-visible `/dev/nflasha`, including gaps/tail, and `/dev/nflashaB0`, `/dev/nflashaB1`, each at its validated live capacity. The original test unit had 1,954,545,664 user bytes and 4 MiB per boot area; these are measurements, not required sizes. See [capacity validation and diagnostics](emmc-layout.md). No RPMB, OTP/eFuse or hidden chip areas. This does not implement image restoration.

The default is 512 KiB chunks. With `chunk_kib=4096`, host disk and camera memory are checked, a dedicated 8 MiB tmpfs is mounted, and it is unmounted/removed on success or cancellation. Jiritsu transfers each chunk; camera and host SHA-256 must match. Saved files are independently reread on the host. Output and metadata stay under the private session's `raw-backup-*` directory. `.part` is renamed only after exact length and saved-file verification; incomplete output is never marked complete.

4 MiB chunks use the dedicated buffer; the default 512 KiB uses the shared workspace. See [measurements](validation.md) for full-backup timings. Live writable data may change between passes; preserve both images and review their differences.

Cancel without killing the process:

```sh
.venv/bin/python -B host/zve10_terminal_client.py --cancel-backup
```

Cancellation is checked between completed blocks, preserves `.part` and a cancelled/incomplete manifest, and keeps USB available for cleanup. SIGINT/SIGTERM request the same boundary-safe stop. Short-read cancellation was hardware-tested: incomplete metadata and 8,912,896 bytes were retained, host reread matched, and the connection remained usable.

## Windows service-reply framing

Windows uses `host/zve10_senser.py` to read the declared reply length, check sequence/function identifiers and stop using a failed channel. macOS/Linux keep the vendor reader. `ZVE10_SENSER_FRAMING=stock` or `length` overrides this for compatibility diagnosis; normal use needs no override.

## Startup readiness

Startup publishes the root-ready file only after the shell status and PID have been written, using a temporary file and rename in the same RAM directory. The host polls an absent or incomplete marker within the existing 15-second wait window. A complete UID record must contain four zero values; a non-root UID, other read/USB error, or timeout still stops startup without another loader upload. The last successfully read marker is retained privately as `root-ready-last.txt` on success, a non-root result, or timeout; if a later RuntimeError interrupts polling, the preceding marker is retained too. State distinguishes confirmation, non-root, read error and timeout. This change has offline regression coverage; hardware validation of this version is pending.

## Inspect and reset the loader workspace

If a session ends before `run.sh`/`libJit.so`/`out.txt` are removed (killed host process, USB loss, power removed first), the files stay on the camera because `/tmp` is eMMC-backed. Every later start then reports `Existing loader workspace: inspect it before starting; no overwrite`. This guard is intentional: never delete or overwrite these files by hand.

`host/zve10_loader_workspace.py` handles only those three fixed paths:

```sh
# Read-only: mount, read each path, print existence, size and SHA-256
.venv/bin/python -B host/zve10_loader_workspace.py inspect --firmware 2.03

# Explicit reset: remove the battery for about 30 seconds first, then confirm
.venv/bin/python -B host/zve10_loader_workspace.py reset --firmware 2.03 --confirm-cold-boot
```

On Windows use `.venv\Scripts\python.exe` instead of `.venv/bin/python`.

`reset` verifies the firmware twice, mounts the workspace, compares an existing `libJit.so` with the built-in loader and stops on a mismatch, writes a cleanup script to `run.sh` with readback, rewrites the built-in `libJit.so` to trigger the loader (no readback), then polls until all three paths are absent. The cleanup script keeps its RAM child process alive after `rm -f` so the subsequent `GET_FILE` readback does not time out; after `reset-ok`, switch off, unplug USB and remove the battery briefly to end that idle RAM process before starting a new session. A timeout lists the remaining paths and exits non-zero. It does not retry; a failed attempt leaves the files as they were.

> **Validation scope**: overwrite-trigger cleanup of the three files has been validated on ZV-E10 firmware 2.02 (author hardware) and 2.03 (community report, confirming removal and subsequent session startup); the updated keep-alive readback (`d046360`) still awaits hardware confirmation for zero-timeout `reset-ok`. If `reset` reports `reset-unconfirmed`, preserve the state and run `inspect` after reconnecting USB instead of repeating `reset`.

## Close and remove power

Use the client `exit` or a structured `close`. The backend removes and verifies removal of `run.sh`, `libJit.so` and `out.txt` **before** ending the service. Wait for `state: closed`, `service_returned: true`, `loader_files_removed: true`. Then switch off, unplug USB and remove the battery for about 30 seconds. The remaining RAM process ends with power removal.

Stopping the child shell before its service connection repeatedly caused GET_FILE timeouts on the tested camera. The cleanup-first/service-close/power-removal handoff succeeded. Its internal cause is not established; this release does not claim arbitrary child-process termination is reliable. A timeout may leave temporary files: preserve state and inspect, never blindly re-upload over existing loader files.
