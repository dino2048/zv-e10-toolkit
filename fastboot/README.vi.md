# Bộ công cụ Fastboot cho ZV-E10 (khởi mồi BootROM)

**Tiếng Việt** | [English](README.md) | [简体中文](README.zh-CN.md) · [Trang chủ dự án](../README.vi.md)

Thư mục này cung cấp **bộ công cụ fastboot** cho ZV-E10: đọc phân vùng, ghi thô/sparse, sao lưu và khôi phục, cùng chế độ phiên làm việc dài. Việc nạp qua cổng nối tiếp BootROM bằng Pico chỉ đưa stage1 vào máy; stage1 thiết lập kết nối USB, máy tính nạp stage2, và sau đó chế độ fastboot chuẩn sẽ sẵn sàng hoạt động.
Các bản ghi phần cứng hiện có bao phủ firmware ZV-E10 `30110_05.2025031501` trên máy chủ macOS.

## Công dụng chính

- **Cứu brick / khôi phục phân vùng**: ghi lại các phân vùng người dùng được hỗ trợ từ bản sao lưu đã có;
- **Truy cập phân vùng**: `fetch`, ghi thô/sparse với `flash`;
- **Phiên làm việc dài**: một lượt đọc duy trì kết nối (keepalive) ngay khi vào stage2 sẽ ngăn máy tự reset sau khoảng 4 phút; fastboot duy trì hoạt động cho đến khi bạn khởi động lại hoặc tắt nguồn, nhờ đó các phân vùng lớn có thể hoàn tất trong một phiên duy nhất.

## Thực thi hai giai đoạn

Nạp nối tiếp qua Pico → stage1 thiết lập USB → `host/` phía máy tính nạp stage2 → fastboot đọc hoặc ghi phân vùng eMMC.

- `stage1/`: [mã nguồn giai đoạn 1](stage1/README.md), cung cấp truyền tải USB, truy cập bộ nhớ và nạp chương trình.
- `stage2/`: [mã nguồn giai đoạn 2](stage2/README.md), tái sử dụng callback USB của stage1 cho eMMC và các lệnh fastboot.
- `host/` chạy trên máy tính; `pico/` chứa firmware cho Pico và công cụ nạp nối tiếp phía máy tính.
- `Makefile` cung cấp `make build`, `make check`, `make test` và `make clean`.

## Điều kiện tiên quyết

- RP2040 Pico, mạch chia chân USB-C đực 24 pin, điện trở chân reset và điện trở kéo xuống CC: làm theo hướng dẫn [đấu dây](docs/hardware.vi.md) (xem [hướng dẫn lắp ráp cho người mới & prompt cứu máy](docs/beginner-assembly.vi.md) để có chỉ dẫn minh họa từng bước), kèm pin đã lắp trong máy ảnh.
- Build và nạp firmware gửi bằng [hướng dẫn cài đặt Pico](pico/README.vi.md).
- Python 3.10+, `libusb` và `fastboot` từ Android platform-tools. Không cần Sony-PMCA-RE.

Từ thư mục gốc của kho lưu trữ, đi vào lộ trình này và cài đặt các gói Python phụ thuộc:

```sh
cd fastboot
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Trên macOS, Homebrew cung cấp `libusb` và `android-platform-tools`. Khi dùng các ảnh đã phát hành sẵn, bạn không cần trình biên dịch chéo C, ARM binutils hay tệp ELF.

## Cặp tệp phát hành sẵn

| Tệp | Kích thước | Mục đích |
|---|---:|---|
| `prebuilt/stage1.bin` | 7636 B | Nạp nối tiếp, truyền tải USB và truy cập bộ nhớ |
| `prebuilt/stage2-flash.bin` | 10228 B | Fastboot hỗ trợ ghi thô/sparse |

Mã băm đầy đủ: [SHA256SUMS](prebuilt/SHA256SUMS). Phiên bản và tính năng:
[manifest](prebuilt/manifest.json). Hai ảnh này được biên dịch từ mã nguồn của chính kho lưu trữ này và có ABI địa chỉ cố định khớp cặp với nhau. Xem [quy trình phiên làm việc dài](docs/long-session.vi.md) để biết luồng đọc keepalive Darwin đã được kiểm chứng.
Stage2 hỗ trợ cả đọc lẫn ghi phân vùng; eMMC chỉ thay đổi khi có lệnh ghi chẳng hạn như `fastboot flash`. Công cụ trên máy tính sẽ kiểm tra các ảnh cục bộ và xác minh dấu vết (fingerprint) của stage1 đang chạy trước khi bàn giao sang stage2.

## Bắt đầu fastboot

```sh
# 1. Máy ảnh nối với mạch breakout Pico, đã lắp pin, công tắc nguồn BẬT (ON)
.venv/bin/python pico/inject_payload.py \
  --port /dev/cu.usbmodemXXXX --file prebuilt/stage1.bin \
  --duration 15 --record-gap 0.002

