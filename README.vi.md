# Công cụ giao diện dịch vụ và BootROM cho Sony ZV-E10

**Tiếng Việt** | [English](README.md) | [简体中文](README.zh-CN.md)

Kho lưu trữ này cung cấp hai bộ công cụ cho Sony ZV-E10.

## Hai công dụng chính

1. **Sử dụng bình thường / sao lưu toàn bộ**  
   Khi máy ảnh vẫn khởi động được Linux, hãy dùng `linux/` qua giao diện dịch vụ USB để đọc tệp, sao lưu toàn bộ eMMC và BootROM, cũng như chạy xác minh ngoại tuyến.

2. **Cứu brick / khôi phục phân vùng**  
   Khi Linux không thể khởi động, hãy dùng bộ công cụ `fastboot/` để đọc hoặc ghi các phân vùng người dùng và khôi phục từ bản sao lưu đã có. Việc nạp qua cổng nối tiếp BootROM bằng Pico chỉ là cách để đưa máy vào chế độ fastboot.

Một số dữ liệu có thể được đọc qua cả hai lộ trình.

## Các lộ trình

| Lộ trình | Điểm vào | Khả năng | Bắt đầu tại đây |
|---|---|---|---|
| `linux/` | Kết nối dịch vụ USB sau khi máy ảnh khởi động Linux | Terminal quyền root, trích xuất tệp, sao lưu eMMC thô, trích xuất BootROM, xác minh ngoại tuyến | [Hướng dẫn Linux](linux/README.vi.md) |
| `fastboot/`: Bộ công cụ Fastboot | Nạp nối tiếp stage1 qua BootROM, sau đó nạp stage2 qua USB | Đọc phân vùng fastboot, ghi thô/sparse, khôi phục sao lưu/phân vùng, phiên làm việc dài | [Hướng dẫn Fastboot](fastboot/README.vi.md) |

## Điều kiện hoạt động và tác vụ

- Khi máy ảnh khởi động được và chấp nhận kết nối dịch vụ USB, hãy dùng [công cụ Linux](linux/README.vi.md) để truy cập terminal, đọc tệp hoặc sao lưu.
- Để chuẩn bị bản sao lưu phục vụ khôi phục phân vùng về sau, hãy hoàn tất một lần sao lưu eMMC đầy đủ và chạy [xác minh ngoại tuyến](linux/docs/verification.md) (chỉ cần thực hiện một lần cho mỗi máy ảnh; các lần nâng cấp plugin sau này không cần sao lưu lại).
- Nếu Linux không thể khởi động nhưng việc nạp BootROM và giao tiếp fastboot vẫn hoạt động, hãy làm theo [hướng dẫn khôi phục phân vùng](fastboot/docs/recovery.vi.md) để khôi phục các phân vùng người dùng được hỗ trợ từ bản sao lưu đã có.

## Cấu trúc thư mục

```text
linux/
  host/                     Công cụ phía máy tính: terminal, trích xuất, sao lưu và kiểm tra
  scripts/                  Cài đặt và các script khởi chạy
  helpers/bootrom-reader/   Trình đọc BootROM chạy trong Linux của máy ảnh
  docs/                     Hướng dẫn chế độ dịch vụ và vận hành
  examples/                 Ví dụ manifest và bố cục phân vùng
  requirements.txt          Các gói Python phụ thuộc cho lộ trình này
fastboot/                  Bộ công cụ Fastboot (khởi mồi BootROM)
  stage1/                   Giai đoạn 1: truyền tải USB và truy cập bộ nhớ
  stage2/                   Giai đoạn 2: eMMC / fastboot và kiểm thử ngoại tuyến
  host/                     Công cụ phía máy tính: nạp chương trình, đối chiếu sao lưu và khôi phục
  pico/                     Firmware Pico, giao thức và công cụ nạp nối tiếp
  tools/                    Kiểm tra ABI và tạo ảnh sparse
  prebuilt/                 Cặp payload đã duyệt và đầy đủ mã băm SHA-256
  docs/                     Đấu dây, đọc bộ nhớ và khôi phục phân vùng
  Makefile                  Điểm vào để build, kiểm tra và chạy test
  requirements.txt          Các gói Python phụ thuộc cho lộ trình này
```

Chạy lệnh từ thư mục lộ trình tương ứng. Môi trường Linux, bản checkout vendor, thư mục sao lưu và phiên làm việc đều đặt gốc tại `linux/`. Các payload phát hành sẵn nằm trong `fastboot/prebuilt/`; các tệp build trung gian không nằm trong kho này.
Xem [phát triển và xác thực](CONTRIBUTING.md) để biết cách build và kiểm thử.

## Phạm vi hiện tại

