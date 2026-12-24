# Hướng dẫn cho người mới: Tự lắp mạch Fastboot cứu brick ZV-E10 & Bộ prompt AI cứu máy

**Tiếng Việt** | [English](beginner-assembly.md) | [简体中文](beginner-assembly.zh-CN.md) · [Hướng dẫn Fastboot](../README.vi.md) · [Sơ đồ đấu dây](hardware.vi.md) · [Khôi phục phân vùng](recovery.vi.md)

Hướng dẫn từng bước này được viết dành cho người **chưa từng có kinh nghiệm về điện tử, hàn mạch hay vi điều khiển**. Tài liệu chỉ rõ cách chọn mua linh kiện, lắp bộ nạp **Raspberry Pi Pico + breadboard + dây nối + điện trở + mạch chia chân USB-C đực 24 pin** để đưa Sony ZV-E10 vào chế độ fastboot, cách mở cửa sổ dòng lệnh cho người mới trên macOS/Windows, kèm theo **bộ prompt sẵn dùng cho AI Agent** dựa trên các quy tắc an toàn của kho lưu trữ này khi máy ảnh không khởi động được.

---

## 1. Mạch này làm được gì, tại sao phải dùng Pico & tại sao an toàn?

### Tại sao không cắm thẳng cáp USB từ máy tính mà phải dùng Pico RP2040 + bo USB-C 24P?

- **Cáp USB thường không nhận khi máy đã brick**: Cổng USB bình thường của máy ảnh chỉ xuất hiện sau khi hệ điều hành Linux bên trong khởi động xong. Khi máy bị kẹt khởi động (đen màn hình), Linux chưa chạy nên cắm thẳng vào máy tính sẽ không nhận thiết bị nào.
- **Đánh thức cổng BootROM nằm sẵn trong chip Sony CXD90045**: Ngay cả khi Linux hỏng, bên trong chip xử lý Sony vẫn luôn có mã gốc bất biến từ nhà máy gọi là **BootROM** (chạy trước cả Linux và bộ nhớ eMMC). Để mở BootROM qua cổng USB-C, máy ảnh cần đúng 3 tín hiệu điện thô mà cổng USB máy tính bình thường không thể tự tạo:
  1. Kéo `CC1/CC2` xuống `GND` qua điện trở **`5.1kΩ`** để kích hoạt giao tiếp phía USB-C của máy ảnh.
  2. Phát xung reset mức thấp cực ngắn (`10 µs`) qua điện trở bảo vệ **`470Ω`** vào chân `D+` (`GP27`).
  3. Truyền trình nạp `stage1.bin` qua chân `D−` (`GP28`) ở chế độ **`Open-Drain`** (chỉ kéo xuống `0V` hoặc thả nổi theo chuẩn phần cứng máy ảnh, không dùng đẩy-kéo 3.3V).
- **Vai trò từng món**: **Pico RP2040** đảm nhiệm việc phát chính xác chuỗi tín hiệu đó, còn **bo USB-C đực 24 pin** chỉ là đầu chuyển cơ khí đưa các chân `D+`, `D−`, `CC1`, `CC2` ẩn sâu trong giắc Type-C ra ngoài để cắm dây bằng tay — **không cần tháo vỏ máy ảnh hay hàn lên bo mạch chủ**.

### Giới hạn & mức độ an toàn

- **An toàn về điện phần cứng**: Firmware `zve10_uart_od 15` chạy chế độ `Open-Drain` (không đẩy 3.3V push-pull); đường reset có trở `470Ω` giới hạn dòng; chân nguồn `VBUS` dùng chuẩn `5V` USB.
- **Nạp `stage1` chỉ ghi vào SRAM khả biến**: Quá trình nạp nối tiếp qua Pico **chỉ ghi vào RAM (SRAM)**—**không** chạm vào eMMC, thẻ SD hay OTP. Tắt nguồn hoặc tháo pin là máy quay về nguyên trạng trước đó.
- **eMMC chỉ thay đổi khi chạy lệnh ghi tường minh**: Bộ nhớ trong chỉ bị ghi khi bạn chủ động chạy lệnh khôi phục (`restore_rescue.py` hoặc `fastboot flash`), và mọi lượt ghi bằng `restore_rescue.py` đều kiểm tra đọc lại đối chiếu mã băm SHA-256.
- **Phạm vi hỗ trợ**: Script khôi phục chỉ hỗ trợ **16 phân vùng người dùng**; **không** xử lý `boot0`/`boot1`, bảng phân vùng, RPMB/OTP hay lỗi phần cứng vật lý, và không thể giải quyết mọi nguyên nhân gây brick máy ảnh.
- Kho lưu trữ này **không** chứa firmware Sony hay bản sao lưu máy ảnh nào; để khôi phục bạn cần có bản sao lưu đã xác minh từ chính chiếc máy ảnh đó.
- Các bản ghi khôi phục phần cứng hiện có bao phủ firmware ZV-E10 `30110_05.2025031501` trên máy chủ macOS; upstream chưa xác nhận quy trình khôi phục fastboot đầy đủ trên Windows.

---

## 2. Danh sách linh kiện & kinh nghiệm tìm mua (không cần hàn)

Tất cả 7 món linh kiện (cộng thêm 1 sợi cáp dữ liệu USB-C sẵn có) đều rẻ và dễ mua. Hãy chọn loại **đã hàn sẵn hàng chân (pre-soldered headers)** để không cần mỏ hàn.

> **Mẹo tìm mua nhanh tại Việt Nam (Shopee / Lazada)**
> - **Các món 1, 3, 4, 5, 6, 7**: Tìm mua rất dễ trên **Shopee** (nên gom cùng 1–2 shop linh kiện điện tử/Arduino để tiết kiệm phí vận chuyển). Nhớ chuẩn bị **cáp USB-C truyền được dữ liệu** (không dùng cáp chỉ sạc 2 dây).
> - **Riêng món số 2 (Mạch chia USB Type-C ĐỰC 24P — `JCD`)**: Loại đầu đực đã hàn sẵn 2 hàng chân thỉnh thoảng khó tìm theo chữ trên Shopee. Nếu gõ từ khóa không ra bản hàn sẵn chân, bạn hãy lưu ảnh **`fastboot/docs/images/jcd-typec-male.jpg`** bên dưới rồi dùng tính năng **Tìm kiếm bằng hình ảnh** trên **Lazada / Shopee** là sẽ ra đúng mẫu bo `Type-C Male Double row straight needle`.

