# Beginner's Guide: Building the ZV-E10 Fastboot Unbrick Hardware & AI Recovery Prompts

**English** | [简体中文](beginner-assembly.zh-CN.md) | [Tiếng Việt](beginner-assembly.vi.md) · [Fastboot guide](../README.md) · [Wiring diagram](hardware.md) · [Partition recovery](recovery.md)

This step-by-step guide is written for users with **zero prior electronics, soldering, or microcontroller experience**. It shows how to assemble the **Raspberry Pi Pico + breadboard + jumper wires + resistors + 24-pin USB-C male breakout** injector used to put a Sony ZV-E10 into fastboot mode, followed by **ready-to-use AI Agent prompts** grounded in this repository's safety rules if your camera stops booting.

---

## 1. What This Hardware Does (and Its Limits)

- **In plain terms**: If a bad modification prevents the ZV-E10 from booting Linux ("bricked"), a normal USB cable to your PC will no longer work. This small adapter sends a short hardware reset pulse and streams the `stage1` loader into the camera's RAM (SRAM) over the BootROM serial interface. The camera then appears on your computer as a **fastboot** device so you can restore your own backed-up user partitions.
- **Safety boundaries**:
  - Serial injection of `stage1` writes **volatile SRAM only**—it does **not** touch eMMC, SD, or OTP. Powering off or removing the battery returns the camera to its previous state.
  - eMMC is modified **only** when you explicitly run a write/restore command (`restore_rescue.py` or `fastboot flash`).
  - The recovery script supports the **16 user partitions** only. It does **not** handle `boot0`/`boot1`, partition tables, RPMB/OTP, or physical hardware faults, and cannot fix every cause of a bricked camera.
  - This repository includes **no** Sony firmware or camera backups; recovery requires your own verified backup from the camera.
  - Existing hardware recovery records cover ZV-E10 firmware `30110_05.2025031501` on macOS hosts; full Windows fastboot recovery validation is not claimed upstream.

---

## 2. Parts Checklist (No Soldering Required)

All parts are inexpensive off-the-shelf components. Buy boards with **pre-soldered pin headers** so no soldering iron is needed:

| # | Part | Specification | Qty | Buying Notes |
|---|---|---|---:|---|
| 1 | **Raspberry Pi Pico** | RP2040, **with pre-soldered headers** | 1 | Also need a **data-capable** USB cable for the Pico (not a charge-only cable) |
| 2 | **24-pin USB-C male breakout board** | **Male plug**, all 24 pins exposed (A & B sides), **pre-soldered headers** | 1 | Must be a **male** plug so it inserts directly into the camera's USB-C port, exposing `A5/B5/A6/A7/B6/B7/VBUS/GND` (do not buy 4-pin or 6-pin boards) |
| 3 | **Half-size breadboard** | 400 tie-points (30 rows, side power rails) | 1 | Solderless prototyping board |
| 4 | **`470Ω` through-hole resistor** | 1/4 W metal-film or carbon-film | 1–2 | **1 required** (`GP27 → D+` reset line); 2nd optional (protection on `GP28 → D−`) |
| 5 | **`5.1kΩ` through-hole resistor** | 1/4 W metal-film or carbon-film | 1 | **Required** (`CC1/CC2` pull-down to `GND`) |
| 6 | **Male-to-Female Dupont jumper wires** | 10 cm or 20 cm | 6+ | Metal pin end goes into breadboard; black square socket fits onto the 24-pin USB-C breakout pins |
| 7 | **Male-to-Male Dupont jumper wires** | 10 cm | 2–4 | Short jumpers between breadboard holes |
| 8 | **Standard USB-C data cable** | Data-capable | 1 | Used to move the camera to your computer after `stage1` starts |

> **Beginner resistor tips (double-check the values!)**
> - Resistors have **no polarity**—either leg can go in either direction.
> - Always read the package label or measure with a multimeter before inserting:
>   - **`470Ω`**: 4-band **Yellow-Violet-Brown-Gold** or 5-band **Yellow-Violet-Black-Black-Brown**. Do not mix up with `4.7kΩ` or `470kΩ`.
>   - **`5.1kΩ`**: 4-band **Green-Brown-Red-Gold** or 5-band **Green-Brown-Black-Brown-Brown**. Do not mix up with `510Ω` or `51kΩ`.

---

## 3. 3-Minute Basics (Understanding the 4 Core Components)

### 3.1 How a Breadboard Works

