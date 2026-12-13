# Thao tác bên trong Linux

**Tiếng Việt** | [English](README.md) | [简体中文](README.zh-CN.md)

Thư mục này chứa các công cụ chạy trên máy tính cho giao diện dịch vụ USB của ZV-E10: truy cập terminal, đọc tệp, sao lưu eMMC, đọc BootROM và xác minh ngoại tuyến. Máy ảnh phải khởi động được Linux và chấp nhận kết nối dịch vụ USB.

Chạy các lệnh bên dưới từ thư mục `linux/` (`cd linux` từ thư mục gốc kho lưu trữ).
Xem [lộ trình fastboot](../fastboot/README.vi.md) để đọc, ghi phân vùng và khôi phục máy; lộ trình đó được vào thông qua nạp BootROM bằng Pico.
Các thao tác dịch vụ USB hỗ trợ macOS và ZV-E10 firmware 2.03 trên Windows; xem [tương thích và xác thực](docs/validation.md) để biết phạm vi hỗ trợ của từng tính năng theo nền tảng.

## Cấu trúc thư mục

```text
host/                     Công cụ Python phía máy tính
scripts/                  Cài đặt, trình khởi chạy và xử lý quyền hạn
helpers/bootrom-reader/   Trình đọc chạy bên trong Linux của máy ảnh
helpers/jiritsu-shell/    Trình nạp tạm dùng cho backend 2.03
examples/                 Ví dụ manifest và bố cục phân vùng
docs/                     Hướng dẫn vận hành
```

## Công cụ

| Công cụ | Mục đích | Ảnh hưởng phía máy ảnh |
|---|---|---|
| `host/zve10_backup_raw.py` | Firmware 2.02: đọc vùng người dùng và B0/B1 hai lần; lưu ảnh và mã băm | Không |
| `host/zve10_backup_files.py` | Sao chép các tệp thông thường đã chọn qua terminal dịch vụ | Không |
| `host/zve10_get_file.py` | Đọc một tệp chỉ định thông qua FileControl READ | Không |
| `host/zve10_verify.py` | Xác minh ngoại tuyến manifest, `SHA256SUMS` và các lát cắt phân vùng | Không |
| `host/zve10_terminal_server.py` + client | Shell bền vững và các tác vụ sao lưu có cấu trúc; dùng lối vào này cho 2.03 | Jiritsu tải lên trình nạp tạm; thao tác ghi cần ủy quyền |
| `host/zve10_read_file_jiritsu.py` | Trình đọc `GET_FILE` tùy chọn qua Jiritsu | Không |
| `host/zve10_bootrom_dump.py` | Đọc BootROM hai lượt qua `/dev/mem` | Trình trợ giúp tạm trong tmpfs `/tmp_bt` |

## Cài đặt

### macOS

Nhiều máy Mac không cài sẵn công cụ lập trình (chưa có `git` hoặc công cụ build), điều này có thể khiến script cài đặt hoặc trợ lý AI bị khựng ở hộp thoại hệ thống. Hãy cài đặt Command Line Tools và `libusb` trước:

```sh
xcode-select --install
brew install libusb
```

Sau đó chạy từ thư mục `linux/`:

```sh
./scripts/setup.sh
```

Script tạo `.venv/`, cài đặt các gói Python phụ thuộc và clone [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) vào `vendor/`.
Yêu cầu Python 3.10+, `libusb`, máy ảnh ở chế độ bộ nhớ lưu trữ USB (Mass Storage), và khoảng 5 GiB dung lượng trống cho một bản sao lưu thô hai lượt.

### Windows

