# Sony ZV-E10 service-interface and BootROM tools

**English** | [简体中文](README.zh-CN.md) | [Tiếng Việt](README.vi.md)

This repository provides two sets of tools for the Sony ZV-E10.

## Two main uses

1. **Normal use / full backup**  
   When the camera boots Linux, use `linux/` over the USB service interface to read files, the whole eMMC and BootROM, and run offline verification.

2. **Brick recovery / partition restore**  
   When Linux cannot start, use the `fastboot/` toolkit to read or write user partitions and restore from an existing backup. Pico BootROM serial injection is only how fastboot is entered.

Some data can be read through either route.

## Routes

| Route | Entry | Capabilities | Start here |
|---|---|---|---|
| `linux/` | USB service connection after the camera boots Linux | Root terminal, file extraction, raw eMMC backup, BootROM extraction, offline verification | [Linux guide](linux/README.md) |
| `fastboot/`: Fastboot toolkit | BootROM serial injection of stage1, then USB loading of stage2 | Fastboot partition reads, raw/sparse writes, backup/partition restore, long sessions | [Fastboot guide](fastboot/README.md) |

## Operating conditions and tasks

- When the camera starts and accepts a USB service connection, use the [Linux tools](linux/README.md) for terminal access, file reads or backups.
- To prepare a backup for later partition recovery, complete one full eMMC backup and run [offline verification](linux/docs/verification.md) (only once per camera; future plugin upgrades do not require backing up again).
- If Linux cannot start but BootROM injection and fastboot communication work, follow the [partition recovery guide](fastboot/docs/recovery.md) to restore supported user partitions from an existing backup.

## Layout

```text
linux/
  host/                     Computer-side terminal, extraction, backup and checks
  scripts/                  Setup and launchers
  helpers/bootrom-reader/   BootROM helper running under camera Linux
  docs/                     Service-mode and operation guides
  examples/                 Manifest and partition-layout examples
  requirements.txt          Python dependencies for this route
fastboot/                  Fastboot toolkit (BootROM bootstrap)
  stage1/                   First stage: USB transport and memory access
  stage2/                   Second stage: eMMC / fastboot and offline tests
  host/                     Computer-side loading, backup comparison and recovery
  pico/                     Pico firmware, protocol and injection tools
  tools/                    ABI checks and sparse-image generation
  prebuilt/                 Approved paired payloads and full SHA-256 hashes
  docs/                     Wiring, memory reads and partition recovery
  Makefile                  Build, check and test entry point
  requirements.txt          Python dependencies for this route
```

Run commands from the relevant route directory. The Linux environment, vendor
checkout, backup and session directories are rooted in `linux/`. Published payloads live in `fastboot/prebuilt/`; intermediate build outputs are excluded.
See [development and validation](CONTRIBUTING.md) for building and testing.

## Current scope

- The USB service route supports macOS and ZV-E10 system 2.03 on Windows. See the [service guide](linux/README.md) for setup and backup, and [compatibility and validation](linux/docs/validation.md) for platform and firmware coverage.
- Fastboot provides partition reads, raw/sparse writes, readback and recovery, and keeps the connection available until reboot or power-off.
- **Other CXD90045 cameras (community reports)**: Official maintenance covers Sony ZV-E10 only, but a community report ([#6](https://github.com/dino2048/zv-e10-toolkit/issues/6)) confirmed full recovery of an **ILCE-6100** (same CXD90045 SoC, Multi-port wiring) using the prebuilt `stage1.bin` and `stage2-flash.bin` without modification. Cross-camera use is experimental and requires adapting physical wiring and verifying the target body's own partition table and backup.
- The recovery script supports 16 user partitions; it does not handle boot0/boot1, the partition table or hardware faults.
- The Linux route reads a 24 KiB BootROM range. See [memory read documentation](fastboot/docs/exploration.md) for the permitted bare-metal `peek` ranges.
- No Sony firmware, BootROM dumps, service key tables or device backups are included. Research history and raw evidence live outside this publication repository.

## Development and automation

See [CONTRIBUTING.md](CONTRIBUTING.md) for builds and tests. For AI-assisted camera operations, have the Agent read [AGENTS.md](AGENTS.md) and the [session workflow](linux/docs/agent-workflow.md). Recommended sequence:

1. **Check host prerequisites**: on macOS, ensure Xcode Command Line Tools (`xcode-select --install`, providing `git`) and `libusb` are installed; on Windows, verify the `libusb-win32` driver and `.venv`.
2. **Read-only preflight**: start a read-only persistent session, wait for `state=ready`, and confirm camera model and firmware (2.02 / 2.03).
3. **Keep an original backup**: complete one full raw eMMC backup and offline hash verification before any first-time modification (only once per camera; future upgrades do not require backing up again).
4. **Authorized write and readback**: open a write-authorized session only with explicit owner approval, verify every write by readback, and stop on any mismatch.
5. **Clean shutdown**: send `close` and wait for the server to exit before unplugging USB and cold-booting. For future upgrades of companion plugins, returning to the original AI conversation window keeps your local paths and backup context intact.

## Sources and acknowledgements

- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) (MIT): USB service transport; the Linux setup script fetches it separately.
- [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE): parts of the BootROM stage1/stage2 DWC3, USB, SDHCI, register and I/O code are ported or adapted from its `payloads/fastboot` implementation. The upstream repository does not currently state a redistribution license.
- [cokeenet/zve10-qemu](https://github.com/cokeenet/zve10-qemu) (MIT): UART boot protocol, partition map and hardware reference.
- [YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload) and [leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research) (MIT): Jiritsu and service-mode research.
- [xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful) (GPL-3.0): Pico/CC method reference.
- [QAQLeonard/a7c2-tools](https://github.com/QAQLeonard/a7c2-tools) (PolyForm Noncommercial 1.0.0, not bundled): the framing behaviour of the Windows service reader in `linux/host/zve10_senser.py` was cross-checked against its published A7C2 transport notes; no code from it is included.
- [ma1co/OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform) (MIT): BootROM base address reference.
- [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py) (MIT) and [DavidBuchanan314/fwtool.py](https://github.com/DavidBuchanan314/fwtool.py): firmware-unpacking research; not bundled.

Use only on devices you own or are authorized to service. Not affiliated with or
endorsed by Sony. See [LICENSE](LICENSE) for the repository's MIT license;
upstream code retains its own rights.
