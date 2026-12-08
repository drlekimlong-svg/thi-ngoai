"""Xem phiếu kiểm tra máy của MSSV giả (9999…) trên dự án THỬ: phiếu gửi từ SEB có vào đúng dự án thử không.

  python -B kiem_thu/xem_phieu_kiem_may.py [MSSV giả]

Chỉ đọc (ls_cc_kiem_may không xoa), chỉ in dòng MSSV 9999…: không in tên hay MSSV sinh viên thật.
Phiếu gửi từ SEB phải có seb = true (máy chủ đọc user agent ThiNgoaiSEB).
"""
import sys

from chung import Supabase

loc = sys.argv[1] if len(sys.argv) > 1 else '9999'
if not loc.startswith('9999'):
    sys.exit('Chỉ xem MSSV giả 9999…')
kq = Supabase().cc('ls_cc_kiem_may', {})
if not kq.get('ok'):
    sys.exit(f'Lỗi gọi ls_cc_kiem_may: {kq}')
ds = [x for x in kq['ds'] if str(x.get('mssv', '')).startswith(loc)]
print(f'Dự án thử: {len(ds)} phiếu MSSV {loc}…')
for x in ds[-10:]:
    print(f"  {x['luc']}  {x['mssv']}  {x['doi_tuong']}  {x['he_dieu_hanh']}  seb={x['seb']}  seb_trang={x['seb_trang']}  "
          f"go_viet={x['go_viet']}  luu_tep={x['luu_tep']}")