Chạy từ thư mục `linux/`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1
```

Script sẽ tạo môi trường Python của dự án và cài đặt các gói phụ thuộc đi kèm. Thêm `-Proxy <url>` nếu cần. Trên Windows, chạy trực tiếp máy chủ Python như hướng dẫn bên dưới.

**Cài đặt và khôi phục driver USB (Zadig)**: dùng [Zadig](https://zadig.akeo.ie/) (bật `Options → List All Devices`) để cài đặt driver **`libusb-win32`** cho cả hai định danh USB của máy ảnh:

1. **Định danh lưu trữ `054C:0D95`**: xuất hiện khi kết nối máy ảnh ở chế độ bộ nhớ USB (Mass Storage); chọn mục này và bấm `Replace Driver` để cài `libusb-win32`.
2. **Định danh dịch vụ `054C:0336`**: xuất hiện sau khi bộ công cụ chuyển máy ảnh sang chế độ dịch vụ lần đầu; chọn `054C:0336` trong Zadig và cài đặt `libusb-win32` luôn cho thiết bị này (nếu lần chuyển đầu bị hết giờ trong lúc đang cài driver, hãy rút cắm lại máy ảnh rồi chạy lại).

Trong thời gian đang cài `libusb-win32`, máy ảnh sẽ không gắn như một ổ đĩa thông thường. Để khôi phục lại driver mặc định về sau: khi máy ảnh đang kết nối, mở **Device Manager** của Windows → `libusb-win32 devices` → nhấp chuột phải vào máy ảnh → **Uninstall device** (tích chọn **Attempt to remove the driver for this device**), sau đó rút ra cắm lại máy ảnh để Windows khôi phục driver Mass Storage mặc định.

Nếu PyUSB không tìm thấy `libusb0.dll`, hãy đặt biến môi trường `LIBUSB0_PATH` trong cửa sổ PowerShell của máy chủ thành đường dẫn đầy đủ tới tệp DLL của driver đã cài trên máy. `LIBUSB_PATH` dùng để chọn một tệp DLL libusb 1.0. Các thiết lập này chỉ nạp thư viện trên máy tính; chúng không cài đặt driver cho máy ảnh. Thư viện libusb 1.0 của gói wheel `libusb-package` **không** được nạp mặc định: PyUSB sẽ lấy backend đầu tiên nạp thành công, và máy ảnh đang dùng driver `libusb-win32` khi đó sẽ không còn hiển thị nữa. Chỉ đặt `ZVE10_LIBUSB1=1` sau khi cả hai giao diện USB của máy ảnh đã được chuyển sang WinUSB hoặc libusbK.

## Sao lưu trên Windows với firmware 2.03

Quá trình sao lưu sử dụng dung lượng user/boot đã được xác thực của từng máy ảnh. Xem [các biến thể dung lượng và chẩn đoán eMMC chỉ đọc](docs/emmc-layout.md) để biết cả hai đường dẫn sao lưu và thao tác `emmc-info`.

Dùng `--request-file` cho các thao tác có cấu trúc trên Windows, bao gồm cả lệnh hoặc đường dẫn có dấu cách. Lưu một đối tượng JSON duy nhất bằng `ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8`; tệp UTF-8 có hoặc không có BOM đều được chấp nhận. Không truyền đồng thời cả `--request-file` và `--request-json`. Tệp được phân tích trước khi gửi yêu cầu phiên làm việc; các bước kiểm tra ủy quyền ghi của máy chủ và xác nhận vẫn được áp dụng. Hãy đặt các tệp request bên trong thư mục `session/` đã được git bỏ qua.

Từ thư mục `linux/` trong PowerShell, khởi chạy một phiên chỉ đọc:

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -B .\host\zve10_terminal_server.py --backend jiritsu --firmware 2.03 --owner-authorized-exec --session-dir session\backup-01 --idle-timeout 3600
```

Trình nạp tạm chỉ cung cấp quyền đọc và yêu cầu tháo nguồn/pin sau khi đóng phiên. Ở một cửa sổ PowerShell khác, đợi `session/backup-01/state.json` chuyển sang `ready`, sau đó gửi yêu cầu sao lưu hai lượt:

```powershell
$python = ".\.venv\Scripts\python.exe"
$requestFile = 'session/request.json'
@{ action = 'raw-backup'; passes = 2; chunk_kib = 4096 } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $requestFile -Encoding UTF8
& $python -B .\host\zve10_terminal_client.py --session-dir session\backup-01 --timeout 7200 --request-file $requestFile
```

Chừa tối thiểu 5 GiB dung lượng trống và [xác minh các tệp đã lưu cùng cả hai lượt đọc](docs/verification.md) trong thư mục sao lưu được trả về. Kết thúc bằng `close`, đợi `state=closed`, `service_returned=true` và `loader_files_removed=true`, sau đó tắt máy, rút cáp USB và tháo pin khoảng 30 giây:

```powershell
$requestFile = 'session/request.json'
@{ action = 'close' } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $requestFile -Encoding UTF8
& $python -B .\host\zve10_terminal_client.py --session-dir session\backup-01 --request-file $requestFile
```

## Khởi chạy nhanh trên macOS