![Half-size breadboard internal connections](images/breadboard.jpg)

Metal clips inside the breadboard connect certain holes together automatically:

1. **Side power rails (`POWER RAILS`)**:
   - The vertical red `+` column is connected top-to-bottom (we use it for **5V / `VBUS`**).
   - The vertical blue `-` column is connected top-to-bottom (we use it for **Ground / `GND`**).
   - *Note: Left and right side rails are separate. On longer 830-point breadboards, the side rails are often split in the middle (where the red/blue printed line breaks).*
2. **Center terminal strips (`A–E` on the left, `F–J` on the right, rows `1–30`)**:
   - **Each horizontal group of 5 holes is connected internally**: e.g., `1A–1E` are tied together, and `1F–1J` are a separate group of 5 tied together.
   - Different numbered rows are **not** connected to each other.
3. **Center gap (`DIP SUPPORT`)**:
   - Column `E` and column `F` are completely isolated. Straddling the Pico across this center trench keeps its left and right pin rows separate.
4. **Resistor rule**:
   - Always plug the two legs of a resistor into **two different rows** (or one row and a power rail).
   - **Never** plug both legs into the same 5-hole horizontal row (e.g., `22G` and `22J`)—the internal metal clip will short the resistor out completely.

### 3.2 Male vs. Female Dupont Jumper Wires

![Male-to-Female Dupont jumper wires](images/jump_key.jpg)

- **Male end (bottom-left in photo)**: exposed metal pin → plugs into a **breadboard hole**.
- **Female end (top-right in photo)**: black plastic socket → slides onto a **metal header pin on the 24-pin USB-C breakout**.
- Wire colors do **not** affect electricity—they are only for visual organization (conventionally red for 5V, black/brown for GND).

### 3.3 Reading the Raspberry Pi Pico Pinout

![Raspberry Pi Pico pinout diagram](images/pico-r3-pinout.svg)

Do not confuse **physical pin numbers (Pin 1–40)** with **GPIO names (GP0–GP28)**. This project only uses **4 pins, all on the same side of the Pico**.

Hold the Pico **face-up** (chip and white `BOOTSEL` button facing you) with the **USB port at the top**, and count down the **right-hand side from top to bottom**:

| Count from Top (Right Side) | Physical Pin | Signal Name | Role in This Project |
|---:|---|---|---|
| **1st pin** | Pin 40 | **`VBUS`** | 5V power output → camera `VBUS` |
| **3rd pin** | Pin 38 | **`GND`** | Ground → camera `GND` and `5.1kΩ` resistor |
| **7th pin** | Pin 34 | **`GP28`** | Serial TX (open-drain) → camera `D−` |
| **9th pin** | Pin 32 | **`GP27`** | Hardware reset pulse → via `470Ω` to camera `D+` |

> **Avoid off-by-one errors**: the 8th pin (Pin 33) is `AGND` and the 10th pin (Pin 31) is `GP26`. Double-check your count: **1, 3, 7, 9**. Leave `GP29` (`MULTI_RX`) unconnected.

### 3.4 Reading the 24-Pin USB-C Male Breakout Board

![24-pin USB-C male breakout board (right-angle and straight double-row headers)](images/24-pin-usbc.webp)

The photo above shows the two common header styles of this USB 3.1 24-pin breakout board (**right-angle double-row** and **straight double-row**—both work identically; make sure you buy the **male plug** version labeled `TYPE-C 公头` with the protruding metal USB-C plug):

1. **Never plug this board directly into a breadboard**:
   - It uses a **2-row pin header** (A-side pins on one row, B-side pins on the other). Pressing a 2-row header straight into a breadboard's terminal strips will **short every pair of A-side and B-side pins together**!
   - Always keep the breakout board off the breadboard and connect it using the **female ends of Male-to-Female Dupont wires**.
2. **Matching the silkscreen labels (refer to the photo above)**:
   - Most boards print functional names rather than `A6`/`A7`/`VBUS`:
     - **`A5`** (front A-side row) and **`B5`** (back B-side row) = **`CC1` / `CC2`**;
     - **`D+`** and **`D-`** sitting between `A5` and `A8` = A-side **`A6 (D+)`** and **`A7 (D−)`** (the `D+` and `D-` between `B5` and `B8` on the other row are B-side `B6` / `B7`);
     - **`VCC`** = **`VBUS` (5V)** (any one of the 4 `VCC` pins across the two rows);
     - **`GND`** = **Ground** (any one of the 4 `GND` pins across the two rows).
   - **Watch out for `SGND`**: `SGND` (shield ground) sits right next to `GND` at the outer corner—**do not plug into `SGND`**. Also, the 4 signal `GND` pins on the breakout (**`A1`**, **`A12`**, **`B1`**, **`B12`**) are often not bridged together on the breakout PCB itself. If the Pico does not work properly when connected to the camera, try switching the ground wire across **`A1` (A-side next to `A2`), `A12` (A-side next to `A11`), `B1` (B-side next to `B2`), and `B12` (B-side next to `B11`)**.

