"""LK04 đối chiếu máy chủ Python ↔ Supabase; LK10 kéo về → tong_hop_bai.py → xóa trên mạng.

LK04: cùng kịch bản (thí sinh giả, đề chạy thử 00 + 99, nội dung bài tất định) chạy qua may_chu_thi.py --chay-thu trên BẢN SAO
thư mục app trong thư mục tạm, và qua Supabase; kéo về bằng keo_ve.py của L4; so từng BaiLam_*.json, BienNhan_*.pdf (từng byte),
_ca_thi.json, bảng giám thị, rồi chạy tong_hop_bai.py hai bên và so kiem_tra_nop_bai.xlsx. Không chép tệp MẬT thật nào vào bản sao.
Máy chủ Python được mở lượt 2 ngay sau khi giám thị đăng nhập (danh sách > 30): từ 08/12 tối laptop không chặn lượt 2 nữa,
chỉ báo SAI LƯỢT; mở trước để không ai bị gắn SAI LƯỢT, bảng hai bên so khớp. _luot_thi.json và nhật ký "MỞ LƯỢT 2" không so.
"""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from chung import APP, DotGia, KetQua, LoiKiem, MayChuMang, MayChuPython, ThiSinh, keo_ve

NGUON = APP['Y3'] / '_nguon'
GOC_GIO = 1765500000000


def cong_trong():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    c = s.getsockname()[1]
    s.close()
    return c


def chay_py(lenh, cwd, env=None, han=600):
    r = subprocess.run([sys.executable, '-B', *map(str, lenh)], cwd=cwd, capture_output=True, timeout=han,
                       env={**os.environ, 'PYTHONIOENCODING': 'utf-8', **(env or {})})
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


