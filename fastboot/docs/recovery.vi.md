# Khôi phục phân vùng người dùng

**Tiếng Việt** | [English](recovery.md) | [简体中文](recovery.zh-CN.md) · [Hướng dẫn fastboot](../README.vi.md) · [Đấu dây](hardware.vi.md)

Khôi phục các phân vùng người dùng từ bản sao lưu đáng tin cậy khi Linux không thể khởi động. Quá trình nạp BootROM, giao tiếp USB của stage1 và quyền truy cập eMMC vẫn phải hoạt động bình thường. Quy trình khôi phục phân vùng đã có bản ghi kiểm chứng phần cứng; script hiện tại không xử lý boot0/boot1, bảng phân vùng hay lỗi phần cứng vật lý.

## Chuẩn bị

1. Khi máy ảnh còn khởi động được, hãy tạo và xác minh bản sao lưu thô bằng [lộ trình Linux](../../linux/README.vi.md). Giữ lại cả hai lượt đọc và các tệp mã băm.
2. Tạo tệp `offline-verification.json` từ cả hai bản đọc vùng người dùng và bố cục phân vùng đã kiểm tra bằng các lệnh bên dưới. Tệp này chứa tên phân vùng, offset, kích thước và `read1_sha256`.
3. Cài đặt các gói Python phụ thuộc của lộ trình này và Android platform-tools. Đưa `fastboot` vào PATH hoặc truyền `--fastboot /path/to/fastboot`.
4. Dùng cặp tệp đã phát hành trong `prebuilt/`. Công cụ phía máy tính sẽ kiểm tra đầy đủ mã băm payload và đối chiếu dấu vết của stage1 đang chạy trước khi bàn giao.

## Tạo báo cáo khôi phục từ bản sao lưu Linux

Chạy từ thư mục `linux/`. Kiểm tra bố cục mẫu đối chiếu với `/proc/partitions` và `/sys/class/block` trên máy ảnh của bạn trước khi sử dụng; không áp dụng cho dòng máy hay phiên bản firmware khác nếu chưa xác minh offset và dung lượng.

```sh
BACKUP=/path/to/backup
.venv/bin/python tools/zve10_verify.py manifest --manifest "$BACKUP/manifest.json"
.venv/bin/python tools/zve10_verify.py sums --sums "$BACKUP/SHA256SUMS"
.venv/bin/python tools/zve10_verify.py slices \
  --read1 "$BACKUP/nflasha.read1.bin" --read2 "$BACKUP/nflasha.read2.bin" \
  --layout examples/partitions.sample.tsv --json "$BACKUP/offline-verification.json"
```

Hai bước kiểm tra đầu tiên phải đạt. Báo cáo lát cắt ghi nhận các sai khác giữa hai lượt đọc; hãy quyết định nội dung nào phù hợp trước khi khôi phục một phân vùng có thay đổi dữ liệu trong lúc máy chạy. Quy trình khôi phục mặc định dùng `read1` và kiểm tra mã băm lát cắt của nó. Manifest và báo cáo phân vùng phục vụ các mục đích khác nhau và không thể dùng thay thế cho nhau.

## Chuẩn bị ngoại tuyến trước

Chạy từ thư mục `fastboot/`, dùng trình thông dịch `.venv/` của lộ trình này.
Thay đổi đường dẫn sao lưu và chọn các phân vùng phù hợp với lỗi gặp phải và bản sao lưu của bạn.

```sh
.venv/bin/python host/restore_rescue.py \
  --backup-dir /path/to/backup --partitions nflasha3,nflasha7 \
  --prepare-only --out-dir /tmp/zve10-recovery-prep
```

Lệnh này cắt bản sao lưu, tạo các ảnh sparse và kiểm tra mã băm mà không cần kết nối máy ảnh. Script sử dụng `tools/make_sparse.py` đi kèm. Dải offset, độ dài hoặc mã băm không hợp lệ sẽ dừng chương trình trước khi chạm tới thiết bị.

## Nạp (flash) và đọc lại đối chiếu

Đấu dây phần cứng và nạp stage1, sau đó chạy:

```sh
.venv/bin/python host/restore_rescue.py \
  --backup-dir /path/to/backup --partitions nflasha3,nflasha7
```

Script sẽ nạp stage2 có quyền ghi, flash các phân vùng đã chỉ định dưới dạng ảnh sparse, và xác minh bằng cách đọc lại đối chiếu. Hãy kiểm tra kết quả trước khi khởi động lại. Các phiên làm việc dài đã được xác thực vượt qua mốc reset 4 phút; những lần khôi phục dung lượng lớn có thể chạy trọn vẹn trong một phiên. Xem [quy trình phiên làm việc dài](long-session.vi.md). Công cụ chỉ ghi duy nhất các phân vùng người dùng được đặt tên tường minh và không tự động khởi động lại máy ảnh.