---

## 4. Step-by-Step Assembly (Exact Breadboard Coordinates)

> **Unplug both the Pico and the camera while wiring.**

Place the 400-point half-size breadboard **vertically** with row **`1` at the top**, row **`30` at the bottom**, and columns reading `A B C D E | gap | F G H I J` (matching `breadboard.jpg` above).

### Step 1: Seat the Pico on the Breadboard

1. Hold the Pico **face-up** (white `BOOTSEL` button visible) with its **USB port at row 1 (top)**.
2. Straddle the center gap and press straight down into **rows 1 through 20**:
   - Left header row (Pin 1–20) into **`C1`–`C20`**;
   - Right header row (Pin 40–21) into **`H1`–`H20`**.
3. Columns **`I` and `J`** remain open next to the Pico's right side:
   - **`I1 / J1`** = Pico Pin 40 (**`VBUS` / 5V**)
   - **`I3 / J3`** = Pico Pin 38 (**`GND`**)
   - **`I7 / J7`** = Pico Pin 34 (**`GP28` / `D−`**)
   - **`I9 / J9`** = Pico Pin 32 (**`GP27` / `D+` reset**)

### Step 2: Connect 5V and GND to the Right-Side Power Rails

Using **2 Male-to-Male jumper wires**:
1. (Suggested red): **`J1`** (`VBUS`) → any hole on the right-side **red `+` rail**;
2. (Suggested black): **`J3`** (`GND`) → any hole on the right-side **blue `-` rail**.

### Step 3: Wire the `5.1kΩ` Pull-Down for `CC1` and `CC2`

Both **`A5 (CC1)` and `B5 (CC2)` are tied together and pulled down to `GND` through a single `5.1kΩ` resistor**:

1. Insert one leg of the **`5.1kΩ` resistor** into empty hole **`J25`**, and the other leg into the right-side **blue `-` rail (`GND`)**;
2. Take **2 Male-to-Female jumper wires**:
   - Plug their **male** pins into **`F25`** and **`G25`** (same horizontal row as `J25`, tying both wires together to the resistor);
   - Slide their **female** sockets onto **`A5` (CC1)** and **`B5` (CC2)** on the 24-pin USB-C breakout.

### Step 4: Wire the `470Ω` Reset Line (`GP27 → 470Ω → D+`)

1. Insert one leg of the **`470Ω` resistor (required)** into **`J9`** (Pico `GP27`), and the other leg into empty hole **`J22`**;
2. Take **1 Male-to-Female jumper wire**:
   - Plug its **male** pin into **`F22`** (same row as `J22`);
   - Slide its **female** socket onto **`A6` (`D+` next to `A5` on the A-side row)** of the 24-pin USB-C breakout.

### Step 5: Wire the Serial Data Line (`GP28 → D−`)

Choose either option (direct connection is tested in this repo; adding a `470Ω` resistor adds protection):
- **Direct (tested)**: plug the **male** pin of **1 Male-to-Female wire** into **`J7`** (Pico `GP28`), and slide its **female** socket onto **`A7` (`D-` next to `A8` on the A-side row)** of the 24-pin breakout;
- **Optional `470Ω` in series**: insert a 2nd `470Ω` resistor from `J7` to empty hole `J23`, then connect `F23` to `A7` (A-side `D-`) with a Male-to-Female wire.

### Step 6: Wire `VBUS` and `GND` to the 24-Pin Breakout

Using **2 Male-to-Female jumper wires**:
1. (Suggested red): **male** pin into the right-side **red `+` rail** → **female** socket onto **`VBUS` / `VCC`** on the 24-pin breakout (any one of `A4 / A9 / B4 / B9`);
2. (Suggested black): **male** pin into the right-side **blue `-` rail** → **female** socket onto **`GND`** on the 24-pin breakout (4 interchangeable options: **`A1`**, **`A12`**, **`B1`**, or **`B12`**).
   - **Important**: Do **not** plug onto **`SGND`** (shield ground at the outer corner). Because the 4 `GND` pins are often not bridged on the breakout PCB itself, if the Pico does not work properly during testing, move this ground wire through the other valid `GND` pins (**`A1` / `A12` / `B1` / `B12`**) one by one.

