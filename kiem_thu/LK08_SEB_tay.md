# LK08 – Safe Exam Browser: danh sách kiểm bằng tay (10–13/12)

Mục đích: trang thi và trang kiểm tra máy chạy trong SEB trên các máy sinh viên sẽ mang tới; gõ được tiếng Việt; Lưu tệp được.
Chỉ dùng **đợt chạy thử** (đề 00, 99; mã cố định của bản chạy thử) và **MSSV giả 9999xxxx**. Không dùng mã thật, danh sách thật.

## Chuẩn bị (người kiểm, trên laptop)

1. Đưa đợt chạy thử lên dự án thử: `python -B Y3_Thi_tren_may\_nguon\dua_len.py --du_an thu --chay-thu` (Y6: thư mục `Y6_Thi_tren_may`).
2. Mở bảng giám thị (`…/y3/giam-thi.html`), đăng nhập bằng mã giám thị của bản chạy thử, ghi **mã phòng** lên bảng, mở ca 00 + 99.
3. Chép ba tệp **của dự án thử** `seb/kiem_tra_may_thu.seb`, `seb/thi_y3_thu.seb`, `seb/thi_y6_thu.seb` vào USB. Tệp không đuôi `_thu` là của dự án thật: không dùng cho buổi kiểm, buổi thi thử.
4. Xong buổi kiểm: `python -B …\xoa_tren_mang.py --du_an thu --chay-thu --chap_nhan`.

## Ma trận máy

Ghi mỗi ô: **Đ** (đạt), **H** (hỏng, ghi số mục hỏng), **–** (không có máy).

| Máy | Bàn phím / bộ gõ | Trang kiểm tra | Trang thi Y3 | Trang thi Y6 |
|---|---|---|---|---|
| Windows 10/11, SEB 3.x | Unikey (Telex) | | | |
| Windows 10/11, SEB 3.x | EVKey (Telex) | | | |
| Windows 10/11, SEB 3.x | Bàn phím Tiếng Việt của Windows | | | |
| macOS, SEB 3.x | Bộ gõ tiếng Việt của macOS | | | |
| iPad + bàn phím rời, SEB iOS | Bàn phím tiếng Việt của iPadOS | | | |

## Từng máy

| # | Bước | Mong đợi |
|---|---|---|
| 1 | Mở `kiem_tra_may_thu.seb` (nhấp đúp; iPad: mở từ Tệp hoặc đường dẫn `sebs://`) | SEB mở toàn màn hình, vào trang kiểm tra; không hỏi mật khẩu cấu hình; dòng "Kết quả lưu vào" ghi **dự án THỬ** |
| 2 | Trang kiểm tra: dòng "Trình duyệt" | Ghi nhận là SEB (user agent có `ThiNgoaiSEB` hoặc có `window.SafeExamBrowser`) |
| 3 | Gõ câu mẫu tiếng Việt có dấu vào ô thử (Telex: `Người bệnh tỉnh, sinh hiệu ổn định.`) | Chữ ra đúng dấu, không lặp ký tự, không nhảy con trỏ; trang báo đạt |
| 4 | Bấm "Lưu tệp thử" | Tải được một tệp; SEB không chặn; trang báo đạt |
| 5 | Gửi kết quả (MSSV 9999xxxx, họ tên giả) | Trang báo đã gửi. Trên laptop: `python -B thi-ngoai/kiem_thu/xem_phieu_kiem_may.py` (chỉ đọc dự án thử) có dòng MSSV đó, giờ vừa gửi, `seb=True`, đúng hệ điều hành. Không thấy dòng = phiếu đã vào nhầm dự án: dừng, báo điều phối |
| 6 | Thoát SEB (mật khẩu thoát của tệp .seb), mở `thi_y3_thu.seb` | Vào trang thi Y3; không có dải đỏ "Chưa nối được máy chủ thi" (cầu nối chạy trễ mã app được trong SEB) |
| 7 | Gõ MSSV giả, số máy, **mã phòng** | Vào ca; trắc nghiệm hiện ra; ảnh câu hỏi (nếu có) hiện |
| 8 | Bảng giám thị (máy giám thị, trình duyệt thường) | Dòng của máy này **không** có cảnh báo "không dùng SEB" |
| 9 | Làm, nộp trắc nghiệm → Tình huống 1 Phần A: gõ tiếng Việt vào mọi loại ô (ô nhiều dòng, bảng, tờ điều trị) | Gõ đúng dấu; chip mạng ghi "Trên mạng"; "Máy chủ: đã lưu hh:mm" cập nhật |
| 10 | Thử Alt+Tab / Cmd+Tab / vuốt đổi ứng dụng; thử dán (Ctrl+V) | SEB chặn chuyển ứng dụng; app chặn dán và đếm |
| 11 | Nộp Phần A | Phần B tự mở (tự mở B đang bật) |
| 12 | Nộp Phần B | Màn hình đã nộp có mã xác thực; bảng giám thị ghi đã nộp đúng mã |
| 13 | Nút "Lưu tệp" ở màn hình đã nộp (hoặc khi gửi hỏng) | Tải **một** tệp JSON bài làm (không kèm PDF tự tải); SEB cho tải |
| 14 | Tải lại trang giữa Phần A (F5 / Cmd+R nếu SEB cho) | Vào lại đúng phần đang làm, không mất chữ đã gõ |
| 15 | Lặp 6–13 với `thi_y6_thu.seb` (Y6: gõ mã A trên phiếu thay cho mã phòng, không có trắc nghiệm) | Như trên |

## Ghi lại

- Phiên bản SEB, hệ điều hành, bộ gõ của từng máy; mục hỏng kèm ảnh chụp màn hình (không chụp tờ mã MẬT).
- Chuỗi user agent thực tế của SEB từng máy (để đối chiếu `ua_seb`).
- Kết quả dán vào `L6_ban_giao.md` mục LK08.
