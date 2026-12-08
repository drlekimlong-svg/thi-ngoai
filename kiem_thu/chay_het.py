"""Bộ kiểm L6 (LK01–LK10), chạy bằng một lệnh trên dự án thử xq2627-thu. Chỉ đề giả 00/99, MSSV giả 9999xxxx.

  python kiem_thu\\chay_het.py                       chạy mọi phép tự động (LK08 và phần tay LK09: xem tệp .md cùng thư mục)
  python kiem_thu\\chay_het.py --chi LK01,LK05       chỉ các phép này
  thêm --giu           không dọn dữ liệu giả (để xem); --so_may 50   số máy của LK05
  thêm --dong_dot_khac cho phép chạy khi trên dự án thử đang có đợt Y3/Y6 khác mở (phép kiểm sẽ đóng đợt đó)

Kết quả: kiem_thu\\_ket_qua\\<giờ>\\ket_qua.json, tom_tat.md. Mã thoát 0 khi mọi phép đã chạy đều đạt.
Dọn: không có gì khác trên dự án thử thì ls_kiem_xoa_het; có thì chỉ xóa các đợt KT* của lần chạy này.
"""
import argparse
import json
import sys
import time
import traceback

sys.dont_write_bytecode = True
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

import chung  # noqa: E402
from chung import KET_QUA, TIEN_TO, KetQua, Supabase, don_sach  # noqa: E402
import lk_ham  # noqa: E402
import lk04_lk10  # noqa: E402
import lk05_tai  # noqa: E402

# LK03 chạy cuối: quét trả lời của mọi phép trước. LK05 trước LK03 để quét cả trả lời lúc tải.
THU_TU = ['LK01', 'LK02', 'LK06', 'LK07', 'LK08', 'LK09', 'LK04', 'LK10', 'LK05', 'LK03']
HAM = {'LK01': lk_ham.lk01, 'LK02': lk_ham.lk02, 'LK03': lk_ham.lk03, 'LK06': lk_ham.lk06, 'LK07': lk_ham.lk07, 'LK09': lk_ham.lk09,
       'LK04': lk04_lk10.lk04, 'LK10': lk04_lk10.lk10, 'LK05': lk05_tai.lk05}
CAN = {  # hàm phải có trên dự án thử
    'LK02': ['ls_vao', 'ls_mo_de', 'ls_luu', 'ls_nop', 'ls_gt_tinh_hinh', 'ls_cc_dua_len'],
    'LK04': ['ls_vao', 'ls_nop', 'ls_gt_mo_ca', 'ls_cc_dua_len', 'ls_cc_keo_ve'],
    'LK05': ['ls_vao', 'ls_nop', 'ls_cc_dua_len', 'ls_cc_keo_ve'],
    'LK06': ['ls_nop', 'ls_kiem_nop', 'ls_cc_keo_ve'], 'LK07': ['ls_khoi_phuc', 'ls_tiep_tuc'], 'LK09': ['ls_mo_de', 'ls_cc_dua_len'],
    'LK10': ['ls_cc_xoa_dot', 'ls_cc_tinh_trang', 'ls_cc_keo_ve'],
}
TAY = {'LK08': 'LK08_SEB_tay.md', 'LK09': 'LK09_Y6_tay.md'}


