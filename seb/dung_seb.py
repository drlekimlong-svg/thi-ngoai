"""Dựng tệp cấu hình Safe Exam Browser (.seb, XML plist không mã hóa, như Moodle tạo).

  python dung_seb.py kiem_tra                               → seb/kiem_tra_may.seb (thoát không mật khẩu)
  python dung_seb.py thi y3 --mat <tệp MẬT> [--du_an thu]   → seb/thi_y3.seb (mật khẩu thoát ngẫu nhiên)

Mật khẩu thoát chỉ ghi vào tệp --mat (nối thêm, kèm giờ), không in ra màn hình; tệp .seb chỉ giữ băm SHA-256.
Hai loại tệp dùng chung mọi cài đặt (bộ gõ, tải tệp, chương trình bị cấm) để kiểm tra máy đúng như ngày thi.
"""
import argparse, datetime, hashlib, plistlib, secrets, sys
from pathlib import Path

GOC = 'https://drlekimlong-svg.github.io/thi-ngoai/'
UA_SEB = 'ThiNgoaiSEB/1'   # hàm ls_* và trang so chuỗi 'ThiNgoaiSEB'
CHU = 'abcdefghjkmnpqrstuvwxyz23456789'   # bỏ chữ dễ nhầm: i, l, o, 0, 1
CAM = ['Zalo.exe', 'Messenger.exe', 'Telegram.exe', 'UltraViewer_Desktop.exe', 'Viber.exe']   # Windows; SEB còn danh sách cấm sẵn có (AnyDesk, TeamViewer, Discord, Zoom…)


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
    ap.add_argument('--du_an', choices=['thu', 'that'], help='thêm ?du_an= vào trang thi')
    a = ap.parse_args()
    if a.loai == 'kiem_tra':
        ra = ghi('kiem_tra_may.seb', cau_hinh(GOC + 'kiem-tra/', '', GOC + 'kiem-tra/thoat.html'))
        print('Đã ghi', ra)
        return
    if not a.doi_tuong or not a.mat:
        sys.exit('Thiếu đối tượng (y3|y6) hoặc --mat.')
    mk = ''.join(secrets.choice(CHU) for _ in range(12))   # 60 bit: băm nằm trong kho công khai nên phải đủ dài
    url = GOC + a.doi_tuong + '/' + (f'?du_an={a.du_an}' if a.du_an else '')
    ra = ghi(f'thi_{a.doi_tuong}.seb', cau_hinh(url, hashlib.sha256(mk.encode()).hexdigest()))
    with open(a.mat, 'a', encoding='utf-8') as f:
        f.write(f'{datetime.datetime.now():%d/%m/%Y %H:%M}  Mật khẩu thoát SEB thi_{a.doi_tuong}.seb: {mk}\n')
    print('Đã ghi', ra, '; mật khẩu thoát ghi vào', a.mat)


if __name__ == '__main__':
    main()