- Lộ trình dịch vụ USB hỗ trợ macOS và ZV-E10 firmware 2.03 trên Windows. Xem [hướng dẫn dịch vụ](linux/README.vi.md) để cài đặt và sao lưu, và [tương thích và xác thực](linux/docs/validation.md) để biết phạm vi nền tảng và firmware.
- Fastboot cung cấp đọc phân vùng, ghi thô/sparse, đọc lại đối chiếu (readback) và khôi phục, đồng thời giữ kết nối hoạt động cho đến khi bạn khởi động lại hoặc tắt nguồn.
- **Các máy CXD90045 khác (báo cáo từ cộng đồng)**: Bảo trì chính thức chỉ bao gồm Sony ZV-E10, nhưng một báo cáo từ cộng đồng ([#6](https://github.com/dino2048/zv-e10-toolkit/issues/6)) đã xác nhận khôi phục hoàn chỉnh một chiếc **ILCE-6100** (cùng SoC CXD90045, đấu dây cổng Multi) bằng các tệp `stage1.bin` và `stage2-flash.bin` dựng sẵn mà không cần chỉnh sửa. Việc sử dụng trên dòng máy khác mang tính thử nghiệm và yêu cầu điều chỉnh đấu dây vật lý cũng như xác minh bảng phân vùng và bản sao lưu riêng của thân máy đó.
- Script khôi phục hỗ trợ 16 phân vùng người dùng; không xử lý boot0/boot1, bảng phân vùng hoặc lỗi phần cứng.
- Lộ trình Linux đọc vùng BootROM 24 KiB. Xem [tài liệu đọc bộ nhớ](fastboot/docs/exploration.md) để biết các vùng `peek` được phép ở mức bare-metal.
- Không kèm theo firmware Sony, bản dump BootROM, bảng khóa dịch vụ hoặc bản sao lưu thiết bị nào. Lịch sử nghiên cứu và bằng chứng thô nằm ngoài kho phát hành này.

## Phát triển và tự động hóa

Xem [CONTRIBUTING.md](CONTRIBUTING.md) để biết cách build và chạy test. Đối với thao tác máy ảnh có AI hỗ trợ, hãy yêu cầu Agent đọc [AGENTS.md](AGENTS.md) và [quy trình phiên làm việc](linux/docs/agent-workflow.md). Trình tự khuyến nghị:

1. **Kiểm tra điều kiện trên máy tính**: trên macOS, đảm bảo đã cài Xcode Command Line Tools (`xcode-select --install`, cung cấp `git`) và `libusb`; trên Windows, kiểm tra driver `libusb-win32` và `.venv`.
2. **Kiểm tra trước ở chế độ chỉ đọc**: mở một phiên làm việc bền vững chỉ đọc, đợi `state=ready`, và xác nhận model máy ảnh cùng phiên bản firmware (2.02 / 2.03).
3. **Giữ một bản sao lưu gốc**: hoàn tất một lần sao lưu eMMC thô đầy đủ và xác minh mã băm ngoại tuyến trước bất kỳ chỉnh sửa lần đầu nào (chỉ cần một lần cho mỗi máy ảnh; các lần nâng cấp sau này không cần sao lưu lại).
4. **Ghi được ủy quyền và đọc lại đối chiếu**: chỉ mở phiên cho phép ghi khi có sự chấp thuận rõ ràng của chủ thiết bị, xác minh mọi lần ghi bằng cách đọc lại và dừng ngay nếu có sai lệch.
5. **Tắt phiên sạch sẽ**: gửi lệnh `close` và đợi máy chủ thoát trước khi rút cáp USB và khởi động nguội. Với các lần nâng cấp plugin đi kèm về sau, việc quay lại đúng cửa sổ hội thoại AI ban đầu sẽ giúp giữ nguyên đường dẫn cục bộ và ngữ cảnh sao lưu của bạn.

## Nguồn và ghi nhận

- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) (MIT): lớp truyền tải dịch vụ USB; script cài đặt Linux tải về riêng.
- [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE): một phần mã DWC3, USB, SDHCI, thanh ghi và I/O của stage1/stage2 BootROM được chuyển thể hoặc điều chỉnh từ phần triển khai `payloads/fastboot` của dự án này. Kho gốc hiện chưa nêu giấy phép phân phối lại.
- [cokeenet/zve10-qemu](https://github.com/cokeenet/zve10-qemu) (MIT): giao thức khởi động UART, bản đồ phân vùng và tham chiếu phần cứng.
- [YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload) và [leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research) (MIT): nghiên cứu Jiritsu và chế độ dịch vụ.
- [xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful) (GPL-3.0): tham chiếu phương pháp Pico/CC.
- [QAQLeonard/a7c2-tools](https://github.com/QAQLeonard/a7c2-tools) (PolyForm Noncommercial 1.0.0, không đóng gói kèm): hành vi đóng khung của trình đọc dịch vụ Windows trong `linux/host/zve10_senser.py` được đối chiếu chéo với ghi chú truyền tải A7C2 đã công bố của dự án này; không có mã nguồn nào từ đó được đưa vào đây.
- [ma1co/OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform) (MIT): tham chiếu địa chỉ gốc của BootROM.
- [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py) (MIT) và [DavidBuchanan314/fwtool.py](https://github.com/DavidBuchanan314/fwtool.py): nghiên cứu giải nén firmware; không đóng gói kèm.

Chỉ sử dụng trên thiết bị bạn sở hữu hoặc được ủy quyền bảo trì. Không liên kết với hay được chứng thực bởi Sony. Xem [LICENSE](LICENSE) để biết giấy phép MIT của kho lưu trữ này; mã nguồn thượng nguồn giữ nguyên quyền của tác giả gốc.