# 2. Trong vòng 30 giây kể từ khi payload khởi chạy, chuyển cáp USB của máy ảnh sang máy tính

# 3. Nạp stage2 và kiểm tra trạng thái
.venv/bin/python host/bootstrap.py

# 4. Các lệnh CLI fastboot chuẩn
fastboot devices
fastboot getvar all
fastboot oem partition
fastboot fetch nflasha10 backup.bin
```

Xem [tài liệu thăm dò](docs/exploration.md) để biết cách truy cập bộ nhớ.
`host/backup_compare.py` đối chiếu dữ liệu đọc được với báo cáo xác minh phân vùng trong bản sao lưu của bạn.

## Ghi và khôi phục

Làm theo [hướng dẫn khôi phục](docs/recovery.vi.md) để tạo báo cáo, cắt ảnh ngoại tuyến, flash và kiểm tra đọc lại (readback). Cùng một stage2 đảm nhiệm cả đọc và ghi. Hãy kiểm tra kỹ phân vùng đích và bản sao lưu theo hướng dẫn khôi phục trước khi phát lệnh ghi.

Lệnh `fastboot flash <partition> <image>` sẽ chỉnh sửa phân vùng đó. Sau khi kiểm tra kết quả, dùng `fastboot reboot`. Quy trình khôi phục không tự động chẩn đoán phân vùng hỏng hay cung cấp bài kiểm tra mẫu thử.

## Phạm vi và giới hạn

- Phiên làm việc dài không còn gặp tình trạng tự reset sau khoảng 4 phút; fastboot giữ hoạt động đến khi bạn khởi động lại hoặc tắt nguồn, vì vậy các thao tác đọc/khôi phục lớn có thể chạy trọn vẹn trong một phiên.
- **Các thân máy CXD90045 khác (báo cáo cộng đồng)**: Hỗ trợ bảo trì chính thức chỉ dành cho Sony ZV-E10. Một báo cáo cộng đồng ([#6](https://github.com/dino2048/zv-e10-toolkit/issues/6)) đã xác nhận rằng `stage1.bin` và `stage2-flash.bin` dựng sẵn chạy nguyên bản không cần sửa trên **ILCE-6100** (cùng SoC CXD90045, đấu dây cổng Sony Multi) với khởi tạo eMMC 8-bit/HS và khôi phục phân vùng `fastboot` đầy đủ. Việc dùng trên máy khác ngoài ZV-E10 mang tính thử nghiệm: hãy điều chỉnh đấu dây phần cứng cho đúng cổng kết nối của máy ảnh (ví dụ cổng Multi thay vì USB-C) và luôn xác minh bảng phân vùng cùng bản sao lưu của chính thân máy đó trước khi flash.
- Giới hạn nạp nối tiếp stage1: 8168 B. Giới hạn bộ đệm nạp stage2: 1 MiB bao gồm cả header sparse.
- Hỗ trợ `fetch`, `flash` thô/sparse và `reboot`; không hỗ trợ `erase` hoặc khóa chống ghi phân vùng.
- Khôi phục bao phủ 16 phân vùng người dùng, không bao gồm boot0/boot1 và bảng phân vùng. Công cụ không thể giải quyết mọi nguyên nhân gây brick máy ảnh.
- Việc nạp stage1 chỉ ghi vào SRAM; eMMC chỉ thay đổi khi chạy `fastboot flash`.
- Không phân phối ảnh thiết bị, bản dump BootROM hay firmware Sony dùng để flash chéo.

## Phát triển

Xem [phát triển và xác thực](../CONTRIBUTING.md). Stage1 nằm ở `stage1/`; stage2 nằm ở `stage2/`. Công cụ phía máy tính nằm ở `host/`. Kết quả build cục bộ trong `stage1/build/` và `stage2/build-flash/` không được đưa vào bản phát hành. Mọi thay đổi ở stage1 đều yêu cầu kiểm tra lại ABI địa chỉ cố định và biên dịch lại stage2 đi kèm.