---

## 5. Wiring Summary & Reference Photo

### Wiring Diagram

```text
Camera USB-C receptacle
      ↑ plugged in
USB-C male plug (24-pin breakout, both A and B sides exposed)
      │
      ├─ A7  D− ── [optional 470Ω] ── Pico GP28 (Pin 34 / J7)   serial TX (open-drain)
      ├─ A6  D+ ── 470Ω (required) ── Pico GP27 (Pin 32 / J9)   active-low reset
      ├─ A5  CC1 ─┐
      ├─ B5  CC2 ─┴─ 5.1kΩ ────────── Blue - rail (GND)
      ├─ VBUS (any one of A4/A9/B4/B9) ── Red + rail (Pico Pin 40 VBUS / 5V)
      └─ GND  (any one of A1/A12/B1/B12) ── Blue - rail (Pico Pin 38 GND)
```

> Note: **If `A6/A7` do not work, switch `D+/D−` to `B6/B7` (or unplug the 24-pin male plug, flip it 180°, and re-insert).**

### Reference Wiring Photo

![RP2040 Pico wired to the 24-pin USB-C breakout](images/hardware.png)

> Wire colors and board orientation in the photo are for visual reference only; follow the pin assignments in the diagram and steps above.

---

## 6. Pre-Power Checklist & Safe Incremental Verification

### 5-Point Check Before Plugging In

1. No short between the red `+` rail (5V) and blue `-` rail (GND).
2. Pico right-side pins counted accurately: **1 (`VBUS`), 3 (`GND`), 7 (`GP28`), 9 (`GP27`)**.
3. Both resistors (`470Ω` and `5.1kΩ`) span **different rows** (not shorted in a single 5-hole row) and have verified values.
4. `GP27` goes to **`D+`** and `GP28` goes to **`D−`** (never swapped).
5. On the 24-pin breakout silkscreen, confirm **`A5` + `B5`** (often asymmetric between rows) and **`GND`** (not `SGND`).

### Flash Pico & Verify Safely (Zero Flash Writes)

1. **Flash sender firmware** (`zve10_uart_od 15`, compiled with `-DOPEN_DRAIN`): hold Pico's white `BOOTSEL` button while plugging into USB, then copy the compiled `.uf2` file to the `RPI-RP2` drive. See [Pico sender setup](../pico/README.md).
2. **Test PC ↔ Pico first (camera unplugged)**: run `fastboot/pico/inspect_pico.py --port <PORT>` and confirm `zve10_uart_od 15` with `mode=0` and `push_pull_build=0`.
3. **Test Pico ↔ Camera reset line only (safest check; writes neither SRAM nor eMMC)**:
   - Make sure the camera has a battery installed, power switch `ON`, and the card access lamp is idle.
   - Plug the 24-pin breakout into the camera and run `fastboot/pico/reset_only.py --port <PORT>`.
   - **Expected result**: the camera immediately blacks out and reboots normally (and `GP28` reads `level=1`).
   - **Troubleshooting if the Pico does not work properly** (e.g., `reset_only.py` fails to reboot the camera, `GP28` stays at `level=0`, or the camera only shows "Mass Storage / Check the connected device" without rebooting):
     1. **Try another `GND` pin on the 24-pin USB-C breakout first**: the 4 signal `GND` pins are often not connected to each other on the breakout PCB and corner solder joints can have poor contact. All 4 valid `GND` options are **`A1` (A-side next to `A2`), `A12` (A-side next to `A11`), `B1` (B-side next to `B2`), and `B12` (B-side next to `B11`)**—avoid **`SGND`** at the outer corner, move the ground wire through the other `GND` pins one by one (e.g., if `A1` fails, try `B1`, `B12`, or `A12`), and re-run `reset_only.py` after each swap;
     2. **Check the other critical lines**: verify `A5+B5 → 5.1kΩ → GND` continuity and `GP27 → 470Ω → D+` pin placement;
     3. **Try alternate `D+/D−` or `VBUS` pins**: swap `D+/D−` together from **`A6/A7`** to **`B6/B7`** (or unplug the 24-pin plug, flip it 180°, and re-insert); if power contact seems unreliable, also try the other `VCC` pins (**`A4`**, **`A9`**, **`B4`**, **`B9`**).