```sh
./scripts/run_raw_backup.sh
./scripts/run_file_backup.sh --phase critical

.venv/bin/python host/zve10_verify.py manifest \
  --manifest backups/zve10-raw-emmc-*/manifest.json
.venv/bin/python host/zve10_verify.py sums \
  --sums backups/zve10-raw-emmc-*/SHA256SUMS

./scripts/run_terminal.sh
.venv/bin/python host/zve10_terminal_client.py

./scripts/run_bootrom_dump.sh --owner-authorized-exec
```

Shell đầy đủ:

```sh
./scripts/run_terminal.sh --owner-authorized-write
```

## Thuộc tính backup và phần mở rộng dự án

Máy chủ terminal bền vững hiện có cũng chấp nhận các thao tác có cấu trúc `backup-read` và `backup-write` (khi được chủ thiết bị ủy quyền) qua cùng một client/kết nối. Đây là các thuộc tính cài đặt, không phải ảnh đĩa. Xem [Thao tác thuộc tính backup và API mở rộng](docs/backup-properties.md) để biết cơ chế bảo vệ giá trị gốc, snapshot riêng tư, lưu bền vững/đọc lại đối chiếu, và hook thao tác dự án tùy chọn.

## Đầu ra sao lưu thô

```
backups/zve10-raw-emmc-<timestamp>/
├── nflasha.read1.bin   nflasha.read2.bin
├── nflashaB0.read1.bin nflashaB0.read2.bin
├── nflashaB1.read1.bin nflashaB1.read2.bin
├── manifest.json
└── SHA256SUMS
```

Mỗi tệp ảnh được tính mã băm ngay trong lúc nhận, gọi `fsync`, rồi đọc lại từ đĩa máy tính và tính mã băm lần nữa trước khi đổi tên vào đúng vị trí đích.

## Giới hạn

- Các công cụ Python ở đây không ghi ngược lại ảnh hay khôi phục phân vùng; tính năng khôi phục mức phân vùng đã xác thực nằm trong `../fastboot/` (xem README của thư mục đó).
- Ảnh thô là dữ liệu do trình điều khiển Linux phơi bày, không phải bản dump vật lý trực tiếp từ chip; không bao gồm RPMB, OTP/eFuse hay các vùng ẩn.
- Không phải bản chụp nguyên tử (atomic snapshot): các phân vùng đọc-ghi có thể thay đổi giữa hai lượt đọc. Cả hai ảnh đều được giữ lại và mọi sai khác sẽ được báo cáo.
- Yêu cầu máy ảnh còn khởi động đủ xa để chấp nhận một phiên kết nối dịch vụ.
- Bản dump BootROM bị giới hạn trong vùng đã chứng minh `0xffff0000–0xffff5fff` và thực thi một trình trợ giúp tạm từ tmpfs.
- Chỉ các phiên bản firmware nêu trên được kiểm thử; đường dẫn thiết bị và kích thước là đặc thù của ZV-E10.

## Ghi chú

- Chỉ sử dụng trên phần cứng bạn sở hữu hoặc được ủy quyền bảo trì.
- Không kèm theo firmware Sony, tệp nhị phân, bảng khóa dịch vụ hoặc dữ liệu thiết bị nào.
- Bản dump BootROM là nội dung firmware của Sony. Hãy giữ riêng tư và không commit lên kho lưu trữ.
- Truy cập chế độ dịch vụ là giao diện nhà sản xuất không có tài liệu chính thức; luật pháp địa phương có thể hạn chế việc này. Đây không phải tư vấn pháp lý.

## Tài liệu chi tiết

- [Tương thích và xác thực](docs/validation.md)
- [Chế độ dịch vụ](docs/service-mode.md)
- [Terminal quyền root](docs/root-terminal.md)
- [Luồng đọc FileControl](docs/filecontrol-read.md) (bao gồm luồng Jiritsu tùy chọn)
- [Tải tệp lên `upload-file`](docs/upload-file.md) (2.02 / 2.03, chỉ `/setting/zvc/`)
- [Phương pháp sao lưu](docs/backup-method.md)
- [Xác minh](docs/verification.md)
- [Dump BootROM](docs/bootrom-dump.md)
- [Fastboot / eMMC](../fastboot/README.vi.md)

Không liên kết với hay được chứng thực bởi Sony.

## Giấy phép

Xem [LICENSE](../LICENSE) và phần [nguồn tham khảo và ghi nhận của dự án](../README.vi.md#nguồn-và-ghi-nhận).
