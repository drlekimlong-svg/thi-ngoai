# LK09 – Y6: danh sách kiểm bằng tay (trước 16/12)

Phần tự động của LK09 (gõ mã A, TH1 → TH2, B tự mở, bảng giám thị Y6) nằm trong `python kiem_thu\chay_het.py --chi LK09`.
Phần dưới đây cần trình duyệt thật và tắt mạng thật. Chỉ dùng **đợt chạy thử Y6** (đề 00, mã cố định của bản chạy thử) và **MSSV giả 9999xxxx**.

## Chuẩn bị

1. `python -B Y6_Thi_tren_may\_nguon\dua_len.py --du_an thu --chay-thu`.
2. Bảng giám thị Y6 (`…/y6/giam-thi.html`) mở trên một máy khác hoặc điện thoại, đăng nhập bằng mã giám thị chạy thử.
3. Hai máy thí sinh: Windows + Chrome, macOS + Chrome (hoặc SEB nếu đã qua LK08). Phiếu giả in sẵn mã A, mã B chạy thử.
4. Xong: `python -B Y6_Thi_tren_may\_nguon\xoa_tren_mang.py --du_an thu --chay-thu --chap_nhan`.

## Các bước

| # | Bước | Mong đợi | Đ/H |
|---|---|---|---|
| 1 | Máy 1: MSSV 99990001, họ tên giả, số máy, gõ **mã A** trên phiếu (thử gõ chữ thường, thiếu gạch nối) | Phần A Tình huống 1 hiện ra | |
| 2 | Gõ sai mã A 3 lần | Báo sai, không hiện đề; bảng giám thị không lỗi | |
| 3 | Làm Phần A ~2 phút, nộp A | Phần B **tự mở** (không cần giám thị); bảng ghi "mở B" | |
| 4 | Nộp B | Màn hình đã nộp, mã xác thực; bảng ghi TH1 đã nộp đúng mã | |
| 5 | Sang Tình huống 2: gõ mã A của TH2, làm, nộp A, B tự mở, nộp B | Như 1–4; bảng có hai dòng đã nộp, "chưa vào" không còn MSSV này | |
| 6 | **Dự phòng B khi mất mạng:** máy 2 (99990002) mở Phần A TH1, làm 1 phút, **tắt Wi-Fi**, nộp A | App báo mất mạng; vẫn khóa A tại máy | |
| 7 | Giám thị gõ **mã Phần B của đợt** (tờ MẬT, bản chạy thử) vào ô dự phòng trên máy 2 | Phần B mở bằng bản mã đã tải sẵn lúc mở A (`du_phong`), không cần mạng | |
| 8 | Làm B khi vẫn tắt mạng; để hết giờ (hoặc nộp) | App tự nộp/khóa; nút **Lưu tệp** tải **một** tệp JSON | |
| 9 | Chép tệp JSON vào USB → laptop → thư mục bài của đợt chạy thử; bật lại Wi-Fi | Khi có mạng lại, app gửi bài lên; bảng giám thị ghi đã nộp; tệp USB và bài trên mạng cùng mã xác thực | |
| 10 | Đổi Wi-Fi sang 4G điện thoại giữa Phần A (máy 1, TH2 nếu còn) | Lưu tiếp bình thường; bảng có thể báo "mạng khác phòng" (chỉ báo) | |
| 11 | Hai thiết bị cùng MSSV: máy 2 mở bài của 99990001 đang làm | Máy 2 bị chặn, màn chắn "Máy này chưa được phép…"; bảng báo "thiết bị khác gửi bài" | |
| 12 | Giám thị bấm "lấy lại bài đang làm từ máy chủ" trên máy 2, nhập mã giám thị | Máy 2 nhận bài làm tiếp; máy 1 báo bài đã chuyển máy | |
| 13 | Tải lại trang giữa Phần B (máy đang làm) | Vào lại đúng Phần B, không mất chữ | |
| 14 | Laptop: `keo_ve.py --du_an thu --chay-thu` rồi `tong_hop_bai.py` | Đủ bài, mã khớp; bài nộp qua USB (bước 9) không bị ghi đè hay trùng | |

## Ghi lại

Máy, trình duyệt, mạng (Wi-Fi bệnh viện / 4G), mục hỏng kèm giờ. Kết quả dán vào `L6_ban_giao.md` mục LK09.