4. **Enter Fastboot (SRAM only)**: once reset works, follow the [long-session guide](long-session.md) to run `inject_payload.py` → watch for the **0.4 s long LED flash** → swap to a normal USB-C cable to the computer **within 30 seconds** → run `host/bootstrap.py` to load `stage2` → use standard `fastboot` commands.

> **Unable to enter Fastboot?** Whether working alone or with an AI agent, try several equivalent pin combinations on the USB-C breakout if you suspect poor contact with the Pico. Power down and unplug the breakout before each change. Keep the Pico pins fixed and change one thing at a time. Try another GND (avoid SGND), then move D+/D− together from A6/A7 to B6/B7, then try another VBUS if needed. After each change, test with `reset_only.py` and record the wiring and result.

| Signal | Pico side (fixed) | Side A | Side B | Wiring rule |
|---|---|---|---|---|
| **GND** | Pin 38 · `GND` | `A1` / `A12` | `B1` / `B12` | Choose one of four, avoid `SGND` |
| **VBUS / VCC** | Pin 40 · `VBUS` | `A4` / `A9` | `B4` / `B9` | Choose one of four |
| **D+** | Pin 32 · `GP27` → 470 Ω (required) | `A6` | `B6` | Move with D− to the same side |
| **D−** | Pin 34 · `GP28` → 470 Ω (optional) | `A7` | `B7` | Move with D+ to the same side |
| **CC1 + CC2** | `GND` → 5.1 kΩ | `A5` (CC1) | `B5` (CC2) | Connect both pins |

**Check connections before swapping pins**

1. Disconnect USB and any other power from the Pico and unplug the USB-C breakout from the camera. Check that the Pico headers and both leads of each resistor sit firmly in the correct breadboard holes. Check both ends of every jumper wire.
2. If you have a multimeter, keep power disconnected. Use **continuity mode** to test each jumper end to end and each direct connection without a resistor. If continuity drops when you gently wiggle a connector, reseat or replace the wire. Lift one lead of each resistor and use **resistance mode** to check for about `470 Ω` or `5.1 kΩ` as appropriate. A silent continuity tester across a resistor does not prove an open circuit.

---

## 7. Copy-Paste AI Agent Prompts for Brick Recovery

If you break the camera's Linux system and cannot boot normally, open this repository in your AI coding Agent and paste the prompt that matches your situation (replacing the `[bracketed]` fields).

### Scenario A: First-Time Software Setup & Safe Hardware Verification (Read-Only + Reset Only)

```text
Please read AGENTS.md, fastboot/README.md, fastboot/docs/hardware.md, and fastboot/pico/README.md first.
I just assembled the Pico + 24-pin USB-C unbrick adapter on a [Windows / macOS] host. Please prepare the software environment and verify the hardware safely:
1. Create fastboot/.venv and install dependencies (on Windows, also verify PyUSB's libusb1 backend and that the fastboot CLI works);
2. Verify fastboot/prebuilt/ hashes and run the offline tests (check_abi.py and stage2 unit tests);
3. Detect my connected Pico serial port and run inspect_pico.py to confirm zve10_uart_od 15 in idle open-drain state;
4. After I confirm the camera is connected, test only reset_only.py to verify the reset line.
Hard rule: do NOT run any eMMC write command (no fastboot flash or restore_rescue.py writes), and ask for my confirmation before sending any command to hardware.
```

### Scenario B: Camera Won't Boot Linux — Enter Fastboot & Run Read-Only Diagnostics

```text
Please read AGENTS.md, fastboot/README.md, fastboot/docs/hardware.md, fastboot/docs/long-session.md, and fastboot/pico/PROTOCOL.md first.
My Sony ZV-E10 will not boot normally (symptom: [describe: black screen / boot loop / LED blink]). The Pico adapter is wired on port [COMxx or /dev/cu.usbmodemXXXX].
Please guide me step-by-step into fastboot for read-only diagnostics:
1. Confirm the Pico is idle with inspect_pico.py;
2. Remind me to have a standard USB-C cable ready, inject prebuilt/stage1.bin with inject_payload.py, and explicitly remind me to swap the camera USB-C cable to the computer within 30 seconds of the 0.4 s long LED flash;
3. Verify ZVE10-fastboot appears in fastboot devices, then load stage2 via host/bootstrap.py only while stage1 is running (never reload stage2 if already running);
4. Run read-only checks: fastboot getvar version-bootloader, fastboot getvar all, and fastboot oem partition;
5. [Optional, if I have a backup] Run host/backup_compare.py to compare suspect partitions ([e.g. nflasha3,nflasha7]) against my backup at [backup path] without writing anything.
Hard rule: read-only diagnostics only; do NOT run fastboot flash, write blocks, or auto-reboot. Stop and preserve logs on any error.
```