# ------------------------------------------------------------------ máy chủ Python trên bản sao
class BanSaoPython:
    def __init__(self, tam, dot, trong):
        y3 = self.goc = tam / 'Y3_Thi_tren_may'
        shutil.copytree(NGUON, y3 / '_nguon', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(APP['Y3'] / 'USB_chay_thu', y3 / 'USB_chay_thu')
        (y3 / 'Tai_lieu').mkdir(parents=True)
        shutil.copy2(APP['Y3'] / 'Tai_lieu' / 'Mau_danh_sach_thi.xlsx', y3 / 'Tai_lieu')
        (y3 / 'Giam_thi_MAT').mkdir()
        for f in (APP['Y3'] / 'Giam_thi_MAT').glob('*_chay_thu.json'):
            shutil.copy2(f, y3 / 'Giam_thi_MAT')
        ds = {m: {'ho_ten': t, 'dot': d} for m, t, d in trong}
        for ten in ('ds_thi_chay_thu.json', 'ds_thi.json'):  # ds_thi.json cho tong_hop_bai.py (THI_DU_LIEU)
            (y3 / 'Giam_thi_MAT' / ten).write_text(json.dumps(ds, ensure_ascii=False, indent=1), 'utf-8')
        self.luu = y3 / 'Bai_lam_chay_thu'
        (self.luu / '_dang_lam').mkdir(parents=True)
        (self.luu / '_dot_thi.json').write_text(json.dumps({'ma_dot': dot.ma_dot, 'co_so': 'BVAB', 'ten_dot': dot.ten, 'ngay_thi': '',
                                                            'de_chon': dot.de, 'da_in': False}, ensure_ascii=False), 'utf-8')
        chon = dict(dot.tn_chon)
        for i, m in enumerate(NGOAI, 1):  # Supabase gán bộ dự phòng 01, 02… theo thứ tự mở TN
            chon[m] = dot.tn_du_phong[f'_du_phong_{i:02d}']
        (self.luu / '_dang_lam' / '_chon_tn.json').write_text(json.dumps(chon), 'utf-8')
        self.cong = cong_trong()
        self.nk = open(tam / 'may_chu_python.log', 'wb')
        self.p = subprocess.Popen([sys.executable, '-B', str(y3 / '_nguon' / 'may_chu_thi.py'), '--chay-thu', '--cong', str(self.cong)],
                                  cwd=y3 / '_nguon', stdout=self.nk, stderr=subprocess.STDOUT, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
        for _ in range(100):
            try:
                MayChuPython(self.cong).goi('chao')
                return
            except OSError:
                time.sleep(0.2)
        raise LoiKiem('máy chủ Python bản sao không lên')

    def tat(self):
        self.p.terminate()
        self.p.wait(10)
        self.nk.close()


NGOAI = ['99990901', '99990902']


def kich_ban(tao_mc, dot, ma_gt, ma_phong, trong, nghi=1.0):  # nhịp lưu 1 giây: đối chiếu, không phải phép tải (LK05)
    """trong: thí sinh trong danh sách sẽ thi (một người trong danh sách vắng). Trả (danh sách ThiSinh, tinh_hinh)."""
    gt = tao_mc()
    gt.goi('dang_nhap', {'ma': ma_gt})
    if isinstance(gt, MayChuPython):  # laptop > 30 thí sinh tự chia hai lượt (L4, 08/12): mở lượt 2 trước để không ai bị báo SAI LƯỢT
        x = gt.goi('mo_luot', {'chap_nhan': True})
        if not x.get('ok'):
            raise LoiKiem(f'máy chủ Python không mở lượt 2: {x}')
    ts = [ThiSinh(tao_mc(), dot, m, t, f'{i + 1:02d}', thiet_bi=f'{i + 1:016x}', ma_phong=ma_phong, nghi=nghi, so_luu=2, goc_gio=GOC_GIO + i * 7000)
          for i, (m, t, _) in enumerate(trong)]
    luong = [threading.Thread(target=x.ca_y3, args=(300,)) for x in ts]
    nua = len(luong) // 2
    for l in luong[:nua]:  # nửa vào trước khi mở ca (chờ ca), nửa vào sau
        l.start()
    time.sleep(4)
    gt.goi('mo_ca', {'de1': dot.de[0], 'de2': dot.de[-1]})
    for l in luong[nua:]:
        l.start()
    for l in luong:
        l.join()
    for j, m in enumerate(NGOAI):  # lần lượt, để bộ câu dự phòng gán đúng thứ tự
        x = ThiSinh(tao_mc(), dot, m, f'Ngoài Danh Sách Giả {j + 1}', f'{50 + j}', thiet_bi=f'{900 + j:016x}', ma_phong=ma_phong,
                    nghi=0, so_luu=1, goc_gio=GOC_GIO + (900 + j) * 7000)
        x.ca_y3(60)
        ts.append(x)
    a, b = ts[0], ts[1]
    a.goi('nop', {'phien': a.S['phien'], 'may': a.may, 'tep': a.S['nop']['tep'], 'pdf': ''})  # gửi lại cùng bài
    b.S['tl']['B']['them'] = 'sửa sau khi nộp'
    b.S['nop'] = b.dong_goi()
    b.goi('nop', {'phien': b.S['phien'], 'may': b.may, 'tep': b.S['nop']['tep'], 'pdf': ''})  # bài khác: _lan2
    return ts, gt.goi('tinh_hinh')


def tep_bai(luu):
    return {f'{p.parent.name}/{p.name}': p.read_bytes() for p in Path(luu).glob('*/*') if p.parent.name.startswith(('Dot', 'Khac'))
            and p.suffix in ('.json', '.pdf')}


def tom_hinh(tt):
    hang = {(h['mssv'], str(h['th'])): {k: h.get(k) for k in ('ca', 'ho_ten', 'dot', 'de', 'giai_doan', 'mo_B', 'ma')} for h in tt.get('hang') or []}
    chua = sorted(c['mssv'] for c in tt.get('chua_vao') or [])
    ca = [{k: c.get(k) for k in ('so', 'de', 'mo', 'da_mo_th', 'so_sv')} for c in tt.get('ca') or []]
    return hang, chua, ca


def doc_xlsx(p):
    import openpyxl
    wb = openpyxl.load_workbook(p, read_only=True)
    ra = {}
    for ws in wb.worksheets:
        dong = [list(r) for r in ws.iter_rows(values_only=True)]
        bo = {i for i, v in enumerate(dong[0] if dong else []) if 'phách' in str(v or '').lower()}
        ra[ws.title] = [[v for i, v in enumerate(r) if i not in bo] for r in dong]
    return ra


def keo_l4(goc, luu, k):
    """Kéo về bằng keo_ve.py của L4; lỗi thì ghi và dùng bản kéo của L6."""
    if (NGUON / 'keo_ve.py').exists():
        ma, ra = chay_py([NGUON / 'keo_ve.py', '--du_an', 'thu', '--chay-thu', '--du-lieu', goc, '--luu', luu, '--tu_dau'], NGUON)
        if k.kiem(ma == 0, 'keo_ve.py của L4 chạy xong (mã thoát 0)', ra[-400:]):
            return 'L4'
    return None


def lk04(sb, dang_ky, ngu_canh, so_ts=40):
    k = KetQua('LK04', f'Đối chiếu {so_ts} thí sinh giả: may_chu_thi.py ↔ Supabase, từng byte, tong_hop_bai.py')
    tam = Path(tempfile.mkdtemp(prefix='lk04_'))
    dot = DotGia('Y3', so_ts - len(NGOAI) + 1)  # +1: một thí sinh trong danh sách vắng (chua_vao)
    trong = dot.ts[:-1]
    py = BanSaoPython(tam, dot, dot.ts)
    try:
        t0 = time.time()
        ts_py, tt_py = kich_ban(lambda: MayChuPython(py.cong), dot, 'GGGG-GGGG', '', trong)
        k.so_lieu['giay_python'] = round(time.time() - t0, 1)
    finally:
        py.tat()
    k.kiem(all(not x.loi for x in ts_py), 'mọi thí sinh đi trọn ca trên máy chủ Python', [x.loi for x in ts_py if x.loi][:3])
    dot.dua_len(sb)
    dang_ky.append(dot)
    gt = MayChuMang(sb, dot.ma_dot, 'Y3')
    ma_phong = dot.ma_phong(gt)
    t0 = time.time()
    ts_sb, tt_sb = kich_ban(lambda: MayChuMang(sb, dot.ma_dot, 'Y3'), dot, dot.ma['giam_thi'], ma_phong, trong)
    k.so_lieu['giay_supabase'] = round(time.time() - t0, 1)
    k.kiem(all(not x.loi for x in ts_sb), 'mọi thí sinh đi trọn ca trên Supabase', [x.loi for x in ts_sb if x.loi][:3])
    # bảng giám thị
    h_py, c_py, ca_py = tom_hinh(tt_py)
    h_sb, c_sb, ca_sb = tom_hinh(tt_sb)
    lech = [kb for kb in set(h_py) | set(h_sb) if h_py.get(kb) != h_sb.get(kb)]
    k.kiem(not lech, f'bảng giám thị: {len(h_py)} dòng giống nhau (ca, tên, đợt, đề, giai đoạn, mở B, mã)',
           {'lech': [(kb, h_py.get(kb), h_sb.get(kb)) for kb in sorted(lech)[:3]]})
    k.kiem(c_py == c_sb and c_py, 'bảng giám thị: chua_vao giống nhau', {'py': c_py, 'sb': c_sb})
    k.kiem(ca_py == ca_sb, 'bảng giám thị: danh sách ca giống nhau', {'py': ca_py, 'sb': ca_sb})
    # kéo về
    goc_mang = tam / 'mang'
    luu = goc_mang / 'Bai_lam'
    luu.mkdir(parents=True)
    (goc_mang / 'Giam_thi_MAT').mkdir()
    shutil.copy2(py.goc / 'Giam_thi_MAT' / 'ds_thi.json', goc_mang / 'Giam_thi_MAT' / 'ds_thi.json')
    (luu / '_dot_thi.json').write_text(json.dumps({'ma_dot': dot.ma_dot}), 'utf-8')
    ai_keo = keo_l4(goc_mang, luu, k)
    if not ai_keo:
        keo_ve(sb, dot.ma_dot, luu)
        ai_keo = 'L6 (dự phòng)'
    k.so_lieu['keo_ve'] = ai_keo
    a, b = tep_bai(py.luu), tep_bai(luu)
    k.so_lieu['so_tep_python'], k.so_lieu['so_tep_mang'] = len(a), len(b)
    k.kiem(set(a) == set(b) and a, f'cùng {len(a)} tệp bài, biên nhận (Dot1, Dot2, Khac, _lan2)',
           {'chi_python': sorted(set(a) - set(b))[:5], 'chi_mang': sorted(set(b) - set(a))[:5]})
    khac = [t for t in set(a) & set(b) if a[t] != b[t]]
    k.kiem(not khac, 'từng tệp giống nhau từng byte', sorted(khac)[:5])
    for ten in ('_ca_thi.json', '_hien_hanh.json'):
        f1, f2 = py.luu / '_dang_lam' / ten, luu / '_dang_lam' / ten
        if not k.kiem(f1.exists() and f2.exists(), f'có _dang_lam/{ten} cả hai bên', {'py': f1.exists(), 'mang': f2.exists()}):
            continue
        x1, x2 = json.loads(f1.read_text('utf-8')), json.loads(f2.read_text('utf-8'))
        if ten == '_ca_thi.json':
            bo = lambda x: ({**x, 'ca': [{kk: v for kk, v in c.items() if kk != 'luc'} for c in x.get('ca', [])]})  # noqa: E731
            k.kiem(bo(x1) == bo(x2), '_ca_thi.json giống nhau (trừ giờ mở ca)', {'py': bo(x1), 'mang': bo(x2)})
        else:
            k.kiem(set(x1) == set(x2), '_hien_hanh.json cùng các bài (phiên do máy tạo, không so)', sorted(set(x1) ^ set(x2))[:5])
    # tong_hop_bai.py hai bên
    ket = {}
    for ten, goc, bl in (('python', py.goc, py.luu), ('mang', goc_mang, luu)):
        cham = goc / 'Cham_AI'
        ma, ra = chay_py([NGUON / 'tong_hop_bai.py', bl, cham], NGUON, env={'THI_DU_LIEU': str(goc)})
        k.kiem(ma == 0 and (cham / 'kiem_tra_nop_bai.xlsx').exists(), f'tong_hop_bai.py chạy xong bên {ten}', ra[-300:])
        ket[ten] = cham / 'kiem_tra_nop_bai.xlsx'
    if all(p.exists() for p in ket.values()):
        x1, x2 = doc_xlsx(ket['python']), doc_xlsx(ket['mang'])
        lech = [(s, i) for s in set(x1) | set(x2) for i in range(max(len(x1.get(s, [])), len(x2.get(s, []))))
                if (x1.get(s) or [])[i:i + 1] != (x2.get(s) or [])[i:i + 1]]
        k.kiem(not lech, 'kiem_tra_nop_bai.xlsx hai bên giống nhau (trừ cột phách)', lech[:5])
    ngu_canh['lk04'] = {'dot': dot, 'goc': goc_mang, 'luu': luu, 'tam': tam}
    return k.xong()


# ------------------------------------------------------------------ LK10
def lk10(sb, dang_ky, ngu_canh):
    k = KetQua('LK10', 'Kéo về → tong_hop_bai.py → xóa trên mạng; xóa bị từ chối khi thiếu một bài; còn 0 sau xóa')
    c = ngu_canh.get('lk04')
    if not c:  # chạy riêng: một đợt nhỏ 5 thí sinh
        tam = Path(tempfile.mkdtemp(prefix='lk10_'))
        dot = DotGia('Y3', 5).dua_len(sb)
        dang_ky.append(dot)
        gt = MayChuMang(sb, dot.ma_dot, 'Y3')
        ma_phong = dot.ma_phong(gt)
        gt.goi('mo_ca', {'de1': dot.de[0], 'de2': dot.de[-1]})
        ts = [ThiSinh(MayChuMang(sb, dot.ma_dot, 'Y3'), dot, m, t, f'{i + 1:02d}', ma_phong=ma_phong, nghi=0, so_luu=1) for i, (m, t, _) in enumerate(dot.ts)]
        for x in ts:
            x.ca_y3(60)
        goc = tam / 'mang'
        luu = goc / 'Bai_lam'
        luu.mkdir(parents=True)
        (goc / 'Giam_thi_MAT').mkdir()
        (goc / 'Giam_thi_MAT' / 'ds_thi.json').write_text(json.dumps({m: {'ho_ten': t, 'dot': d} for m, t, d in dot.ts}, ensure_ascii=False), 'utf-8')
        (luu / '_dot_thi.json').write_text(json.dumps({'ma_dot': dot.ma_dot}), 'utf-8')
        if not keo_l4(goc, luu, k):
            keo_ve(sb, dot.ma_dot, luu)
        c = {'dot': dot, 'goc': goc, 'luu': luu}
    dot, goc, luu = c['dot'], c['goc'], c['luu']
    cham = goc / 'Cham_AI_lk10'
    ma, ra = chay_py([NGUON / 'tong_hop_bai.py', luu, cham], NGUON, env={'THI_DU_LIEU': str(goc)})
    k.kiem(ma == 0, 'tong_hop_bai.py trên bài kéo về: chạy xong', ra[-300:])
    sha = {f'{p.parent.name}/{p.stem}': hashlib.sha256(p.read_bytes()).hexdigest() for p in luu.glob('*/BaiLam_*.json')}
    k.so_lieu['so_bai'] = len(sha)
    sb.cc('ls_cc_dong_dot', {'ma_dot': dot.ma_dot})
    thieu = dict(sha)
    bo = sorted(thieu)[0]
    del thieu[bo]
    x = sb.cc('ls_cc_xoa_dot', {'ma_dot': dot.ma_dot, 'sha': thieu})
    k.kiem(not x.get('ok') and bo in (x.get('thieu') or []), 'xóa khi thiếu một bài: từ chối, báo đúng bài thiếu', x)
    sai = {**sha, bo: '0' * 64}
    x = sb.cc('ls_cc_xoa_dot', {'ma_dot': dot.ma_dot, 'sha': sai})
    k.kiem(not x.get('ok') and bo in (x.get('khac') or []), 'xóa khi một bài lệch sha: từ chối, báo đúng bài lệch', x)
    tt = sb.cc('ls_cc_tinh_trang', {})
    con = next((d for d in tt.get('dot') or [] if d.get('ma_dot') == dot.ma_dot), None)
    k.kiem(con is not None, 'sau hai lần bị từ chối, đợt vẫn còn trên mạng', tt)
    if (NGUON / 'xoa_tren_mang.py').exists():
        ma, ra = chay_py([NGUON / 'xoa_tren_mang.py', '--du_an', 'thu', '--chay-thu', '--du-lieu', goc, '--luu', luu], NGUON)
        k.kiem(ma == 0, 'xoa_tren_mang.py của L4: xóa xong (mã thoát 0)', ra[-400:])
    else:
        x = sb.cc('ls_cc_xoa_dot', {'ma_dot': dot.ma_dot, 'sha': sha})
        k.kiem(x.get('ok'), 'ls_cc_xoa_dot đủ sha: xóa', x)
    tt = sb.cc('ls_cc_tinh_trang', {})
    con = next((d for d in tt.get('dot') or [] if d.get('ma_dot') == dot.ma_dot), None)
    k.kiem(con is None or not any(v for kk, v in con.items() if kk.startswith('so_')), 'sau xóa: đợt không còn (hoặc mọi số đếm bằng 0)', con)
    x = sb.cc('ls_cc_keo_ve', {'ma_dot': dot.ma_dot, 'sau_id': 0, 'kem_phien': True})
    k.kiem(not (x.get('bai') or x.get('phien')), 'sau xóa: ls_cc_keo_ve không còn bài, phiên', {k2: len(v) if isinstance(v, list) else v for k2, v in x.items()})
    mc = MayChuMang(sb, dot.ma_dot, 'Y3')
    x = mc.goi('dang_nhap', {'ma': dot.ma['giam_thi']})
    k.kiem(not x.get('ok'), 'sau xóa: mã giám thị của đợt không đăng nhập được nữa', x)
    shutil.rmtree(c.get('tam') or goc.parent, ignore_errors=True)
    return k.xong()
