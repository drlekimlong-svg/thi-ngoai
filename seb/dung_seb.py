"""Dựng tệp cấu hình Safe Exam Browser (.seb, XML plist không mã hóa, như Moodle tạo).

  python dung_seb.py kiem_tra --du_an thu                 → seb/kiem_tra_may_thu.seb (thoát không mật khẩu)
  python dung_seb.py thi y3 --du_an thu --mat <tệp MẬT>   → seb/thi_y3_thu.seb (mật khẩu thoát ngẫu nhiên)
  --du_an that: tệp không đuôi (kiem_tra_may.seb, thi_y3.seb) cho dự án thi thật.

Tệp nào cũng ghi rõ ?du_an= ở trang mở đầu: SEB mở trang theo tệp, không theo tab Chrome đang mở,
nên không để trang tự chọn dự án (chọn sai thì phiếu thử lưu vào dự án thi thật).

Mật khẩu thoát chỉ ghi vào tệp --mat (nối thêm, kèm giờ), không in ra màn hình; tệp .seb chỉ giữ băm SHA-256.
Hai loại tệp dùng chung mọi cài đặt (bộ gõ, tải tệp, chương trình bị cấm) để kiểm tra máy đúng như ngày thi.
"""
import argparse, datetime, hashlib, plistlib, secrets, sys
from pathlib import Path

GOC = 'https://drlekimlong-svg.github.io/thi-ngoai/'
UA_SEB = 'ThiNgoaiSEB/1'   # hàm ls_* và trang so chuỗi 'ThiNgoaiSEB'
CHU = 'abcdefghjkmnpqrstuvwxyz23456789'   # bỏ chữ dễ nhầm: i, l, o, 0, 1
CAM = ['Zalo.exe', 'Messenger.exe', 'Telegram.exe', 'UltraViewer_Desktop.exe', 'Viber.exe',   # Windows; SEB còn danh sách cấm sẵn có (AnyDesk, TeamViewer, Discord, Zoom…)
       'AutoHotkey.exe', 'AutoHotkeyU64.exe', 'AutoHotkeyU32.exe', 'AutoHotkey64.exe', 'AutoHotkey32.exe']   # gõ tự động: cho phím gửi vào (enableInjected) thì phải cấm


def cau_hinh(start_url, bam_mat_khau, quit_url=''):
    return {
        'sebConfigPurpose': 0,               # 0 = mở bài thi (không đổi cài đặt máy)
        'startURL': start_url,
        'allowQuit': True,
        'hashedQuitPassword': bam_mat_khau,  # '' = thoát không cần mật khẩu
        'quitURL': quit_url,
        'quitURLConfirm': False,
        'browserUserAgent': UA_SEB,          # hậu tố thêm vào user agent
        'allowDownloads': True,              # nút Lưu tệp khi mất mạng (Windows)
        'allowDownUploads': True,            # như trên (macOS, iOS)
        'allowUploads': False,
        'downloadDirectoryWin': '',          # trống = thư mục Tải về của máy
        'openDownloads': False,
        # Windows: tắt explorer thay vì tạo màn hình riêng, để Unikey, EVKey (móc bàn phím trên màn hình gốc) vẫn gõ được
        'createNewDesktop': False,
        'killExplorerShell': True,
        # SEB 3.10 chặn phím do chương trình khác gửi vào (UniKey, EVKey gửi chữ có dấu đúng kiểu này); 3.10.3 cho bật lại.
        # shortcut: bản 3.10.0–3.10.2 không có khóa này nên vẫn chặn: sinh viên phải cài bản mới nhất.
        'enableInjected': True,
        # Bỏ bước dò máy ảo: từ 3.10.1 bước này đọc cảm biến phần cứng, làm treo cả máy Dell Vostro 15-3568 của một sinh viên (13/12).
        # Đổi lại SEB chạy được trong máy ảo; giám thị nhìn màn hình là thấy (anh Long chấp nhận 13/12).
        'allowVirtualMachine': True,
        # Không đặt clipboardPolicy: mặc định Isolated (bộ nhớ tạm riêng của SEB, xóa bộ nhớ tạm của máy) cho chép trong đề,
        # dán vào bài làm như anh Long cho phép (09/12), không dán được chữ từ ngoài SEB. Block thì chặn cả chép trong đề.
        'prohibitedProcesses': [{'active': True, 'os': 1, 'executable': t, 'originalName': t, 'description': '',
                                 'identifier': '', 'user': '', 'currentUser': False, 'strongKill': False} for t in CAM],
    }


def ghi(ten, d):
    ra = Path(__file__).resolve().parent / ten
    ra.write_bytes(plistlib.dumps(d, fmt=plistlib.FMT_XML, sort_keys=True))
    return ra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('loai', choices=['kiem_tra', 'thi'])
    ap.add_argument('doi_tuong', nargs='?', choices=['y3', 'y6'])
    ap.add_argument('--mat', help='tệp MẬT nhận mật khẩu thoát (bắt buộc với "thi")')
    ap.add_argument('--du_an', choices=['thu', 'that'], required=True, help='dự án ghi vào trang mở đầu và đuôi tên tệp')
    a = ap.parse_args()
    duoi = '_thu' if a.du_an == 'thu' else ''
    if a.loai == 'kiem_tra':   # quitURL không kèm ?du_an: nút Thoát của trang mở thoat.html trơn
        ra = ghi(f'kiem_tra_may{duoi}.seb', cau_hinh(GOC + f'kiem-tra/?du_an={a.du_an}', '', GOC + 'kiem-tra/thoat.html'))
        print('Đã ghi', ra)
        return
    if not a.doi_tuong or not a.mat:
        sys.exit('Thiếu đối tượng (y3|y6) hoặc --mat.')
    mk = ''.join(secrets.choice(CHU) for _ in range(12))   # 60 bit: băm nằm trong kho công khai nên phải đủ dài
    ten = f'thi_{a.doi_tuong}{duoi}.seb'
    ra = ghi(ten, cau_hinh(GOC + f'{a.doi_tuong}/?du_an={a.du_an}', hashlib.sha256(mk.encode()).hexdigest()))
    with open(a.mat, 'a', encoding='utf-8') as f:
        f.write(f'{datetime.datetime.now():%d/%m/%Y %H:%M}  Mật khẩu thoát SEB {ten}: {mk}\n')
    print('Đã ghi', ra, '; mật khẩu thoát ghi vào', a.mat)


if __name__ == '__main__':
    main()