| STT | Tên linh kiện (giá tham khảo) | SL | Từ khóa tìm mua (Shopee / Lazada) | Phân loại BẮT BUỘC chọn | Tránh mua nhầm |
|---:|---|---:|---|---|---|
| 1 | **Raspberry Pi Pico (RP2040, 40 chân)** (~65k–110k) | 1 | `Raspberry Pi Pico Type-C hàn sẵn chân` | **Đã hàn sẵn 2 hàng chân** (20 chân mỗi bên = 40 chân), cổng Type-C (hoặc microUSB nếu có cáp data sẵn) | Tránh bản chưa hàn chân hoặc bản 44 chân lạ; tránh dùng cáp chỉ sạc |
| 2 | **Mạch chia chân USB Type-C ĐỰC 24P (`JCD`)** (~15k–35k) | 1 | `JCD Type-C Male 24P` hoặc tìm bằng ảnh `jcd-typec-male.jpg` | **Đầu cắm ĐỰC (lồi ra)**, lộ đủ 24 chân mặt A/B (`A5/B5/A6/A7/B6/B7/VBUS/GND`), **đã hàn sẵn 2 hàng chân** (`TYPE-C 公头`) | Tránh **Đầu Cái** (lỗ rỗng), tránh loại 4 pin / 6 pin, và tránh bo chưa hàn chân (nếu lỡ mua bo trơn thì cần mua kèm thanh *Header đực 2.54mm* ra tiệm nhờ chấm hàn) |
| 3 | **Breadboard cỡ trung 400 lỗ** (~15k–25k) | 1 | `Breadboard 400 lỗ` / `Test board 400 lỗ` | Tấm nhựa 400 lỗ đánh số `1..30`, có 2 thanh nguồn Đỏ (`+`) và Xanh (`-`) hai bên | Không cần loại 830 lỗ; tránh loại mini 170 lỗ (không đủ cắm Pico) |
| 4 | **Điện trở cắm lỗ `470Ω` 1/4W** (~3k–5k / túi) | 1–2 | `Điện trở 470R 1/4W` | Trị số **`470Ω`** (`470R`), màng kim loại hoặc màng than (**1 con bắt buộc** cho `GP27 → D+`, con thứ 2 tùy chọn bảo vệ `GP28 → D−`) | Tránh nhầm sang **`4.7kΩ` (`4K7`)**, **`470kΩ`** hoặc `47Ω` |
| 5 | **Điện trở cắm lỗ `5.1kΩ` 1/4W** (~3k–5k / túi) | 1 | `Điện trở 5.1K 1/4W` | Trị số **`5.1kΩ`** (`5K1`), loại chân cắm lỗ (**1 con bắt buộc** cho `CC1/CC2 → GND`) | Tránh nhầm sang **`51kΩ`** hoặc **`510Ω`** |
| 6 | **Dây cắm Dupont ĐỰC – CÁI** (~12k–20k / tép) | 6+ | `Dây cắm breadboard đực cái 20cm` (hoặc 10cm) | 1 đầu kim nhọn (cắm breadboard) + 1 đầu lỗ nhựa vuông đen (chụp vào chân bo 24P) | Tránh mua nhầm tép Cái–Cái |
| 7 | **Dây cắm Dupont ĐỰC – ĐỰC** (~12k–20k / tép) | 2–4 | `Dây cắm breadboard đực đực 10cm` | Cả 2 đầu đều là kim nhọn (nối ngắn giữa các lỗ trên breadboard) | Tránh mua nhầm tép Cái–Cái |
| 8 | **Cáp dữ liệu USB-C tiêu chuẩn** | 1 | Cáp Type-C truyền data | Dùng cắm nối máy ảnh sang máy tính sau khi kích `stage1` | Không dùng cáp chỉ sạc 2 lõi |

### Ảnh mẫu từng linh kiện thực tế

![Mẫu bo JCD Type-C Male 24P hàn sẵn 2 hàng chân (dùng để nhận diện hoặc tìm bằng ảnh)](images/jcd-typec-male.jpg)

![Hai kiểu bo chia USB-C đực 24 pin (chân gập 90 độ và chân thẳng hai hàng)](images/24-pin-usbc.webp)

### Cách nhận biết & phân biệt đúng hai điện trở `5.1kΩ` và `470Ω`

![Bảng nhận biết vòng màu điện trở 5.1kΩ và 470Ω loại 4 vạch và 5 vạch](images/resistor-color-codes.png)

> **Lưu ý cho người mới (điện trở không phân biệt chiều cắm):**
> - **Loại 4 vạch màu (sai số 5%, thân kem/vàng nhạt)** hoặc **5 vạch màu (sai số 1%, thân xanh dương)** đều dùng được miễn đúng trị số:
>   - **`5.1kΩ`** (cắm tại Cột 28, kéo `A5/B5` xuống `GND`): 4 vạch **Xanh lá (5) – Nâu (1) – Đỏ (×100) – Nhũ vàng (±5%)** | 5 vạch **Xanh lá (5) – Nâu (1) – Đen (0) – Nâu (×10) – Nâu (±1%)**.
>   - **`470Ω`** (cắm từ `22b → 25b`, nối giữa `GP27` và `D+`): 4 vạch **Vàng (4) – Tím (7) – Nâu (×10) – Nhũ vàng (±5%)** | 5 vạch **Vàng (4) – Tím (7) – Đen (0) – Đen (×1) – Nâu (±1%)**.
> - Luôn đọc nhãn túi đựng hoặc đo lại bằng đồng hồ vạn năng để tránh nhầm với `4.7kΩ` (`4K7`), `51kΩ` hay `510Ω`.

---

## 3. Kiến thức nền trong 3 phút (hiểu rõ 4 linh kiện chính)

### 3.1 Cách hoạt động của Breadboard 400 lỗ

![Cấu tạo nối ngầm bên trong breadboard 400 lỗ](images/breadboard.jpg)

