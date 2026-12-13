# ZV-E10 fastboot toolkit (BootROM bootstrap)

**English** | [简体中文](README.zh-CN.md) | [Tiếng Việt](README.vi.md) · [Project home](../README.md)

This directory provides the ZV-E10 **fastboot toolkit**: partition reads, raw/sparse writes, backup and restore, and long sessions. Pico BootROM serial injection only delivers stage1; stage1 brings up USB, the host loads stage2, and standard fastboot becomes available.
Existing hardware records cover ZV-E10 firmware `30110_05.2025031501` with macOS hosts.

## Main uses

- **Brick recovery / partition restore**: write supported user partitions back from an existing backup;
- **Partition access**: `fetch`, raw/sparse `flash`;
- **Long sessions**: a keepalive read at stage2 entry prevents the approximately four-minute automatic reset; fastboot remains available until you reboot or power off, so large partitions can complete in one session.

## Two-stage execution

Pico serial injection → stage1 establishes USB → computer-side `host/` loads stage2 → fastboot reads or writes eMMC partitions.

- `stage1/`: [first-stage source](stage1/README.md), providing USB transport, memory access and program loading.
- `stage2/`: [second-stage source](stage2/README.md), reusing stage1 USB callbacks for eMMC and fastboot commands.
- `host/` runs on the computer; `pico/` contains Pico firmware and computer-side serial injection tools.
- `Makefile` provides `make build`, `make check`, `make test` and `make clean`.

## Prerequisites

- RP2040 Pico, a 24-pin USB-C breakout, reset resistor and CC pull-downs: follow [wiring](docs/hardware.md) (see [beginner assembly & recovery prompts](docs/beginner-assembly.md) for a step-by-step illustrated guide), with a battery installed.
- Build and install the sender firmware using the [Pico setup guide](pico/README.md).
- Python 3.10+, libusb and `fastboot` from Android platform-tools. Sony-PMCA-RE is not required.

From the repository root, enter this route and install its Python dependencies:

```sh
cd fastboot
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On macOS, Homebrew provides `libusb` and `android-platform-tools`. Using the
published images requires no C cross-compiler, ARM binutils or ELF files.

## Published pair

| File | Size | Purpose |
|---|---:|---|
| `prebuilt/stage1.bin` | 7636 B | Serial injection, USB transport and memory access |
| `prebuilt/stage2-flash.bin` | 10228 B | Fastboot with raw/sparse writes |

Full hashes: [SHA256SUMS](prebuilt/SHA256SUMS). Versions and capabilities:
[manifest](prebuilt/manifest.json). The two images are built from this repository's
source and their fixed-address ABI is paired. See the
[long-session workflow](docs/long-session.md) for the validated Darwin keepalive read path.
Stage2 supports both partition reads and writes; eMMC changes only when a write
command such as `fastboot flash` is issued. Host tools verify local images and
fingerprint the running stage1 before handing over to stage2.

## Start fastboot

```sh
# 1. Camera connected to Pico breakout, battery installed, power switch ON
.venv/bin/python pico/inject_payload.py \
  --port /dev/cu.usbmodemXXXX --file prebuilt/stage1.bin \
  --duration 15 --record-gap 0.002

# 2. Within 30 seconds of payload startup, move camera USB to the computer

# 3. Load stage2 and inspect status
.venv/bin/python host/bootstrap.py

# 4. Standard fastboot CLI
fastboot devices
fastboot getvar all
fastboot oem partition
fastboot fetch nflasha10 backup.bin
```

See [exploration](docs/exploration.md) for memory access.
`host/backup_compare.py` compares reads with your backup's
partition verification report.

## Write and recover

Follow [recovery](docs/recovery.md) to prepare a report, slice offline, flash and
verify readback. The same stage2 handles reads and writes. Check the target partition and backup against the recovery guide before issuing a write command.

`fastboot flash <partition> <image>` modifies that partition. After checking the
result, use `fastboot reboot`. Recovery does not automatically diagnose failed
partitions or expose test-pattern drills.

## Scope and limitations

- Long sessions no longer hit the approximately four-minute automatic reset; fastboot remains available until you reboot or power off, so large reads/restores can run in one session.
- **Other CXD90045 bodies (community reports)**: Officially maintained for Sony ZV-E10 only. A community report ([#6](https://github.com/dino2048/zv-e10-toolkit/issues/6)) verified that the prebuilt `stage1.bin` and `stage2-flash.bin` work unmodified on an **ILCE-6100** (same CXD90045 SoC, Sony Multi-port wiring) for 8-bit/HS eMMC initialization and full `fastboot` partition recovery. Use on non-ZV-E10 bodies is experimental: adapt the hardware wiring to the camera's connector (e.g. Multi-port vs. USB-C) and always verify the device's own partition table and backup before flashing.
- Stage1 serial injection limit: 8168 B. Stage2 staging limit: 1 MiB including sparse headers.
- Supports `fetch`, raw/sparse `flash` and `reboot`; no `erase` or partition write protection.
- Recovery covers 16 user partitions, excluding boot0/boot1 and the partition table. It cannot resolve every cause of a bricked camera.
- Injection writes SRAM only; eMMC changes when `fastboot flash` is executed.
- No device images, BootROM dumps or Sony firmware for cross-flashing are distributed.

## Development

See [development and validation](../CONTRIBUTING.md). Stage1 is in `stage1/`; stage2 is in `stage2/`. Computer-side tools live in `host/`. Local `stage1/build/` and `stage2/build-flash/`
outputs are excluded from publication. Changes to stage1 require checking the
fixed-address ABI and rebuilding its paired stage2.
