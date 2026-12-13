# Phần cứng và đấu dây

**Tiếng Việt** | [English](hardware.md) | [简体中文](hardware.zh-CN.md) · [Lắp ráp cho người mới & prompt cứu máy](beginner-assembly.vi.md)

## Ảnh đấu dây thực tế

![RP2040 Pico nối với mạch chia chân USB-C 24 pin](images/hardware.png)

Ảnh đấu dây vật lý được dùng cho bộ nạp Pico của dự án này. Hãy làm đúng theo sơ đồ chân bên dưới; màu dây trong ảnh chỉ mang tính tham khảo trực quan.

## Sơ đồ đấu dây

```
Cổng USB-C cái trên máy ảnh (Camera USB-C receptacle)
      ↑ cắm vào
Đầu cắm USB-C đực (mạch chia chân 24 pin, phơi ra cả hai mặt A và B)
      │
      ├─ A7  D− ──[tùy chọn 470Ω]── GP28   Pico serial TX (open-drain)
      ├─ A6  D+ ── 470Ω ─────────── GP27   reset
      ├─ A5  CC1 ─┐
      ├─ B5  CC2 ─┴─ 5.1kΩ ── GND
      ├─ VBUS (chọn một trong A4/A9/B4/B9) ── Pico 5V
      └─ GND  (chọn một trong A1/A12/B1/B12) ── Pico GND
```

Lưu ý: **nếu `A6/A7` không hoạt động, hãy thử `B6/B7`.**

## Ghi chú

- Cổng trên máy ảnh là đầu cái USB-C; bắt buộc phải có mạch chia chân đầu đực 24 pin để chạm tới các chân tín hiệu.
- Trong quá trình nạp payload, cổng USB-C của máy ảnh cắm vào mạch chia chân chứ không cắm vào máy tính.
- Chân D− dùng chế độ cực máng hở (open-drain); không sử dụng ngõ ra đẩy-kéo (push-pull) 3.3V.
- Không được đổi chỗ hai chân GP28 và GP27 cho nhau.
- GP29 (`MULTI_RX`) không nối.
- Điện trở `470Ω`: bắt buộc trên đường `GP27 → D+`; tùy chọn trên đường `GP28 → D−`.
- VBUS và GND: mỗi đường chỉ cần một dây là đủ; phía máy ảnh đã nối chung các chân này bên trong.

## Pin và tín hiệu reset

- Giữ nguyên pin trong máy ảnh; máy khởi động bình thường.
- Script sẽ bật sóng mang, phát xung mức thấp 10 µs trên GP27 để reset máy ảnh, rồi phát lại nhóm bản ghi.
- **Không cần tháo pin khi đã có đường reset.** Cách tháo pin để khởi động nguội là phương pháp v7 cũ và hiện không còn sử dụng nữa.

## Chuyển cáp sang máy tính

- Payload phát hiện chuyển trạng thái VBUS từ thấp → cao. Sau lần nháy đèn dài, hãy rút mạch chia chân 24 pin khỏi máy ảnh và cắm cáp USB-C bình thường nối vào máy tính.
- Nguồn 5V của Pico và 5V của máy Mac có thể cấp ngược qua đường VBUS của máy ảnh; Pico có thể bị ngắt kết nối khỏi máy Mac. Điều này không ảnh hưởng đến payload đã đang chạy trong máy ảnh.

## Đèn LED

- Một lần nháy dài (0,4 giây): payload đã chạy.
- Số lần chớp ngắn: xung nhịp USB/PHY → DWC3 → cấu hình EP0 → chờ máy chủ.
- Sau đó cứ mỗi 2 giây chớp ngắn một lần: đang chờ máy chủ nhận diện (enumeration).
- Nếu dừng hẳn sau lần chớp ngắn thứ N: bước tương ứng không phản hồi.

## Dừng / quay lại khởi động bình thường

Từ thư mục gốc của kho lưu trữ:

```sh
python3 fastboot/pico/reset_only.py --port /dev/cu.usbmodemXXXX
```

Lệnh sẽ phát một xung reset qua GP27, tắt sóng mang, và máy ảnh quay lại khởi động bình thường mà không cần tháo pin. Tắt nguồn hoặc tháo pin cũng cho kết quả tương tự: payload nằm trong SRAM nên sẽ tự mất khi mất điện.

## Giới hạn

- Đây là khởi động nối tiếp qua BootROM, không phải lỗi bảo mật chạy lúc runtime; cần đấu dây chuyên dụng và căn thời điểm reset.
- Chỉ ghi vào SRAM; hoàn toàn không ghi vào eMMC, thẻ SD hay OTP.