Các thanh kẹp kim loại bên trong breadboard tự động nối thông một số nhóm lỗ với nhau:

1. **Hai dải nguồn dọc hai bên (`POWER RAILS`)**:
   - Đường vạch đỏ dấu `+` thông liền theo chiều dài (dùng làm đường **5V / `VBUS`**).
   - Đường vạch xanh dấu `-` thông liền theo chiều dài (dùng làm đường **Mass / `GND`**).
   - *Lưu ý: Hai thanh nguồn ở hai mép đối diện tách rời nhau (trên loại breadboard dài 830 lỗ, vạch nguồn còn thường bị ngắt đôi ở chính giữa).*
2. **Các hàng lỗ cắm ở giữa (`a–e` một bên, `f–j` một bên, đánh số `1–30`)**:
   - **Mỗi nhóm 5 lỗ cùng cột số (ví dụ `1a–1e` hoặc `1f–1j`) nối thông với nhau bên trong**.
   - Các cột số khác nhau thì **không** thông với nhau.
3. **Rãnh chia ở chính giữa (`DIP SUPPORT`)**:
   - Hàng `e` và hàng `f` hoàn toàn cách ly nhau. Cắm Pico vắt ngang qua rãnh giữa này giúp hai hàng chân của Pico tách biệt hoàn toàn.
4. **Quy tắc cắm điện trở**:
   - Luôn cắm hai chân của một con điện trở vào **hai vị trí tách biệt** (ví dụ hai cột số khác nhau, hoặc từ một lỗ hàng giữa lên dải nguồn `-`).
   - **Không bao giờ** cắm cả hai chân điện trở vào cùng một nhóm 5 lỗ thông nhau (ví dụ `22g` và `22j`)—kẹp đồng bên trong sẽ làm đoản mạch (nối tắt) điện trở.

### 3.2 Dây Dupont đầu Đực và đầu Cái

![Dây nối Dupont đầu Đực-Cái](images/jump_key.jpg)

- **Đầu Đực (góc dưới bên trái trong ảnh)**: có kim kim loại nhô ra → cắm vào **lỗ trên breadboard**.
- **Đầu Cái (góc trên bên phải trong ảnh)**: đầu nhựa vuông màu đen → chụp lên **chân kim loại trên bo USB-C 24 pin**.
- Màu vỏ dây **không** ảnh hưởng đến tín hiệu điện—chỉ giúp dễ phân biệt bằng mắt.

### 3.3 Cách đọc sơ đồ 40 chân Raspberry Pi Pico

![Sơ đồ chân Raspberry Pi Pico](images/pico-r3-pinout.svg)

Đừng nhầm giữa **số thứ tự chân vật lý (Pin 1–40)** và **tên chân GPIO (GP0–GP28)**. Dự án này chỉ dùng **4 chân, tất cả đều nằm cùng một hàng cạnh của Pico**.

Khi giữ Pico **ngửa mặt lên trên** (mặt có con chip và nút trắng `BOOTSEL` hướng về phía bạn), tính từ phía **đầu cổng USB của Pico** đếm đi:

| Thứ tự tính từ đầu USB | Chân vật lý | Tên tín hiệu | Vai trò trong dự án |
|---:|---|---|---|
| **Chân thứ 1** | Pin 40 | **`VBUS`** | Ngõ ra nguồn 5V → `VBUS` của máy ảnh |
| **Chân thứ 3** | Pin 38 | **`GND`** | Mass → `GND` máy ảnh và điện trở `5.1kΩ` |
| **Chân thứ 7** | Pin 34 | **`GP28`** | Cổng truyền nối tiếp TX (`open-drain`) → `D−` máy ảnh |
| **Chân thứ 9** | Pin 32 | **`GP27`** | Xung reset phần cứng → qua trở `470Ω` vào `D+` máy ảnh |

> **Tránh đếm nhầm lệch 1 chân**: chân thứ 8 (Pin 33) là `AGND` và chân thứ 10 (Pin 31) là `GP26`. Hãy đếm kỹ đúng thứ tự **1, 3, 7, 9**. Chân `GP29` (`MULTI_RX`) để trống không nối.

### 3.4 Cách đọc bo chia chân USB-C đực 24 pin (`JCD`)

Dù dùng bản **chân thẳng 2 hàng** (`fastboot/docs/images/jcd-typec-male.jpg`) hay **chân gập 90°** (`fastboot/docs/images/24-pin-usbc.webp`):

1. **Tuyệt đối không cắm thẳng hàng chân đôi này xuống breadboard**: Bo dùng 2 hàng chân (mặt A một hàng, mặt B một hàng). Nếu ấn thẳng xuống các hàng lỗ của breadboard, bạn sẽ **làm chập toàn bộ từng cặp chân mặt A với mặt B**! Hãy để rời bo bên ngoài và nối bằng **đầu Cái** của dây Dupont.
2. **Đọc đúng nhãn chữ in trên mặt ngửa `TYPE-C 公头` (từ trái sang phải: chân 1 → 13)**:
   - **Hàng Trước (13 chân)**: `GND (1)` · `A11 (2)` · `A10 (3)` · `VCC (4)` · `A8 (5)` · **`D- (6)`** · **`D+ (7)`** · **`A5 (8)`** · **`VCC (9)`** · `A3 (10)` · `A2 (11)` · `GND (12)` · `SGND (13)`
   - **Hàng Sau (13 chân)**: chân số **5** tính từ trái sang trên hàng sau chính là **`B5` (`CC2`)**.
   - **Tránh nhầm `SGND`**: Chân số `13` ở mép ngoài cùng ghi **`SGND`** là mass vỏ bọc chống nhiễu — **không được cắm vào `SGND`**.
   - **Mẹo quan trọng về 4 chân `GND` (`A1 / A12 / B1 / B12`)**: Trên nhiều bo giá rẻ, 4 chân `GND` tín hiệu không được mạch đồng nối thông nhau sẵn trên PCB. Nếu khi thử thấy Pico không reset được máy ảnh, hãy rút dây mass chuyển lần lượt qua các chân `GND` hợp lệ khác (`chân 1` / `chân 12` hàng trước, hoặc `chân 1` / `chân 12` hàng sau — luôn tránh `SGND`).