### Scenario C: Offline Backup Verification & Recovery Prep (Before Touching the Camera)

```text
Please read fastboot/docs/recovery.md and linux/docs/verification.md first.
I have an existing raw backup taken while my camera still booted, stored at: [absolute backup path].
Before connecting the camera, please validate my backup and prepare recovery images completely offline:
1. Verify manifest.json and SHA256SUMS in the backup directory;
2. Check whether offline-verification.json exists; if not, confirm the partition layout with me first, then generate offline-verification.json from read1/read2 and report any partitions that differed between the two reads;
3. For the partitions I plan to restore ([e.g. nflasha3,nflasha7]), run fastboot/host/restore_rescue.py with --prepare-only to slice, wrap sparse images, and verify every SHA-256 hash offline;
4. Report exact sizes, offsets, and hash check results.
Hard rule: do NOT connect to or write to the camera in this step, and never include boot0/boot1 or the partition table.
```

### Scenario D: Restore Specific Damaged User Partitions From a Verified Backup

```text
Please read AGENTS.md, fastboot/docs/recovery.md, and fastboot/docs/long-session.md first.
Offline preparation (--prepare-only) has already passed for my backup at [backup path]. The camera is ready for fastboot injection using Pico port [COMxx or /dev/cu.usbmodemXXXX].
I explicitly authorize restoring ONLY these user partitions: [e.g. nflasha3 or nflasha10] (do not touch any other partition).
Follow these safety rules strictly:
1. Confirm every target partition is in the supported 16 user partitions; never touch boot0/boot1 or the partition table;
2. Guide me through stage1 injection and the 30-second USB-C cable swap to the computer;
3. Before writing anything, print the exact target partition names, byte sizes, and SHA-256 hashes and wait for my explicit confirmation before running host/restore_rescue.py;
4. Wait for and verify the post-write readback SHA-256 check;
5. On any USB timeout, short read, hash mismatch, or uncertain write, stop immediately and keep all logs—never blindly retry;
6. Do not auto-reboot; report the readback verification result and wait for my approval before running fastboot reboot.
```

### Scenario E: Wiring or LED Blink Code Troubleshooting

```text
Please read fastboot/docs/hardware.md and fastboot/pico/PROTOCOL.md first.
Something went wrong while entering fastboot on my ZV-E10. Help me diagnose it read-only without blindly retrying writes:
- Step I ran: [e.g. reset_only.py / inject_payload.py / bootstrap.py]
- Camera screen and LED behavior: [e.g. "Mass Storage screen, no reboot" / "1 long 4 short blink" / "no response"]
- Console output or log path: [paste output or path]
Cross-check PROTOCOL.md error blink codes and hardware.md wiring points, and give me the smallest next check to isolate the fault.
Before swapping pins, guide me through disconnecting power and the camera and checking the Pico headers, resistors and both ends of each jumper. If I have a multimeter, help me test direct connections for continuity and measure resistor values in resistance mode.
If you suspect poor contact, guide me through equivalent USB-C breakout pin combinations. Power down before each change, change one thing at a time and test with reset_only.py. Do not blindly repeat injection.
```

### Scenario F: Camera Still Boots Into Linux Service Mode (No Fastboot Hardware Needed)

```text
Please read AGENTS.md, linux/README.md, and linux/docs/agent-workflow.md (plus linux/docs/jiritsu.md if the camera is on firmware 2.03).
I made a bad change on my ZV-E10, but it still boots and connects over the USB service interface. Please open one persistent session and inspect read-only first without blindly retrying mutations:
1. Verify host setup, exact camera firmware version, and the read-only preflight commands (busybox --list, /proc/mounts, /proc/meminfo, /proc/self/status);
2. Inspect the files or settings I changed ([describe what you changed or file paths]);
3. Propose the fix and wait for my confirmation before writing, then verify and finish with the documented cleanup order (verify -> remove temp/helper files -> unmount any dedicated tmpfs -> verify /usr read-only -> normal close -> instruct me to power off, unplug USB, and remove the battery for ~5 seconds).
```