def ham_co(sb):
    """Tên các hàm RPC trên dự án thử (đọc tài liệu OpenAPI bằng khóa bí mật); None nếu không đọc được."""
    ma, chu = sb.tho('GET', '/rest/v1/', dau={'Accept': 'application/openapi+json'}, khoa='bi_mat')
    try:
        return {p.rsplit('/', 1)[-1] for p in json.loads(chu).get('paths', {}) if p.startswith('/rpc/')} if 200 <= ma < 300 else None
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--chi', help='danh sách mã phép kiểm, cách nhau dấu phẩy')
    ap.add_argument('--giu', action='store_true')
    ap.add_argument('--dong_dot_khac', action='store_true')
    ap.add_argument('--so_may', type=int, default=50)
    a = ap.parse_args()
    chon = [x.strip().upper() for x in a.chi.split(',')] if a.chi else THU_TU
    sai = [x for x in chon if x not in HAM and x not in TAY]
    if sai:
        sys.exit(f'Không có phép kiểm: {", ".join(sai)}')
    chung.DONG_DOT_KHAC = a.dong_dot_khac
    sb = Supabase()
    sb.tra_loi = []
    co = ham_co(sb)
    tt = sb.cc('ls_cc_tinh_trang', {})
    mo_khac = [d for d in tt.get('dot') or [] if d.get('mo') and not str(d.get('ma_dot')).startswith(TIEN_TO)]
    if mo_khac and not a.dong_dot_khac and any(x not in ('LK01', 'LK03') for x in chon):
        sys.exit(f'Dừng: dự án thử đang có {len(mo_khac)} đợt {", ".join(sorted({d.get("doi_tuong") for d in mo_khac}))} khác đang mở '
                 '(có thể phiên khác đang thử). Chạy lại với --dong_dot_khac nếu chắc chắn được phép đóng.')
    gio = time.strftime('%Y%m%d-%H%M%S')
    print(f'Bộ kiểm L6 – {time.strftime("%d/%m/%Y %H:%M")} – dự án thử')
    ket, dang_ky, ngu_canh = [], [], {}
    for ma in [x for x in THU_TU if x in chon] + [x for x in chon if x not in THU_TU]:
        thieu = [f for f in CAN.get(ma, []) if co is not None and f not in co]
        if ma not in HAM:
            ket.append({'ma': ma, 'ten': f'kiểm bằng tay: kiem_thu\\{TAY[ma]}', 'dat': None, 'muc': [], 'so_lieu': {}, 'giay': 0})
        elif thieu:
            ket.append({'ma': ma, 'ten': 'CHƯA CHẠY: dự án thử chưa có hàm ' + ', '.join(thieu), 'dat': None, 'muc': [], 'so_lieu': {}, 'giay': 0})
        else:
            try:
                ket.append(HAM[ma](sb, dang_ky, ngu_canh, **({'so_may': a.so_may} if ma == 'LK05' else {}))
                           if ma in ('LK04', 'LK10', 'LK05') else HAM[ma](sb, dang_ky))
            except Exception as e:  # một phép lỗi không dừng cả bộ
                ket.append(KetQua(ma, 'lỗi khi chạy').xong(f'{e!r} | {traceback.format_exc(limit=3)[-600:]}'))
        r = ket[-1]
        if ma in TAY and ma in HAM:
            r['ten'] += f' (phần tay: kiem_thu\\{TAY[ma]})'
        trang = 'ĐẠT ' if r['dat'] else ('—   ' if r['dat'] is None else 'HỎNG')
        print(f'{trang} {ma} ({r["giay"]} giây) {r["ten"]}')
        for m in r['muc']:
            if not m[0]:
                print(f'       ✗ {m[1]}' + (f' → {m[2]}' if m[2] else ''))
    don = 'giữ dữ liệu giả (--giu)' if a.giu else (don_sach(sb, [d.ma_dot for d in dang_ky]) if dang_ky else 'không tạo dữ liệu')
    print('Dọn:', don)
    for c in ngu_canh.values():
        if c.get('tam'):
            __import__('shutil').rmtree(c['tam'], ignore_errors=True)
    thu = KET_QUA / gio
    thu.mkdir(parents=True, exist_ok=True)
    (thu / 'ket_qua.json').write_text(json.dumps({'gio': gio, 'don': don, 'ket': ket}, ensure_ascii=False, indent=1), 'utf-8')
    dong = [f'# Bộ kiểm L6 – {time.strftime("%d/%m/%Y %H:%M")}', '', '| Mã | Kết quả | Giây | Nội dung |', '|---|---|---|---|']
    dong += [f'| {r["ma"]} | {"đạt" if r["dat"] else ("—" if r["dat"] is None else "**HỎNG**")} | {r["giay"]} | {r["ten"]} |' for r in ket]
    for r in ket:
        hong = [m for m in r['muc'] if not m[0]]
        if hong:
            dong += ['', f'## {r["ma"]} hỏng', ''] + [f'- {m[1]}' + (f': `{m[2]}`' if m[2] else '') for m in hong]
        tk = r['so_lieu'].get('ham')
        if tk:
            dong += ['', f'## {r["ma"]}: thời gian từng hàm (giây)', '', '| Hàm | Lần | p50 | p95 | Chậm nhất | Thân lớn nhất (KB) | Lỗi HTTP |', '|---|---|---|---|---|---|---|']
            dong += [f'| {t} | {v["so"]} | {v["p50"]} | {v["p95"]} | {v["cham_nhat"]} | {v["than_lon_nhat_kb"]} | {v["loi_http"]} |' for t, v in tk.items()]
        khac = {kk: v for kk, v in r['so_lieu'].items() if kk != 'ham'}
        if khac:
            dong += ['', f'{r["ma"]}: ' + json.dumps(khac, ensure_ascii=False)]
    dong += ['', f'Dọn: {don}']
    (thu / 'tom_tat.md').write_text('\n'.join(dong) + '\n', 'utf-8')
    print(f'Kết quả: {thu}')
    return 0 if all(r['dat'] is not False for r in ket) else 1


if __name__ == '__main__':
    sys.exit(main())
