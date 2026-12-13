# Cài đặt Pico gửi tín hiệu

**Tiếng Việt** | [English](README.md) | [简体中文](README.zh-CN.md) · [Hướng dẫn fastboot](../README.vi.md) · [Đấu dây](../docs/hardware.vi.md)

Sử dụng RP2040 Raspberry Pi Pico. Firmware gửi `zve10_uart_od 15` cung cấp khả năng truyền PIO/DMA, ngõ ra open-drain và tín hiệu reset qua chân GP27.

## Biên dịch và cài đặt

Cài đặt `arduino-cli` và gói lõi Arduino-Pico `rp2040:rp2040` (đã kiểm tra build với core 6.3.0). Chạy từ thư mục `fastboot/`:

```sh
arduino-cli compile --fqbn rp2040:rp2040:rpipico \
  --build-property build.extra_flags=-DOPEN_DRAIN \
  --output-dir /tmp/zve10-pico-build pico/firmware/zve10_pico_od_reset
```

Nhấn giữ nút BOOTSEL trong khi cắm Pico vào cổng USB máy tính, sau đó chép tệp UF2 vừa biên dịch vào ổ đĩa `RPI-RP2`. Giữ `serialboot.pio.h` nằm cạnh tệp `.pio`: đây là tệp header nguồn bắt buộc cho sketch.

## Kiểm tra và sử dụng

```sh
.venv/bin/python pico/inspect_pico.py --port /dev/cu.usbmodemXXXX
.venv/bin/python pico/inject_payload.py --port /dev/cu.usbmodemXXXX \
  --file prebuilt/stage1.bin --duration 15 --record-gap 0.002
```

Hãy thay đúng tên cổng nối tiếp (serial port) của bạn. Quá trình nạp sẽ kiểm tra phiên bản firmware, trạng thái rỗi (idle) và cấu hình open-drain. Xem tài liệu đấu dây để biết các chân kết nối và thời điểm chuyển cáp, và xem [tài liệu giao thức](PROTOCOL.md) để biết cách mã hóa bản ghi.
