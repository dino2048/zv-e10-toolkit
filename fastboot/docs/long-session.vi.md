# Quy trình fastboot phiên làm việc dài

**Tiếng Việt** | [English](long-session.md) | [简体中文](long-session.zh-CN.md)

Tài liệu này hướng dẫn cách sử dụng fastboot phiên làm việc dài trên ZV-E10. Ngay khi vào stage2, bộ công cụ sẽ thực hiện một lượt đọc duy trì kết nối (keepalive) `0x16` tới Darwin (vi điều khiển nguồn). Máy ảnh sẽ không còn tự động reset sau khoảng bốn phút nữa, và chế độ fastboot được duy trì cho đến khi bạn khởi động lại hoặc tắt nguồn.

Cặp tệp phát hành sẵn:

| Tệp | Kích thước | SHA-256 |
|---|---:|---|
| `prebuilt/stage1.bin` | 7636 B | `8573b5d1…` |
| `prebuilt/stage2-flash.bin` | 10228 B | `902ed105…` |

## Khi trợ lý AI thực hiện các bước

Hãy thông báo rõ ràng những điểm sau; đừng mặc định người dùng đã biết.

1. **Khi quá trình nạp stage1 bắt đầu**:
   > "Đã bắt đầu nạp stage1. Hãy rút chuyển cáp USB-C của máy ảnh từ Pico sang máy tính trong vòng 30 giây."
2. **Sau khi `fastboot devices` hiện `ZVE10-fastboot`**:
   > "Bước tiếp theo: đang nạp stage2."
3. **Nếu `bootstrap.py` báo `oem peek ... unknown cmd`**:
   - thiết bị đã chạy stage2 rồi; **tuyệt đối không nạp lại lần nữa**;
   - reset máy ảnh → nạp lại stage1 → nạp ngay stage2 khi mới chỉ có stage1 đang chạy.

## 0. Điều kiện tiên quyết

- Firmware ZV-E10 `30110_05.2025031501`;
- Pico đã được nạp firmware gửi `zve10_uart_od 15` (xem [cài đặt Pico](../pico/README.vi.md));
- Đấu dây đúng [hướng dẫn phần cứng](hardware.vi.md): GP28→D−, GP27→470Ω→D+, 5V→VBUS, chung GND, CC1/CC2 chụm chung qua trở kéo xuống 5.1 kΩ;
- đã lắp pin, máy ảnh BẬT (ON); cổng USB-C máy ảnh nối vào Pico, cổng USB của Pico nối vào máy tính;
- máy tính đã có `fastboot`, `libusb`, và môi trường `.venv` tạo từ `requirements.txt`.

Chạy các lệnh bên dưới từ thư mục `fastboot/`.

## 1. Nạp stage1

```sh
.venv/bin/python pico/inject_payload.py \
  --port /dev/cu.usbmodemXXXX \
  --file prebuilt/stage1.bin \
  --duration 15 --record-gap 0.002
```

- Trong vòng 30 giây kể từ khi nạp payload, hãy chuyển cổng USB-C của máy ảnh từ Pico sang máy tính.
- Xác nhận thiết bị đã xuất hiện:

```sh
fastboot devices
# ZVE10-fastboot  fastboot
```

## 2. Nạp stage2

```sh
.venv/bin/python host/bootstrap.py \
  --file prebuilt/stage2-flash.bin \
  --usb-only
```

- Chỉ chạy lệnh này khi stage1 đang hoạt động.
- Stage2 tự động thực hiện một lượt đọc keepalive `0x16` qua Darwin; không cần gõ lệnh thủ công.
- Nếu lệnh báo `oem peek ... unknown cmd`, hãy làm theo mục 3 ở trên; không nạp lại.

Sau khi tiếp quản xong, dùng các lệnh fastboot chuẩn:

```sh
fastboot getvar version-bootloader
fastboot getvar all
fastboot oem partition
```

## 3. Sao lưu

Lưu các phân vùng bằng lệnh fastboot chuẩn:

```sh
fastboot fetch nflasha1  nflasha1.bin
fastboot fetch nflasha2  nflasha2.bin
# ... toàn bộ 16 phân vùng người dùng
fastboot fetch nflashaB0 nflashaB0.bin
fastboot fetch nflashaB1 nflashaB1.bin
```

Hoặc dùng `fetch nflasha` để đọc vùng đã phân vùng cùng bảng phân vùng; sau đó tách ra theo các offset đã biết. Hãy giữ lại danh sách phân vùng và mã SHA-256 kèm với bản sao lưu.

> Phạm vi sao lưu: `fetch nflasha` bao phủ phạm vi phân vùng SDM2 `0x54800000`; phần đuôi 512 MiB chưa phân vùng phía sau toàn là giá trị 0.
> Để lấy ảnh toàn bộ thiết bị khối chính xác tuyệt đối, hãy dùng `/dev/nflasha` (1.8 GB) trong phiên bền vững trên Linux.

## 4. Khôi phục

Khôi phục các phân vùng được chọn từ bản sao lưu thô:

```sh
.venv/bin/python host/restore_rescue.py \
  --backup-dir /path/to/backup \
  --partitions nflasha3,nflasha7
```

- Chỉ các phân vùng người dùng được chỉ định rõ ràng mới bị ghi.
- Nên diễn tập thử với `nflasha10` trước.
- Thao tác ghi `nflashaB0/B1` chưa được xác thực; hãy kiểm tra kỹ cách xử lý vùng boot trước khi dùng để cứu brick.
- Luôn đọc lại đối chiếu và xác minh trước khi khởi động lại.

## 5. Hoàn tất

```sh
fastboot reboot
```

Hoặc dùng `pico/reset_only.py` / tắt bật nguồn để thoát fastboot.

## Kiểm chứng trên phần cứng

Các ảnh phát hành sẵn đã được xác thực trên ZV-E10 cho phiên làm việc dài, khởi tạo eMMC và đọc phân vùng dung lượng 12 MB bằng `fetch`.

## Lưu ý

- **Không nạp lại stage2 khi nó đang chạy sẵn**: `oem peek` sẽ báo `unknown cmd`; cần reset → nạp lại stage1 → nạp ngay stage2.
- **Đừng lỡ cửa sổ chuyển cáp 30 giây**: nếu bị lỡ, hãy nạp lại stage1.

## Giới hạn

- vùng đệm nạp tải xuống là 1 MiB; các ảnh thô lớn hơn 1 MiB bắt buộc phải chia thành chunk sparse;
- không có lệnh `erase`, không có khóa chống ghi phân vùng;
- ghi B0/B1 chưa được xác thực;
- RPMB, OTP/eFuse và lỗi phần cứng nằm ngoài phạm vi hỗ trợ.