---

## 4. Sơ đồ cắm dây 1:1 trực quan (khuyên dùng cho người mới)

> **Rút cả Pico và máy ảnh ra khỏi nguồn trong lúc đang cắm dây.**

Hình vẽ 1:1 dưới đây minh họa trực tiếp cách cắm chuẩn theo **bo `JCD Type-C đực 24P`** khi đặt breadboard **nằm ngang** (xoay trái 90° so với chiều dọc: cổng USB của Pico quay sang **bên trái**, cột `1` ở trái → `30` ở phải; nửa trên gồm các hàng `j–f`, nửa dưới gồm các hàng `e–a`):

![Sơ đồ cắm dây 1:1 hoàn chỉnh với Pico RP2040 và bo JCD Type-C 24P](images/wiring-jcd-24pin.png)

> **Hiểu nhanh mạch nối ngầm trong hình trên:**
> 1. **Hai thanh nguồn ngang (`-` và `+`)**: Toàn bộ các lỗ trên cùng hàng màu xanh (`-`) thông nhau theo chiều ngang; tương tự với hàng màu đỏ (`+`).
> 2. **Cột dọc 5 lỗ (`j-i-h-g-f`)**: Trong cùng một số cột (ví dụ cột `28`), 5 lỗ `j, i, h, g, f` nối thông ngầm bên dưới — đó là lý do `28i`, `28h`, `28g` tự động nối chung với chân điện trở `5.1kΩ` mà không cần thêm dây nối.
> 3. **Rãnh giữa cách ly**: Nửa trên (`j..f`) và nửa dưới (`e..a`) hoàn toàn tách rời nhau. Điện trở `470Ω` cắm bắc ngang từ cột `22` sang cột `25` nên không bị nối tắt.

### Các bước cắm đúng từng lỗ theo sơ đồ 1:1 trên:

- **Bước 0 — Đặt Pico lên breadboard**: Đặt Pico mặt ngửa (nút `BOOTSEL` nhìn thấy, đầu USB quay sang trái) vắt ngang qua rãnh giữa ở **cột `1` đến `20`**: hàng chân trên cắm vào **`1g–20g`** (hở 3 hàng `h-i-j` phía trên để cắm dây), hàng chân dưới cắm vào **`1b–20b`**.
- **Bước 1 — Bắc nguồn sang dải nguồn trên (dùng 2 dây Đực–Đực ngắn)**:
  - `1h` (`VBUS 5V`) → dải **Đỏ (`+`)** phía trên;
  - `3h` (`GND`) → dải **Xanh (`-`)** phía trên.
- **Bước 2 — Cấp `VCC` & `GND` ra bo JCD 24P (dùng 2 dây Đực–Cái)**:
  - Dải **Đỏ (`+`)** → chụp **Chân số 9 Hàng Trước (`VCC`)** *(hoặc chân 4 `VCC` đều được)*;
  - Dải **Xanh (`-`)** → chụp **Chân số 1 Hàng Trước (`GND`)** *(lưu ý tránh `SGND` ở chân 13)*.
- **Bước 3 — Đấu điện trở `5.1kΩ` kéo xuống `GND` cho `CC1` và `CC2` tại Cột `28`**:
  - Cắm **điện trở `5.1kΩ`** nối từ lỗ **`28i`** thẳng lên **dải Xanh (`-` / `GND`)** ngay phía trên cột 28;
  - Dây Đực–Cái 1: từ lỗ **`28h`** (chung cột `28` với điện trở) → chụp **Chân số 8 Hàng Trước (`A5` / `CC1`)**;
  - Dây Đực–Cái 2: từ lỗ **`28g`** (chung cột `28` với điện trở) → chụp **Chân số 5 Hàng Sau (`B5` / `CC2`)**.
- **Bước 4 — Đấu đường Reset `470Ω` (`GP27 → 470Ω → D+`)**:
  - Dây Đực–Đực (Cam): từ lỗ **`9h`** (ngay trên chân `GP27`) vòng xuống nửa dưới cắm vào lỗ **`22d`**;
  - Cắm **điện trở `470Ω` (bắt buộc)** bắc ngang từ lỗ **`22b`** sang lỗ **`25b`**;
  - Dây Đực–Cái (Trắng): từ lỗ **`25d`** (chung cột `25` với đầu kia của điện trở) → chụp **Chân số 7 Hàng Trước (`D+`)**.
- **Bước 5 — Đấu đường dữ liệu nối tiếp (`GP28 → D−`)**:
  - Dây Đực–Cái (Nâu): từ lỗ **`7h`** (ngay trên chân `GP28`) → chụp thẳng **Chân số 6 Hàng Trước (`D-`)** *(có thể nối thêm một con trở `470Ω` nối tiếp ở đường này nếu muốn bảo vệ thêm)*.

### Bảng tra cứu 6 đường dây chi tiết & sơ đồ nguyên lý

Dù bạn đặt breadboard xoay ngang (như sơ đồ 1:1 ở trên) hay đặt dọc theo hướng dẫn gốc trong [hardware.vi.md](hardware.vi.md) (cắm Pico tại `C1–C20` / `H1–H20`, dây cắm ra `J1/J3/J7/J9`, trở `470Ω` sang `J22`, trở `5.1kΩ` tại `J25` lên dải `-`), **6 đường dây phải tuân thủ đúng bảng sau**:

