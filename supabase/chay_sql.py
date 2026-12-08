"""Chạy tệp SQL ls_* trên dự án Supabase, theo cách của cong_cu_online/chay_sql.py của XQ (dùng lại lớp DuAn, chỉ đọc).

Dùng: python -X utf8 -B chay_sql.py <thu|that> <tệp.sql>… [--cho_phep_that]
Khóa nằm trong APP THI ONLINE/BI_MAT/ của XQ; không bao giờ in ra.
"""
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # không ghi __pycache__ vào thư mục của XQ
XQ = Path(r'K:\CLB NGOẠI KHOA\XQ BỤNG 2026-2027\APP THI ONLINE\app-thi-xq2627\cong_cu_online')
sys.path.insert(0, str(XQ))
from du_an import DuAn  # noqa: E402


def main(a):
    that = '--cho_phep_that' in a
    a = [x for x in a if x != '--cho_phep_that']
    if len(a) < 2:
        raise SystemExit(__doc__)
    da = DuAn(a[0], that)
    for t in a[1:]:
        bd = time.time()
        ma, kq = da.sql(Path(t).read_text(encoding='utf-8'))
        ok = ma in (200, 201)
        print(('ĐẠT ' if ok else 'LỖI ') + t, ma, f'{time.time() - bd:.1f} giây')
        if not ok or kq not in ([], None):
            print(kq if not isinstance(kq, list) else kq[:20])
        if not ok:
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