| Bước | Màu dây minh họa | Điểm đầu (Pico / Breadboard) | Linh kiện đi qua | Điểm cuối (Bo JCD 24P) | Chức năng |
|---:|---|---|---|---|---|
| **1 & 2** | Đỏ | `1h` (`VBUS 5V` / Pin 40) → thanh `+` (cột `2 → 23`) | Nối thẳng | Hàng trước — Chân **`9` (`VCC`)** *(hoặc chân `4`)* | Đưa `5V` sang kích hoạt bộ phát hiện `VBUS` PHY trên BootROM máy ảnh |
| **1 & 2** | Nâu / Đen | `3h` (`GND` / Pin 38) → thanh `-` (cột `4 → 22`) | Nối thẳng | Hàng trước — Chân **`1` (`GND`)** *(tránh `SGND`)* | Nối Mass chung giữa máy tính, Pico và Sony ZV-E10 |
| **3** | Xanh dương | `28h` → `28i` → thanh `-` (`GND`) | **Điện trở `5.1kΩ`** (cột `28`) | Hàng trước — Chân **`8` (`A5 / CC1`)** | Kéo chân `CC1` xuống `GND` qua trở `5.1kΩ` |
| **3** | Xanh lá | `28g` → `28i` → thanh `-` (`GND`) | **Chung trở `5.1kΩ`** (cột `28`) | Hàng sau — Chân **`5` (`B5 / CC2`)** | Kéo chân `CC2` xuống `GND` cùng với `CC1` |
| **4** | Cam & Trắng | `9h` (`GP27` / Pin 32) → `22d` | **Điện trở `470Ω`** (`22b → 25b`) → `25d` | Hàng trước — Chân **`7` (`D+`)** *(A6)* | Gửi xung reset `10 µs` vào `D+` (trở `470Ω` bắt buộc) |
| **5** | Nâu | `7h` (`GP28` / Pin 34) | Nối thẳng *(hoặc trở `470Ω` tùy chọn)* | Hàng trước — Chân **`6` (`D-`)** *(A7)* | Truyền UART `48000 baud` Open-Drain nạp `stage1.bin` |

> Lưu ý: **Nếu `A6/A7` không hoạt động, hãy đổi cặp `D+/D−` sang `B6/B7` (hoặc rút đầu đực 24 pin ở máy ảnh ra, xoay ngược 180° rồi cắm lại).**

![Sơ đồ nguyên lý mạch kích BootROM Sony ZV-E10 giữa Raspberry Pi Pico và bo JCD Type-C 24P](images/schematic-pico-usbc.png)

- **Tại sao nối thẳng 5V từ Pico sang máy ảnh?** Sony ZV-E10 hoạt động ở chế độ **Device / Sink** (chỉ nhận nguồn, không xuất ngược 5V ra ngoài). Đường `VBUS 5V` (Pin 40) lấy điện từ cổng USB máy tính truyền sang `VCC` để kích hoạt bộ phát hiện `VBUS` trên PHY của BootROM (giống khi cắm cáp USB thường).
- **Vai trò của `GP27` (`470Ω`), `GP28` và `5.1kΩ`**: `GP27 → 470Ω → D+` gửi xung reset `10 µs`; `GP28 → D−` truyền `stage1.bin` qua UART `48000 baud` chế độ `Open-Drain` (tuyệt đối không dùng push-pull 3.3V); hai chân `A5 + B5` nối chung qua `5.1kΩ` xuống `GND`.

![Ảnh chụp thực tế mạch RP2040 Pico nối với bo USB-C 24 pin](images/hardware.png)

> Màu dây và cách bố trí trong ảnh chụp thực tế là để tham khảo; bạn chỉ cần nối đúng cặp chân theo sơ đồ 1:1 và bảng tóm tắt ở trên.

---

## 5. Cách mở cửa sổ lệnh (Terminal / PowerShell) & chuẩn bị môi trường cho người mới

### Trên macOS (Terminal)

1. Mở **Terminal** bằng cách nhấn `Command + Space`, gõ `Terminal` rồi bấm `Enter` *(hoặc nhấp chuột phải vào thư mục `fastboot` → **Dịch vụ (Services) → New Terminal at Folder**)*.
2. Nếu mở Terminal từ Spotlight, gõ `cd ` (có 1 dấu cách ở cuối) rồi **kéo thả thư mục `fastboot`** từ Finder vào cửa sổ Terminal, sau đó bấm `Enter`.
3. Cài công cụ cần thiết (`libusb`, `android-platform-tools` chứa `fastboot`) và môi trường Python theo [hướng dẫn Fastboot](../README.vi.md):
   ```sh
   brew install libusb android-platform-tools
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

### Trên Windows 10/11 (PowerShell & Driver Zadig)

1. **Cài Python 3.10+** từ `python.org/downloads`: khi chạy file cài `.exe`, **nhớ tích chọn ô `Add python.exe to PATH` ở dưới cùng** trước khi bấm *Install Now*.
2. **Cách mở PowerShell ngay bên trong thư mục `fastboot`** (không cần gõ `cd`):
   - Mở thư mục `fastboot` bằng **File Explorer** → **nhấp chuột vào thanh địa chỉ ở phía trên cùng** → gõ `powershell` → bấm **`Enter`** *(hoặc trên Windows 11 bấm chuột phải vào khoảng trống trong thư mục → chọn `Open in Terminal`)*.
3. **Cài gói phụ thuộc Python**:
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   *(Cũng cần tải Android Platform-Tools có `fastboot.exe` và trỏ qua PATH hoặc tham số `--fastboot`, xem [hướng dẫn khôi phục](recovery.vi.md).)*
4. **Lưu ý cổng COM & driver Zadig trên Windows**:
   - **Cổng COM của Pico**: Khi cắm Pico bình thường (không giữ nút `BOOTSEL`), Windows tự nhận là `USB Serial Device (COMx)` — **không dùng Zadig ghi đè lên Pico**. Để xem số cổng COM, bấm `Win + X` → **Device Manager** → mục **Ports (COM & LPT)** (ví dụ `COM5`) rồi truyền `--port COM5`.
   - **Driver cho Fastboot ZV-E10**: Khi máy ảnh đã kích `stage1` và chuyển cáp USB-C sang máy tính, nếu `fastboot devices` chưa nhận thiết bị `18D1:4EE0`, hãy tải [Zadig](https://zadig.akeo.ie/) (chạy quyền Administrator) → bật **Options → List All Devices** → chọn thiết bị USB ID **`18D1:4EE0`** → cài driver **`WinUSB`** hoặc **`libusbK`** (lưu ý: `fastboot/` dùng cho bước recovery khác với `libusb-win32` của `linux/` dịch vụ USB; tham khảo thêm ghi chú hỗ trợ Windows trong tài liệu chính trước khi ghi).

---

## 6. Kiểm tra trước khi cấp nguồn & kiểm thử từng bước an toàn (không ghi Flash)

### Kiểm tra 6 điểm trước khi cắm điện

1. **Hướng Breadboard & Pico**: Nửa trên là `j-i-h-g-f`, nửa dưới là `e-d-c-b-a`; cổng USB Pico quay sang **trái**, nút `BOOTSEL` ở **dưới**, cắm từ cột `1` đến `20` (`1g..20g` & `1b..20b`).
2. **4 lỗ hàng `h` của Pico**: Chỉ cắm dây ở `1h` (`5V`), `3h` (`GND`), `7h` (`GP28`), `9h` (`GP27`); không cắm nhầm vào cột `2` (`VSYS`).
3. **Không chập điện trở**: Điện trở `5.1kΩ` cắm dọc từ thanh `-` xuống `28i`; điện trở `470Ω` cắm ngang từ `22b` sang `25b`, và đã xác nhận đúng vạch màu / trị số.
4. **Đúng mặt bo JCD Type-C 24P**: Mặt chữ hướng lên trên, đầu kim loại hướng xuống dưới; hàng trước nối chân `1, 6, 7, 8, 9`; hàng sau chỉ nối chân `5 (B5)` — tuyệt đối không cắm nhầm `SGND`.
5. **An toàn dây `5V` & `GND`**: Dây đỏ (`5V`) và dây đen/nâu (`GND`) cắm chặt vào đúng chân, không bị tưa sợi chạm sang `D+` hoặc `D−` và không chập giữa hai thanh `+` / `-`.
6. **Firmware Pico sẵn sàng**: Đã nạp đúng firmware `zve10_uart_od 15` (biên dịch với `-DOPEN_DRAIN`) vào Raspberry Pi Pico.

### Nạp firmware Pico & kiểm tra an toàn (không ghi Flash)

1. **Nạp firmware gửi** (`zve10_uart_od 15`, biên dịch với cờ `-DOPEN_DRAIN`): nhấn giữ nút trắng `BOOTSEL` trên Pico trong khi cắm cáp USB vào máy tính, rồi chép tệp `.uf2` đã biên dịch vào ổ đĩa `RPI-RP2`. Xem [Cài đặt Pico gửi tín hiệu](../pico/README.vi.md).
2. **Kiểm tra Máy tính ↔ Pico trước (chưa cắm vào máy ảnh)**: chạy `fastboot/pico/inspect_pico.py --port <PORT>` và xác nhận kết quả hiển thị `zve10_uart_od 15` với `mode=0` và `push_pull_build=0`.
3. **Chỉ kiểm tra đường reset Pico ↔ Máy ảnh (bước kiểm tra an toàn nhất; không ghi SRAM hay eMMC)**:
   - Đảm bảo máy ảnh đã lắp pin, công tắc nguồn đang `ON`, và đèn báo truy cập thẻ nhớ không nhấp nháy.
   - Cắm bo USB-C 24 pin vào máy ảnh và chạy `fastboot/pico/reset_only.py --port <PORT>`.
   - **Kết quả kỳ vọng**: màn hình máy ảnh lập tức tắt phụt và máy khởi động lại bình thường (đồng thời `GP28` đọc được `level=1`).
   - **Xử lý sự cố nếu Pico không hoạt động đúng** (ví dụ `reset_only.py` không reset được máy ảnh, `GP28` kẹt ở `level=0`, hoặc máy ảnh chỉ hiện màn hình "Mass Storage / Check the connected device" mà không khởi động lại):
     1. **Thử đổi sang chân `GND` khác trên bo USB-C 24 pin trước**: 4 chân `GND` tín hiệu thường không nối thông sẵn trên PCB và mối hàn ở góc dễ tiếp xúc kém. Cả 4 chân `GND` hợp lệ gồm **`A1` (chân 1 hàng A), `A12` (chân 12 hàng A), `B1` (chân 1 hàng B), và `B12` (chân 12 hàng B)**—tránh **`SGND`** (chân 13 ở góc ngoài), hãy lần lượt chuyển dây mass qua các chân `GND` còn lại và chạy lại `reset_only.py` sau mỗi lần đổi;
     2. **Kiểm tra lại các đường dây quan trọng khác**: kiểm tra độ tiếp xúc của `A5+B5 → 5.1kΩ → GND` và vị trí chân `GP27 → 470Ω → D+`;
     3. **Thử cặp `D+/D−` hoặc chân `VBUS` dự phòng**: đổi cả cặp `D+/D−` từ **`A6/A7`** sang **`B6/B7`** (hoặc rút đầu đực 24 pin ra, xoay 180° rồi cắm lại); nếu nghi ngờ tiếp xúc nguồn chập chờn, thử đổi sang các chân `VCC` khác (**`A4`**, **`A9`**, **`B4`**, **`B9`**).
4. **Vào Fastboot (chỉ nạp SRAM)**: khi kiểm tra reset đã ổn định, làm theo [hướng dẫn phiên làm việc dài](long-session.vi.md) để chạy `inject_payload.py` → canh **nháy LED dài 0,4 giây** → đổi sang cắm cáp USB-C thường nối máy ảnh vào máy tính **trong vòng 30 giây** → chạy `host/bootstrap.py` để nạp `stage2` → sử dụng các lệnh `fastboot` tiêu chuẩn.

> **Không vào được Fastboot?** Dù tự kiểm tra hay nhờ AI Agent hỗ trợ, nếu nghi ngờ kết nối giữa Pico và bo chuyển USB-C tiếp xúc kém, hãy thử vài tổ hợp chân cùng chức năng trên bo chuyển. Trước mỗi lần đổi, hãy ngắt nguồn và rút bo chuyển. Giữ nguyên các chân phía Pico và mỗi lần chỉ đổi một mục. Thử chân GND khác (tránh SGND), sau đó chuyển cả cặp D+/D− từ A6/A7 sang B6/B7, rồi thử chân VBUS khác nếu cần. Sau mỗi lần đổi, kiểm tra bằng `reset_only.py` và ghi lại cách đấu dây cùng kết quả.

| Tín hiệu | Phía Pico (giữ nguyên) | Mặt A | Mặt B | Cách đấu |
|---|---|---|---|---|
| **GND** | Pin 38 · `GND` | `A1` / `A12` | `B1` / `B12` | Chọn 1 trong 4, tránh `SGND` |
| **VBUS / VCC** | Pin 40 · `VBUS` | `A4` / `A9` | `B4` / `B9` | Chọn 1 trong 4 |
| **D+** | Pin 32 · `GP27` → 470 Ω (bắt buộc) | `A6` | `B6` | Đổi cùng D− sang cùng một mặt |
| **D−** | Pin 34 · `GP28` → 470 Ω (tùy chọn) | `A7` | `B7` | Đổi cùng D+ sang cùng một mặt |
| **CC1 + CC2** | `GND` → 5.1 kΩ | `A5` (CC1) | `B5` (CC2) | Nối cả hai chân |

**Kiểm tra tiếp xúc trước khi đổi chân**

1. Rút cáp USB và ngắt mọi nguồn điện khác của Pico, rồi rút bo chuyển USB-C khỏi máy ảnh. Kiểm tra xem hàng chân Pico và hai chân mỗi điện trở đã cắm chắc, đúng lỗ trên breadboard chưa. Kiểm tra cả hai đầu từng dây Dupont.
2. Nếu có đồng hồ vạn năng, vẫn ngắt nguồn và dùng **thang đo thông mạch** để kiểm tra hai đầu từng dây Dupont và từng đoạn nối trực tiếp không qua điện trở. Nếu tiếp xúc chập chờn khi lay nhẹ đầu dây, hãy cắm lại hoặc thay dây. Rút một chân điện trở và dùng **thang đo điện trở** để kiểm tra giá trị có gần `470 Ω` hoặc `5.1 kΩ` theo sơ đồ không. Đồng hồ không kêu khi đo qua điện trở chưa đủ để kết luận đứt mạch.

---

## 7. Bộ prompt AI Agent chép-dán để cứu brick máy ảnh

Nếu bạn sửa nhầm hệ thống Linux của máy ảnh khiến máy không khởi động bình thường được, hãy mở kho lưu trữ này trong AI coding Agent của bạn và dán đúng đoạn prompt tương ứng với tình huống gặp phải (thay thế các phần trong `[ngoặc vuông]`).

### Tình huống A: Cài đặt phần mềm lần đầu & kiểm tra phần cứng an toàn (Chỉ đọc + Chỉ thử Reset)

```text
Hãy đọc AGENTS.md, fastboot/README.vi.md, fastboot/docs/hardware.vi.md và fastboot/pico/README.vi.md trước.
Mình vừa lắp xong bộ mạch nạp Pico + USB-C 24 pin trên máy tính [Windows / macOS]. Hãy chuẩn bị môi trường phần mềm và kiểm tra phần cứng theo cách an toàn:
1. Tạo fastboot/.venv và cài đặt các gói phụ thuộc (trên Windows, kiểm tra thêm backend libusb1 của PyUSB và đảm bảo fastboot CLI hoạt động);
2. Kiểm tra mã băm trong fastboot/prebuilt/ và chạy các bài kiểm thử ngoại tuyến (check_abi.py và unit test của stage2);
3. Tìm cổng serial của Pico đang cắm và chạy inspect_pico.py để xác nhận zve10_uart_od 15 đang ở trạng thái idle open-drain;
4. Sau khi mình xác nhận đã cắm vào máy ảnh, chỉ chạy reset_only.py để kiểm tra đường reset.
Quy tắc cứng: KHÔNG chạy bất kỳ lệnh ghi eMMC nào (không chạy fastboot flash hay thao tác ghi của restore_rescue.py), và phải hỏi mình xác nhận trước khi gửi bất kỳ lệnh nào xuống phần cứng.
```

### Tình huống B: Máy ảnh không khởi động được Linux — Vào Fastboot & chạy chẩn đoán chỉ đọc

```text
Hãy đọc AGENTS.md, fastboot/README.vi.md, fastboot/docs/hardware.vi.md, fastboot/docs/long-session.vi.md và fastboot/pico/PROTOCOL.md trước.
Máy Sony ZV-E10 của mình không khởi động bình thường được (biểu hiện: [mô tả: màn hình đen / kẹt khởi động lặp / đèn LED nháy]). Bộ Pico đang cắm ở cổng [COMxx hoặc /dev/cu.usbmodemXXXX].
Hãy hướng dẫn mình từng bước vào fastboot để chẩn đoán ở chế độ chỉ đọc:
1. Xác nhận Pico đang rỗi bằng inspect_pico.py;
2. Nhắc mình chuẩn bị sẵn cáp USB-C thường, nạp prebuilt/stage1.bin bằng inject_payload.py, và nhắc rõ mình rút chuyển cáp USB-C của máy ảnh sang máy tính trong vòng 30 giây sau khi đèn LED nháy dài 0.4 giây;
3. Xác minh ZVE10-fastboot đã hiện trong fastboot devices, sau đó chỉ nạp stage2 qua host/bootstrap.py khi stage1 đang chạy (tuyệt đối không nạp lại stage2 nếu đã chạy sẵn);
4. Chạy các lệnh kiểm tra chỉ đọc: fastboot getvar version-bootloader, fastboot getvar all và fastboot oem partition;
5. [Tùy chọn, nếu có bản sao lưu] Chạy host/backup_compare.py để đối chiếu các phân vùng nghi ngờ ([ví dụ nflasha3,nflasha7]) với bản sao lưu tại [đường dẫn backup] mà không ghi gì vào máy.
Quy tắc cứng: chỉ chẩn đoán đọc; KHÔNG chạy fastboot flash, không ghi block hay tự ý reboot. Dừng ngay và giữ lại log nếu có bất kỳ lỗi nào.
```

### Tình huống C: Xác minh bản sao lưu ngoại tuyến & chuẩn bị file khôi phục (trước khi chạm vào máy ảnh)

```text
Hãy đọc fastboot/docs/recovery.vi.md và linux/docs/verification.md trước.
Mình đã có một bản sao lưu thô lấy từ lúc máy ảnh còn chạy bình thường, lưu tại: [đường dẫn tuyệt đối tới thư mục backup].
Trước khi kết nối máy ảnh, hãy kiểm tra hợp lệ bản sao lưu và chuẩn bị sẵn ảnh khôi phục hoàn toàn ngoại tuyến:
1. Kiểm tra manifest.json và SHA256SUMS trong thư mục sao lưu;
2. Kiểm tra xem offline-verification.json đã có chưa; nếu chưa, xác nhận lại bố cục phân vùng với mình trước rồi tạo offline-verification.json từ read1/read2 và báo cáo mọi phân vùng có khác biệt giữa hai lượt đọc;
3. Với các phân vùng mình dự kiến khôi phục ([ví dụ nflasha3,nflasha7]), chạy fastboot/host/restore_rescue.py với cờ --prepare-only để cắt phân vùng, đóng gói ảnh sparse và xác minh từng mã băm SHA-256 ngoại tuyến;
4. Báo cáo kích thước chính xác, offset và kết quả kiểm tra mã băm.
Quy tắc cứng: KHÔNG kết nối hay ghi vào máy ảnh ở bước này, và tuyệt đối không bao gồm boot0/boot1 hay bảng phân vùng.
```

### Tình huống D: Khôi phục các phân vùng người dùng bị hỏng từ bản sao lưu đã xác minh

```text
Hãy đọc AGENTS.md, fastboot/docs/recovery.vi.md và fastboot/docs/long-session.vi.md trước.
Bước chuẩn bị ngoại tuyến (--prepare-only) đã đạt cho bản sao lưu của mình tại [đường dẫn backup]. Máy ảnh đã sẵn sàng nạp fastboot qua cổng Pico [COMxx hoặc /dev/cu.usbmodemXXXX].
Mình chỉ ủy quyền rõ ràng việc khôi phục DUY NHẤT các phân vùng người dùng sau: [ví dụ nflasha3 hoặc nflasha10] (không chạm tới bất kỳ phân vùng nào khác).
Tuân thủ nghiêm ngặt các quy tắc an toàn sau:
1. Xác nhận mọi phân vùng đích đều nằm trong 16 phân vùng người dùng được hỗ trợ; tuyệt đối không chạm vào boot0/boot1 hay bảng phân vùng;
2. Hướng dẫn mình nạp stage1 và chuyển cáp USB-C sang máy tính trong cửa sổ 30 giây;
3. Trước khi ghi bất cứ thứ gì, in ra chính xác tên phân vùng đích, kích thước theo byte và mã băm SHA-256 rồi đợi mình xác nhận rõ ràng mới chạy host/restore_rescue.py;
4. Chờ và xác minh bước đọc lại kiểm tra SHA-256 sau khi ghi;
5. Nếu gặp bất kỳ lỗi timeout USB, đọc thiếu byte, sai mã băm hoặc nghi ngờ kết quả ghi, dừng ngay lập tức và giữ toàn bộ log—không tự ý thử lại mù quáng;
6. Không tự động reboot; báo cáo kết quả xác minh đọc lại và chờ mình đồng ý trước khi chạy fastboot reboot.
```

### Tình huống E: Gỡ lỗi đấu dây hoặc mã nháy đèn LED

```text
Hãy đọc fastboot/docs/hardware.vi.md và fastboot/pico/PROTOCOL.md trước.
Có trục trặc xảy ra khi đưa chiếc ZV-E10 của mình vào chế độ fastboot. Hãy giúp mình chẩn đoán ở chế độ chỉ đọc mà không thử ghi bừa:
- Bước mình đã chạy: [ví dụ reset_only.py / inject_payload.py / bootstrap.py]
- Biểu hiện màn hình và đèn LED máy ảnh: [ví dụ "Hiện Mass Storage không tự reboot" / "1 nháy dài 4 nháy ngắn" / "không phản hồi"]
- Kết quả trên cửa sổ lệnh hoặc đường dẫn log: [dán output hoặc đường dẫn]
Hãy đối chiếu bảng mã lỗi nháy đèn trong PROTOCOL.md và các điểm đấu dây trong hardware.vi.md, rồi chỉ cho mình bước kiểm tra nhỏ nhất tiếp theo để khoanh vùng lỗi.
Trước khi đổi chân, hãy hướng dẫn mình ngắt nguồn, rút bo chuyển khỏi máy ảnh và kiểm tra độ chắc của hàng chân Pico, điện trở và hai đầu từng dây Dupont. Nếu có đồng hồ vạn năng, hãy hướng dẫn mình đo thông mạch các đoạn nối trực tiếp và đo trị số điện trở bằng thang đo điện trở.
Nếu nghi ngờ tiếp xúc kém, hãy hướng dẫn mình thử các tổ hợp chân cùng chức năng trên bo chuyển USB-C. Ngắt nguồn trước mỗi lần đổi, mỗi lần chỉ đổi một mục rồi kiểm tra bằng reset_only.py. Không lặp lại bước inject một cách mù quáng.
```

### Tình huống F: Máy ảnh vẫn khởi động vào được chế độ dịch vụ Linux (không cần phần cứng Fastboot)

```text
Hãy đọc AGENTS.md, linux/README.vi.md và linux/docs/agent-workflow.md (kèm linux/docs/jiritsu.md nếu máy ảnh đang ở firmware 2.03).
Mình lỡ chỉnh sửa sai trên chiếc ZV-E10, nhưng máy vẫn khởi động lên được và kết nối qua giao diện dịch vụ USB. Hãy mở một phiên làm việc bền vững và kiểm tra chỉ đọc trước, không tự ý thử sửa mù quáng:
1. Kiểm tra cài đặt trên máy tính, phiên bản firmware chính xác của máy ảnh và các lệnh kiểm tra chỉ đọc ban đầu (busybox --list, /proc/mounts, /proc/meminfo, /proc/self/status);
2. Kiểm tra các tệp hoặc thiết lập mình vừa sửa ([mô tả bạn đã sửa gì hoặc đường dẫn tệp]);
3. Đề xuất phương án sửa và đợi mình xác nhận trước khi ghi, sau đó kiểm tra lại và kết thúc theo đúng trình tự dọn dẹp đã ghi trong tài liệu (xác minh -> xóa tệp tạm/trợ giúp -> gỡ mount tmpfs riêng nếu có -> kiểm tra /usr ở trạng thái chỉ đọc -> đóng phiên bình thường -> hướng dẫn mình tắt máy, rút cáp USB và tháo pin khoảng 5 giây).
```
