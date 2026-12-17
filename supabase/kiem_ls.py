"""Phép kiểm gói L1+L2 trên dự án thử: LK01–LK03, LK06, LK07 (đặc tả mục 10) và luồng chính Y3, Y6, giám thị, công cụ.

Gọi RPC trực tiếp: khóa công khai cho hàm thí sinh, giám thị; khóa bí mật cho ls_cc_*. Chỉ dữ liệu giả: đề 00/99, MSSV 9999xxxx;
mã đợt sinh ngẫu nhiên trong bộ nhớ, không in. Cuối cùng dọn bằng ls_kiem_xoa_het.
Dùng: python -X utf8 -B kiem_ls.py [--giu]   (--giu: không dọn, để xem dữ liệu)
"""
import base64
import hashlib
import json
import secrets
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, r'K:\CLB NGOẠI KHOA\XQ BỤNG 2026-2027\APP THI ONLINE\app-thi-xq2627\cong_cu_online')
from du_an import DuAn  # noqa: E402

DA = DuAn('thu')
DO = defaultdict(list)       # tên hàm → các lần đo (giây)
TRA_TS = []                  # mọi trả lời của hàm thí sinh, cho LK03
KQ = []
UA_SEB = 'Mozilla/5.0 Chrome/131 ThiNgoaiSEB/1'
UA_AI = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko; compatible; Google-Agent) Chrome/142.0 Safari/537.36'
HAM_TS = {'ls_chao', 'ls_vao', 'ls_mo_de', 'ls_luu', 'ls_nop', 'ls_kiem_nop', 'ls_tiep_tuc', 'ls_khoi_phuc', 'ls_kiem_gt'}


def goi(ten, d, khoa='cong_khai', ua=UA_SEB, them=None):
    bd = time.time()
    # Supabase từ chối khóa bí mật khi user agent giống trình duyệt: công cụ giữ UA của DuAn
    ma, _, kq = DA.rpc(ten, d, khoa=khoa, dau={'User-Agent': ua, **(them or {})} if khoa == 'cong_khai' else None)
    DO[ten].append(time.time() - bd)
    if ten in HAM_TS:
        TRA_TS.append((ten, json.dumps(kq, ensure_ascii=False)))
    return kq if ma == 200 else {'_http': ma, '_kq': kq}


def kiem(ten, dung, chi_tiet=''):
    KQ.append((ten, bool(dung)))
    print(('ĐẠT ' if dung else 'LỖI ') + ten + ('' if dung else f'  ← {chi_tiet}'), flush=True)


def chuan(ma):
    return ''.join(c for c in str(ma or '').upper() if c.isalnum())


def bam(muoi, ma):
    return hashlib.sha256((muoi + chuan(ma)).encode('utf-8')).hexdigest()


def ma_moi():
    s = ''.join(secrets.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(8))
    return f'{s[:4]}-{s[4:]}'


def py_nop(tep):
    """Đúng các dòng băm của PhongThi.nop (may_chu_thi.py)."""
    obj = json.loads(tep)
    goc = tep[tep.index('"noi_dung":') + len('"noi_dung":'):tep.rstrip().rindex('}')]
    h = hashlib.sha256(goc.encode('utf-8')).hexdigest()
    ma = f'{h[:4]}-{h[4:8]}-{h[8:12]}'.upper()
    return ma, h == obj.get('sha256') and ma == obj.get('ma_xac_thuc')


def tao_tep(nd, hong=False):
    """Như app: JSON.stringify(nd), sha256, khuôn {"dinh_dang","sha256","ma_xac_thuc","noi_dung"}."""
    chuoi = json.dumps(nd, ensure_ascii=False, separators=(',', ':'))
    h = hashlib.sha256(chuoi.encode('utf-8')).hexdigest()
    ma = f'{h[:4]}-{h[4:8]}-{h[8:12]}'.upper()
    if hong:
        h = '0' * 64
    return f'{{"dinh_dang":"thi_y3","sha256":"{h}","ma_xac_thuc":"{ma}","noi_dung":{chuoi}}}', h


def tb():
    return secrets.token_hex(8)


def ph():
    return secrets.token_hex(8)


# ---------------- dữ liệu giả ----------------
MUOI = secrets.token_hex(16)
MA = {'gt': ma_moi(), 'TN': ma_moi(), '00': {'A': ma_moi(), 'B': ma_moi()}, '99': {'A': ma_moi(), 'B': ma_moi()}}
TEN = {'99990001': 'Thí Sinh Một', '99990002': 'Thí Sinh Hai', '99990003': 'Thí Sinh Ba', '99990004': 'Thí Sinh Bốn', '99990005': 'Thí Sinh Năm'}
DAP_AN_GIA = 'DAPAN_KHONG_DUOC_LO_9z7'   # không bao giờ đưa lên; LK03 kiểm không xuất hiện
TIEN_TO = 'KIEM_L1_'
DE_Y3 = TIEN_TO + 'Y3_' + secrets.token_hex(3)
DE_Y3B = TIEN_TO + 'Y3B_' + secrets.token_hex(3)  # đợt Y3 thứ hai, cơ sở khác, thi song song
DE_Y6 = TIEN_TO + 'Y6_' + secrets.token_hex(3)
TEP_QUAN_TRI = Path(r'K:\THỰC TẬP LÂM SÀNG\claude_Y6\Ke_hoach_app_thi_chung\Quan_tri_MAT\ma_quan_tri_thu_MAT.txt')


def noi_dung(de, phan):
    return {'tieu_de': f'Đề thử {de} – Phần {phan}', 'cau': [{'so': 1, 'hoi': f'Câu hỏi giả {de}{phan} "có ngoặc" \\ và emoji 🩺'}],
            'bo_mon': '%%BO_MON%%'}


def goi_dua_len(md, dt, ds, de_bo, thay=False, them=None, co_so='BVAB'):
    ma_de = [{'de': s, 'phan': p, 'ma_bam': bam(MUOI, MA[s][p])} for s in de_bo for p in 'AB']
    if dt == 'Y3':
        ma_de.append({'de': 'TN', 'phan': 'TN', 'ma_bam': bam(MUOI, MA['TN'])})
    de = [{'de': s, 'phan': p, 'noi_dung': noi_dung(s, p),
           'ma_hoa': {'salt': 'c2FsdA==', 'iv': 'aXY=', 'ct': f'Y3Q{s}{p}'}, 'vo': json.dumps({'salt': 'eA==', 'iv': 'eQ==', 'ct': 'eg=='})}
          for s in de_bo for p in 'AB']
    th = {'1': de_bo, '2': de_bo, 'nhom': {s: 'Chạy thử' for s in de_bo}}
    tn_chon = [{'mssv': m, 'ids': [f't{i:02d}' for i in range(1, 11)]} for m in ds] + \
              [{'mssv': f'_du_phong_{k:02d}', 'ids': [f't{i:02d}' for i in range(k + 1, k + 11)]} for k in (1, 2)] if dt == 'Y3' else []
    d = {'dot': {'ma_dot': md, 'doi_tuong': dt, 'ten_dot': 'Kiểm thử L1', 'co_so': co_so, 'bo_mon': 'TỔ BỘ MÔN NGOẠI – THỬ', 'ngay_thi': '08/12/2026',
                 'ma_ky_thi': 'KIEM', 'de_chon': de_bo, 'chay_thu': True, 'an': True},
         'tinh_huong': th, 'da_thi': ['99'], 'cau_hinh': {'seb': 'bao', 'ua_seb': 'ThiNgoaiSEB', 'so_may': 45},
         'ma_gt_bam': bam(MUOI, MA['gt']), 'muoi': MUOI,
         'thi_sinh': [{'mssv': m, 'ho_ten': TEN[m], 'dot_so': 1, 'stt': i} for i, m in enumerate(ds, 1)],
         'ma_de': ma_de, 'de': de, 'tn_chon': tn_chon, 'thay': thay, **(them or {})}
    return goi('ls_cc_dua_len', d, khoa='bi_mat')


def nap_tn(md):
    cau = [{'id': f't{i:02d}', 'cau': {'id': f't{i:02d}', 'n': f'n{i % 4}', 'hoi': f'Câu thử {i}?', 'lc': [{'k': 'a1', 't': 'Một'}, {'k': 'b2', 't': 'Hai'}],
                                         'anh': 'thu' if i % 5 == 0 else None}} for i in range(1, 14)]
    anh = [{'ten': 'thu', 'du_lieu': {'src': 'data:image/jpeg;base64,AAAA', 'tg': 'Tổ bộ môn', 'gp': 'ảnh thử', 'nang': False, 'sua': ''}}]
    return goi('ls_cc_nap_tn', {'ma_dot': md, 'tn_cau': cau, 'tn_anh': anh}, khoa='bi_mat')


def trang_thai(m, th, de, gd, may='01', **them):
    t = {'bat_dau_A' if th != 'TN' else 'bat_dau_TN': int(time.time() * 1000)}
    t.update(them.pop('t', {}))
    return {'mssv': m, 'ho_ten': TEN.get(m, 'Người Ngoài'), 'th': th, 'de': de, 'ca': 1, 'may': may, 'giai_doan': gd, 't': t,
            'dem': {'roi': 0}, 'trinh_duyet': 'Chrome', 'tl': {'A': 'trả lời nháp'}, **them}


def main():
    giu = '--giu' in sys.argv
    print('Dọn trước:', goi('ls_kiem_xoa_het', {'tien_to': TIEN_TO}, khoa='bi_mat'))

    # ===== LK01: khóa công khai không đọc được bảng, không gọi được hàm công cụ =====
    bang = ['dot', 'ma_de', 'de', 'tn_cau', 'tn_anh', 'tn_chon', 'thi_sinh', 'ca', 'phien', 'hien_hanh', 'cho_b', 've', 'bai_nop', 'nhat_ky',
            'the_gt', 'ngoai_le', 'dem_sai', 'kiem_may']
    lot = []
    for b in bang:
        for dau in ({'Accept-Profile': 'ls'}, {}):
            ma, _, _ = DA.rest(b, dau=dau)
            if ma == 200:
                lot.append((b, dau))
    kiem('LK01 đọc thẳng 18 bảng ls (có, không Accept-Profile) đều bị từ chối', not lot, lot)
    cc = ['ls_cc_dua_len', 'ls_cc_nap_tn', 'ls_cc_keo_ve', 'ls_cc_xoa_dot', 'ls_cc_tinh_trang', 'ls_cc_dong_dot', 'ls_cc_kiem_may', 'ls_cc_mo_khoa',
          'ls_cc_tong_ket', 'ls_cc_khoa_dot', 'ls_kiem_xoa_het']
    lot = [h for h in cc if DA.rpc(h, {})[0] == 200]
    kiem('LK01 khóa công khai gọi ls_cc_*, ls_kiem_* bị từ chối', not lot, lot)
    ma, kq = DA.sql("""select coalesce(json_agg(p.proname order by p.proname), '[]') ten from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                        where n.nspname = 'public' and p.proname like 'ls\\_%' and has_function_privilege('anon', p.oid, 'execute')""")
    anon = set(kq[0]['ten'])
    cho = HAM_TS | {'ls_gt_dang_nhap', 'ls_gt_tinh_hinh', 'ls_gt_mo_ca', 'ls_gt_dong_ca', 'ls_gt_mo_B', 'ls_gt_tu_dong_B', 'ls_gt_doi_ma_phong', 'ls_kt_ghi',
                    'ls_gt_tong_ket', 'ls_gt_khoa_dot'}
    kiem('LK01 hàm ls_* anon gọi được đúng danh sách (thí sinh, giám thị, kiểm tra máy)', anon == cho, sorted(anon ^ cho))
    ma, kq = DA.sql("""select count(*) filter (where not c.relrowsecurity) khong_rls,
                              (select count(*) from pg_policies where schemaname = 'ls') chinh_sach,
                              (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                                where n.nspname = 'ls' and has_function_privilege('anon', p.oid, 'execute')) ham_ls_anon,
                              has_schema_privilege('anon', 'ls', 'usage') dung_luoc_do
                         from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'ls' and c.relkind = 'r'""")
    x = kq[0]
    kiem('LK01 RLS bật mọi bảng ls, không chính sách, anon không dùng được lược đồ ls', x['khong_rls'] == 0 and x['chinh_sach'] == 0 and not x['dung_luoc_do'], x)

    # ===== Đưa đợt giả lên =====
    ds3 = ['99990001', '99990002', '99990003']
    kq = goi_dua_len(DE_Y3, 'Y3', ds3, ['00', '99'])
    kiem('cc_dua_len Y3', kq.get('ok') and kq.get('so_thi_sinh') == 3 and kq.get('so_de') == 4 and kq.get('so_ma_de') == 5, kq)
    kq = nap_tn(DE_Y3)
    kiem('cc_nap_tn', kq.get('ok') and kq.get('so_cau') == 13 and kq.get('so_anh') == 1, kq)
    kq = goi_dua_len(DE_Y3, 'Y3', ds3, ['00', '99'])
    kiem('cc_dua_len lần hai không thay → da_co', kq.get('ok') is False and kq.get('da_co'), kq)
    kq = goi_dua_len(DE_Y6, 'Y6', ['99990004'], ['00'])
    kiem('cc_dua_len Y6', kq.get('ok'), kq)

    Y3 = {'doi_tuong': 'Y3', 'dot': DE_Y3}
    Y6 = {'doi_tuong': 'Y6', 'dot': DE_Y6}
    kq = goi('ls_chao', Y3)
    kiem('chao Y3: dot_thi đúng khối gan_dot', kq.get('may_chu_thi') and kq.get('mssv') is None and kq['dot_thi']['ma_dot'] == DE_Y3
         and kq['dot_thi'].get('tinh_huong') == {'1': ['00', '99'], '2': ['00', '99']} and 'ten_dot' not in kq['dot_thi'], kq)
    kq = goi('ls_chao', Y6)
    kiem('chao Y6: có ten_dot', kq['dot_thi'].get('ten_dot') == 'Kiểm thử L1' and kq['dot_thi']['tinh_huong'] == {'1': ['00'], '2': ['00']}, kq)

    # ===== Giám thị =====
    kq = goi('ls_gt_tinh_hinh', {**Y3, 'the': 'x' * 32})
    kiem('gt thẻ sai → can_dang_nhap', kq == {'ok': False, 'can_dang_nhap': True}, kq)
    kq = goi('ls_gt_dang_nhap', {**Y3, 'ma': 'SAI-MA00', 'thiet_bi': tb()})
    kiem('gt đăng nhập sai mã', kq == {'ok': False}, kq)
    kq = goi('ls_gt_dang_nhap', {**Y3, 'ma': MA['gt'].lower().replace('-', ' '), 'thiet_bi': tb()})
    kiem('gt đăng nhập đúng (chuẩn hóa mã như Python)', kq.get('ok') and len(kq.get('the', '')) == 32, kq)
    THE = {**Y3, 'the': kq.get('the')}
    th3 = goi('ls_gt_tinh_hinh', THE)
    khoa = {'ok', 'chay_thu', 'tu_dong_B', 'gio', 'dia_chi', 'hang', 'chua_vao', 'ds', 'ca', 'ds_de', 'da_thi', 'dot', 'ma_phong', 'seb_che_do', 'khoa_luc', 'chan_ai'}
    kiem('gt tinh_hinh Y3 đúng khuôn', set(th3) == khoa and th3['ds'] == {'tong': 3, 'dot': [[1, 3]]} and len(th3['chua_vao']) == 3
         and th3['chua_vao'][0] == {'mssv': '99990001', 'ho_ten': 'Thí Sinh Một', 'dot': 1, 'stt': 1} and th3['ds_de'] == ['00', '99'], th3)
    MP = th3['ma_phong']

    # ===== [17/12] Hai đợt Y3 mở song song (An Bình, NDGĐ thi cùng giờ) =====
    kq = goi_dua_len(DE_Y3B, 'Y3', ['99990001', '99990005'], ['00', '99'], them={'song_song': True}, co_so='BVNDGD')
    kiem('song song: MSSV có ở cả hai danh sách → từ chối, nêu MSSV, không tạo đợt', kq.get('ok') is False and '99990001' in kq.get('loi', '')
         and goi('ls_chao', {'doi_tuong': 'Y3', 'dot': DE_Y3B}).get('dot_thi') is None, kq)
    kq = goi_dua_len(DE_Y3B, 'Y3', ['99990005'], ['00', '99'], them={'song_song': True}, co_so='BVNDGD')
    kiem('song song: đưa đợt thứ hai ở cơ sở khác lên', kq.get('ok'), kq)
    nham = {**Y3, 'mssv': '99990005', 'thiet_bi': tb()}
    kq = goi('ls_vao', {**nham, 'ma_phong': MP})
    kiem('song song: vào nhầm nhóm (mã phòng đúng) → không nhận, chỉ sang đợt đúng', kq.get('ok') is False and (kq.get('doi_dot') or {}).get('ma_dot') == DE_Y3B
         and 'ma' not in kq, kq)
    kq = goi('ls_vao', {**nham, 'ma_phong': 'ZZZZ'})
    kiem('song song: mã phòng sai → không lộ MSSV thuộc đợt nào', kq.get('ok') is False and 'doi_dot' not in kq, kq)
    the_b = goi('ls_gt_dang_nhap', {'doi_tuong': 'Y3', 'dot': DE_Y3B, 'ma': MA['gt'], 'thiet_bi': tb()}).get('the')
    mp_b = goi('ls_gt_tinh_hinh', {'doi_tuong': 'Y3', 'dot': DE_Y3B, 'the': the_b}).get('ma_phong')
    kq = goi('ls_vao', {**nham, 'dot': DE_Y3B, 'ma_phong': mp_b})
    kiem('song song: vào đúng nhóm → nhận, chờ mở ca', kq.get('ok') and kq.get('ca') is None and 'doi_dot' not in kq, kq)
    # đợt KHÔNG ẩn: thử trong một giao dịch rồi hoàn tác, không ai thấy
    goi_sql = lambda md, cs, ss: "public.ls_cc_dua_len('" + json.dumps({  # noqa: E731
        'dot': {'ma_dot': md, 'doi_tuong': 'Y3', 'co_so': cs, 'bo_mon': 'THỬ ' + cs}, 'tinh_huong': {'1': ['00'], '2': ['00']}, 'ma_gt_bam': '0' * 64, 'muoi': 'x',
        'song_song': ss}, ensure_ascii=False) + "'::jsonb)"
    ma, kq = DA.sql(f"""do $$ declare r1 jsonb; r2 jsonb; r3 jsonb; r4 jsonb; r5 jsonb; begin
      r1 := {goi_sql(TIEN_TO + 'SS1', 'BVAB', True)}; r2 := {goi_sql(TIEN_TO + 'SS2', 'BVNDGD', True)};
      r3 := public.ls_chao('{{"doi_tuong":"Y3"}}'); r4 := {goi_sql(TIEN_TO + 'SS3', 'BVNDGD', True)}; r5 := {goi_sql(TIEN_TO + 'SS4', 'BVNDGD', False)};
      raise exception 'KQ:%', json_build_object('r1', r1, 'r2', r2, 'r3', r3, 'r4', r4, 'r5', r5);
    end $$""")
    t = kq.get('message', '') if isinstance(kq, dict) else str(kq)
    x = json.loads(t[t.index('KQ:') + 3:].split('\n')[0]) if 'KQ:' in t else {}
    hai = {TIEN_TO + 'SS1', TIEN_TO + 'SS2'}
    kiem('song song: hai đợt thật cùng mở, trang chào trả danh sách để chọn nhóm', x and x['r1'].get('ok') and x['r2'].get('ok') and x['r3'].get('may_chu_thi')
         and hai <= {o['ma_dot'] for o in x['r3'].get('nhieu_dot', [])}, x or t[:300])
    kiem('song song: đợt thứ ba cùng cơ sở, hoặc không gửi song_song → vẫn đòi khóa đợt cũ', x and [o['ma_dot'] for o in x['r4'].get('dot_khac', [])] == [TIEN_TO + 'SS2']
         and hai <= {o['ma_dot'] for o in x['r5'].get('dot_khac', [])}, x or t[:300])
    kiem('mã phòng 6 chữ số', isinstance(MP, str) and len(MP) == 6 and MP.isdigit())

    # ===== LK02 (phần 1): sai thứ tự trước khi có ca =====
    A1 = tb()
    kq = goi('ls_vao', {**Y3, 'mssv': '99990001', 'ma_phong': '000000' if MP != '000000' else '111111', 'thiet_bi': A1})
    kiem('LK02 vào với mã phòng sai: không ca, không mã', kq.get('ok') is False and 'ma' not in kq and 'Mã phòng' in kq.get('loi', ''), kq)
    kq = goi('ls_vao', {**Y3, 'mssv': '99990001', 'ma_phong': MP, 'thiet_bi': A1})
    kiem('LK02 vào khi chưa mở ca: ca null, không mã', kq == {'ok': True, 'ca': None}, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'A', 'ma': 'f' * 24, 'thiet_bi': A1})
    kiem('LK02 mở đề khi chưa có ca (vé bịa): không trả đề', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': 'TN', 'phan': 'TN', 'ma': 'f' * 24, 'mssv': '99990001', 'thiet_bi': A1})
    kiem('LK02 mở TN vé bịa: không trả đề', kq == {'ok': False}, kq)

    # mở ca
    kq = goi('ls_gt_mo_ca', {**THE, 'de1': '00', 'de2': '00'})
    kiem('gt mở ca hai đề trùng → lỗi', kq.get('loi') == 'Hai tình huống phải là hai đề khác nhau.', kq)
    kq = goi('ls_gt_mo_ca', {**THE, 'de1': '00', 'de2': '42'})
    kiem('gt mở ca đề ngoài bộ → lỗi', kq.get('loi') == 'Số đề không có trong bộ đề của đợt thi này.', kq)
    kq = goi('ls_gt_mo_ca', {**THE, 'de1': '99', 'de2': '00'})
    kiem('gt mở ca 1 (cảnh báo cùng nhóm)', kq == {'ok': True, 'canh': 'Lưu ý: hai đề cùng nhóm vấn đề (Chạy thử).'}, kq)
    kq = goi('ls_gt_mo_ca', {**THE, 'de1': '00', 'de2': '99', 'sua': True})
    kiem('gt sửa ca khi chưa ai vào tình huống', kq.get('ok'), kq)

    # ===== Luồng Y3: TN → TH1 → TH2 =====
    m = '99990001'
    kq = goi('ls_vao', {**Y3, 'mssv': m, 'ma_phong': 'sai', 'thiet_bi': A1})
    kiem('vào lại trên cùng thiết bị đã qua mã phòng: không hỏi lại mã', kq.get('ok') and kq.get('tiep') == 'TN', kq)
    kiem('vào: ca 1, đề {00, 99}, tiep TN, ma là vé 24 hex', kq.get('ca') == {'so': 1, 'de': {'1': '00', '2': '99'}} and len(kq.get('ma', '')) == 24, kq)
    ve_tn = kq['ma']
    kq = goi('ls_mo_de', {**Y3, 'de': 'TN', 'phan': 'TN', 'ma': ve_tn, 'mssv': m, 'thiet_bi': tb()})
    kiem('LK02 vé TN trên thiết bị khác: không trả đề', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': 'TN', 'phan': 'TN', 'ma': ve_tn, 'mssv': m, 'thiet_bi': A1})
    kiem('mở TN bằng vé: 10 câu đúng thứ tự, ảnh kèm', kq.get('ok') and [c['id'] for c in kq['noi_dung']['cau']] == [f't{i:02d}' for i in range(1, 11)]
         and set(kq['noi_dung']['anh']) == {'thu'}, kq)
    p_tn = ph()
    kq = goi('ls_luu', {**Y3, 'phien': p_tn, 'mang': 'lan', 'trang_thai': trang_thai(m, 'TN', 'TN', 'TN'), 'con_lai': 900, 'thiet_bi': A1})
    kiem('lưu TN', kq == {'ok': True}, kq)
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': p_tn, 'thiet_bi': A1})
    kiem('tiếp tục TN: vé TN cũ', kq == {'ok': True, 'ma': ve_tn}, kq)
    nd = {'dinh_dang': 'thi_y3', 'ho_ten': TEN[m], 'mssv': m, 'tinh_huong': 'TN', 'de': 'TN', 'ca': 1, 'tra_loi_TN': {'t01': 'a1'},
          'nhat_ky': [['x', 'chữ "ngoặc" \\ \u2028 tab\t']]}
    tep, h = tao_tep(nd)
    kq = goi('ls_nop', {**Y3, 'phien': p_tn, 'may': '01', 'tep': tep, 'pdf': base64.b64encode(b'%PDF-1.4 thu').decode(), 'thiet_bi': A1})
    ma_py, tv_py = py_nop(tep)
    kiem('nộp TN: mã, toàn vẹn khớp Python', kq == {'ok': True, 'ma': ma_py, 'toan_ven': tv_py} and tv_py, kq)
    kq = goi('ls_vao', {**Y3, 'mssv': m, 'ma_phong': MP, 'thiet_bi': A1})
    kiem('vào tiếp: tiep 1, vé A đề 00', kq.get('tiep') == '1' and len(kq.get('ma', '')) == 24, kq)
    ve_a = kq['ma']
    kq = goi('ls_gt_mo_ca', {**THE, 'de1': '99', 'de2': '00', 'sua': True})
    kiem('gt sửa ca sau khi đã có người vào tình huống → từ chối', kq.get('ok') is False and 'không sửa đề' in kq.get('loi', ''), kq)
    kq = goi('ls_mo_de', {**Y3, 'de': '99', 'phan': 'A', 'ma': ve_a, 'thiet_bi': A1})
    kiem('LK02 vé đề khác (vé 00 xin đề 99): không trả đề', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'B', 'ma': ve_a, 'thiet_bi': A1})
    kiem('LK02 vé A xin Phần B: không trả đề', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'A', 'ma': ve_a, 'thiet_bi': A1})
    kiem('mở A bằng vé: nội dung + du_phong B và A2 (đề TH2)', kq.get('ok') and kq['noi_dung'] == noi_dung('00', 'A')
         and kq['du_phong']['B']['ma_hoa']['ct'] == 'Y3Q00B' and kq['du_phong']['B']['vo'] == {'salt': 'eA==', 'iv': 'eQ==', 'ct': 'eg=='}
         and kq['du_phong']['A2']['de'] == '99', kq)
    p1 = ph()
    kq = goi('ls_luu', {**Y3, 'phien': p1, 'mang': 'lan', 'trang_thai': trang_thai(m, '1', '00', 'A'), 'con_lai': 1500, 'thiet_bi': A1})
    kiem('lưu TH1 Phần A', kq == {'ok': True}, kq)
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': p1, 'thiet_bi': A1})
    kiem('tiếp tục A: vé A', kq == {'ok': True, 'ma': ve_a}, kq)
    s = trang_thai(m, '1', '00', 'B')
    goi('ls_luu', {**Y3, 'phien': p1, 'trang_thai': s, 'con_lai': 1400, 'thiet_bi': A1})
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': p1, 'thiet_bi': A1})
    kiem('LK02 máy tự khai giai_doan B khi chưa nộp A: tiếp tục không cấp vé B', kq == {'ok': False}, kq)
    kq = goi('ls_luu', {**Y3, 'phien': p1, 'trang_thai': trang_thai(m, '1', '00', 'cho_B', t={'nop_A': 1}), 'con_lai': 0, 'thiet_bi': A1})
    kiem('LK02 chờ B mà thiếu hash_A: không nhả B', kq == {'ok': True}, kq)
    kq = goi('ls_luu', {**Y3, 'phien': p1, 'trang_thai': trang_thai(m, '1', '00', 'cho_B', t={'nop_A': 1}, hash_A='ab' * 32), 'con_lai': 0, 'thiet_bi': A1})
    kiem('nộp A (cho_B, hash_A): tự nhả B, ma_B là vé', kq.get('ok') and len(kq.get('ma_B', '')) == 24, kq)
    ve_b = kq.get('ma_B')
    kq = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'B', 'ma': ve_b, 'thiet_bi': A1})
    kiem('mở B bằng vé', kq.get('ok') and kq['noi_dung'] == noi_dung('00', 'B') and 'du_phong' not in kq, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'B', 'ma': MA['00']['B'], 'thiet_bi': A1})
    kiem('mở B bằng mã thật (giám thị gõ)', kq.get('ok'), kq)
    nd1 = {**nd, 'tinh_huong': '1', 'de': '00', 'tra_loi_A': {'cau_1': 'Bệnh nhân nữ 45 tuổi…'}, 'hash_A': 'ab' * 32}
    tep1, _ = tao_tep(nd1)
    kq = goi('ls_nop', {**Y3, 'phien': p1, 'may': '01', 'tep': tep1, 'pdf': '', 'thiet_bi': A1})
    kiem('nộp TH1', kq.get('ok') and kq.get('toan_ven'), kq)
    kq = goi('ls_vao', {**Y3, 'mssv': m, 'ma_phong': MP, 'thiet_bi': A1})
    kiem('vào tiếp: tiep 2, đề 99', kq.get('tiep') == '2' and kq['ca']['de']['2'] == '99', kq)
    nd2 = {**nd, 'tinh_huong': '2', 'de': '99'}
    tep2, _ = tao_tep(nd2)
    p2 = ph()
    kq = goi('ls_nop', {**Y3, 'phien': p2, 'may': '01', 'tep': tep2, 'thiet_bi': A1})
    kiem('LK06 nộp trước gói lưu đầu (Y3): nhận, có dòng trên bảng', kq.get('ok'), kq)
    th3 = goi('ls_gt_tinh_hinh', THE)
    hang = [r for r in th3['hang'] if r['mssv'] == m]
    kiem('bảng giám thị: 3 bài của thí sinh, đúng thứ tự TN,1,2, đã nộp', [r['th'] for r in hang] == ['TN', '1', '2']
         and all(r['giai_doan'] == 'da_nop' and r['ma'] for r in hang), hang)
    kq = goi('ls_vao', {**Y3, 'mssv': m, 'ma_phong': MP, 'thiet_bi': A1})
    kiem('vào sau khi nộp đủ: xong_het', kq == {'ok': True, 'xong_het': True}, kq)

    # ===== LK06: nộp lại, kiem_nop, _lan2, mã không khớp =====
    kq = goi('ls_nop', {**Y3, 'phien': p_tn, 'may': '01', 'tep': tep, 'pdf': '', 'thiet_bi': A1})
    kiem('LK06 nộp lại cùng bài: báo đã nhận, cùng mã', kq == {'ok': True, 'ma': ma_py, 'toan_ven': True}, kq)
    kq = goi('ls_kiem_nop', {**Y3, 'mssv': m, 'sha256': h, 'th': 'TN', 'thiet_bi': A1})
    kiem('LK06 kiem_nop bài đã nhận → da_nhan true', kq == {'ok': True, 'da_nhan': True}, kq)
    kq = goi('ls_kiem_nop', {**Y3, 'mssv': m, 'sha256': '1' * 64, 'thiet_bi': A1})
    kiem('LK06 kiem_nop sha khác → da_nhan false', kq == {'ok': True, 'da_nhan': False}, kq)
    tep_b, _ = tao_tep({**nd, 'tra_loi_TN': {'t01': 'b2'}})
    kq = goi('ls_nop', {**Y3, 'phien': p_tn, 'may': '01', 'tep': tep_b, 'pdf': '', 'thiet_bi': A1})
    tep_c, _ = tao_tep({**nd, 'tra_loi_TN': {'t02': 'b2'}}, hong=True)
    kq2 = goi('ls_nop', {**Y3, 'phien': ph(), 'may': '01', 'tep': tep_c, 'pdf': '', 'thiet_bi': A1})
    kiem('LK06 bài khác cùng tên → _lan2; sha sai → toan_ven false', kq.get('ok') and kq2.get('ok') and kq2['toan_ven'] is False, (kq, kq2))
    kq = goi('ls_nop', {**Y3, 'phien': ph(), 'tep': '{"noi_dung": hỏng', 'thiet_bi': A1})
    kiem('nộp tệp hỏng → tệp bài làm hỏng', kq == {'ok': False, 'loi': 'tệp bài làm hỏng'}, kq)

    # ===== Người ngoài phòng (không vé, không mã) không chiếm trước bài của thí sinh khác =====
    X = tb()
    kq = goi('ls_luu', {**Y3, 'phien': ph(), 'trang_thai': trang_thai('99990002', 'TN', 'TN', 'TN'), 'thiet_bi': X})
    tepx, _ = tao_tep({**nd, 'mssv': '99990002', 'ho_ten': TEN['99990002']})
    kq2 = goi('ls_nop', {**Y3, 'phien': ph(), 'tep': tepx, 'thiet_bi': X})
    kiem('LK07 máy không vé: không tạo được bài (lưu, nộp) cho MSSV khác', kq.get('ok') is False and kq2.get('ok') is False, (kq, kq2))

    # ===== LK07: khóa thiết bị, khôi phục =====
    m2 = '99990002'
    A2, B2 = tb(), tb()
    kq = goi('ls_vao', {**Y3, 'mssv': m2, 'ma_phong': MP, 'thiet_bi': A2})
    kiem('thí sinh 2 vào ca 1', kq.get('tiep') == 'TN', kq)
    pa = ph()
    goi('ls_luu', {**Y3, 'phien': pa, 'trang_thai': trang_thai(m2, 'TN', 'TN', 'TN', may='02'), 'con_lai': 900, 'thiet_bi': A2})
    pb = ph()
    kq = goi('ls_luu', {**Y3, 'phien': pb, 'trang_thai': trang_thai(m2, 'TN', 'TN', 'TN', may='07'), 'con_lai': 900, 'thiet_bi': B2})
    kiem('LK07 máy thứ hai cùng MSSV (phiên mới): bị chặn, thiet_bi_khac', kq == {'ok': False, 'thiet_bi_khac': True}, kq)
    kq = goi('ls_luu', {**Y3, 'phien': pa, 'trang_thai': trang_thai(m2, 'TN', 'TN', 'TN', may='07'), 'con_lai': 900, 'thiet_bi': B2})
    kiem('LK07 máy thứ hai dùng lại mã phiên của máy một: bị chặn', kq == {'ok': False, 'thiet_bi_khac': True}, kq)
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': pa, 'thiet_bi': B2})
    kiem('LK07 tiếp tục từ máy khác: không cấp vé', kq.get('ok') is False and 'ma' not in kq, kq)
    th3 = goi('ls_gt_tinh_hinh', THE)
    r2 = next(r for r in th3['hang'] if r['mssv'] == m2)
    kiem('LK07 bảng giám thị báo thiết bị khác gửi bài', 'thiết bị khác gửi bài 2 lần' in r2['canh_bao'], r2)
    kq = goi('ls_khoi_phuc', {**Y3, 'mssv': m2, 'ma_gt': 'SAI-SAI1', 'thiet_bi': B2})
    kiem('khôi phục sai mã giám thị', kq == {'ok': False, 'loi': 'Mã giám thị không đúng.'}, kq)
    kq = goi('ls_khoi_phuc', {**Y3, 'mssv': m2, 'ma_gt': MA['gt'], 'thiet_bi': B2})
    kiem('LK07 giám thị khôi phục sang máy mới: trả trạng thái + phiên mới', kq.get('ok') and kq['trang_thai']['mssv'] == m2 and len(kq['phien_moi']) == 16, kq)
    pm = kq['phien_moi']
    kq = goi('ls_luu', {**Y3, 'phien': pa, 'trang_thai': trang_thai(m2, 'TN', 'TN', 'TN', may='02'), 'con_lai': 800, 'thiet_bi': A2})
    kiem('LK07 máy cũ nhận chuyen_may', kq == {'ok': False, 'chuyen_may': True}, kq)
    kq = goi('ls_luu', {**Y3, 'phien': pm, 'trang_thai': trang_thai(m2, 'TN', 'TN', 'TN', may='07'), 'con_lai': 800, 'thiet_bi': B2})
    kiem('LK07 máy mới lưu được', kq == {'ok': True}, kq)
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': pm, 'thiet_bi': B2})
    kiem('LK07 máy mới tiếp tục: vé TN của máy mới', kq.get('ok') and len(kq['ma']) == 24, kq)
    kq = goi('ls_mo_de', {**Y3, 'de': 'TN', 'phan': 'TN', 'ma': kq.get('ma'), 'thiet_bi': B2})
    kiem('LK07 máy mới mở lại TN, cùng câu', kq.get('ok') and len(kq['noi_dung']['cau']) == 10, kq)
    kq = goi('ls_tiep_tuc', {**Y3, 'phien': pm, 'thiet_bi': A2})
    kiem('LK07 máy cũ không dùng được phiên mới', kq == {'ok': False, 'thiet_bi_khac': True}, kq)
    th3 = goi('ls_gt_tinh_hinh', THE)
    r2 = next(r for r in th3['hang'] if r['mssv'] == m2)
    kiem('bảng giám thị: đã đổi máy', 'đã đổi máy' in r2['canh_bao'], r2)

    # ===== Thí sinh ngoài danh sách, bộ TN dự phòng, đếm sai =====
    C = tb()
    kq = goi('ls_vao', {**Y3, 'mssv': '99990099', 'ma_phong': MP, 'thiet_bi': C})
    kq = goi('ls_mo_de', {**Y3, 'de': 'TN', 'phan': 'TN', 'ma': kq.get('ma'), 'thiet_bi': C})
    kiem('MSSV ngoài danh sách: nhận bộ dự phòng 01', kq.get('ok') and kq['noi_dung']['cau'][0]['id'] == 't02', kq)
    D = tb()
    for _ in range(15):
        goi('ls_kiem_gt', {**Y3, 'ma': 'SAI-0000', 'thiet_bi': D})
    kq = goi('ls_kiem_gt', {**Y3, 'ma': MA['gt'], 'thiet_bi': D})
    kiem('đếm sai: 15 lần sai trên một thiết bị → khóa 10 phút (kể cả mã đúng)', kq.get('loi', '').startswith('Sai mã nhiều lần'), kq)
    kq = goi('ls_kiem_gt', {**Y3, 'ma': MA['gt'], 'thiet_bi': tb()})
    kiem('kiem_gt đúng trên thiết bị khác', kq == {'ok': True}, kq)

    # ===== Giám thị: tự mở B, mo_B, đổi mã phòng, đóng ca =====
    kq = goi('ls_gt_tu_dong_B', {**THE, 'bat': False})
    m3, A3 = '99990003', tb()
    goi('ls_vao', {**Y3, 'mssv': m3, 'ma_phong': MP, 'thiet_bi': A3})
    goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'], 'thiet_bi': A3})
    p3 = ph()
    kq = goi('ls_luu', {**Y3, 'phien': p3, 'trang_thai': trang_thai(m3, '1', '00', 'cho_B', may='03', t={'nop_A': 1}, hash_A='cd' * 32), 'thiet_bi': A3})
    kiem('tắt tự mở B: không nhả B', kq == {'ok': True}, kq)
    goi('ls_gt_mo_B', {**THE, 'mssv': m3, 'th': '1'})
    kq = goi('ls_luu', {**Y3, 'phien': p3, 'trang_thai': trang_thai(m3, '1', '00', 'cho_B', may='03', t={'nop_A': 1}, hash_A='cd' * 32), 'thiet_bi': A3})
    kiem('giám thị mở B cho thí sinh: nhả B', len(kq.get('ma_B', '')) == 24, kq)
    goi('ls_gt_tu_dong_B', {**THE, 'bat': True})
    kq = goi('ls_gt_doi_ma_phong', THE)
    kiem('đổi mã phòng', kq.get('ok') and kq['ma_phong'] != MP and len(kq['ma_phong']) == 6, kq)
    kq = goi('ls_vao', {**Y3, 'mssv': m3, 'ma_phong': MP, 'thiet_bi': A3})
    kiem('đổi mã phòng: người đã vào (cùng thiết bị) vẫn vào tiếp', kq.get('ok'), kq)
    kq = goi('ls_vao', {**Y3, 'mssv': '99990098', 'ma_phong': MP, 'thiet_bi': tb()})
    kiem('đổi mã phòng: người mới dùng mã cũ bị chặn', kq.get('ok') is False, kq)
    kq = goi('ls_gt_dong_ca', THE)
    th3 = goi('ls_gt_tinh_hinh', THE)
    kiem('đóng ca; tinh_hinh ca so_sv', kq == {'ok': True} and th3['ca'][0]['mo'] is False and th3['ca'][0]['so_sv'] == 4, th3['ca'])

    # ===== Y6: gõ mã A trên phiếu =====
    m6, A6 = '99990004', tb()
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': 'SAI-0001', 'thiet_bi': A6})
    kiem('Y6 mã A sai', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'].lower(), 'thiet_bi': A6})
    kiem('Y6 mã A đúng: đề + du_phong B (không A2)', kq.get('ok') and 'B' in kq.get('du_phong', {}) and 'A2' not in kq['du_phong'], kq)
    p6 = ph()
    kq = goi('ls_luu', {**Y6, 'phien': p6, 'trang_thai': trang_thai(m6, '1', '00', 'cho_B', may='05', t={'nop_A': 1}, hash_A='ef' * 32), 'thiet_bi': A6})
    kiem('Y6 nộp A → nhả B (vé)', len(kq.get('ma_B', '')) == 24, kq)
    kq = goi('ls_luu', {**Y6, 'phien': ph(), 'trang_thai': trang_thai(m6, 'TN', 'TN', 'TN'), 'thiet_bi': A6})
    kiem('Y6 không có TN', kq.get('loi') == 'thiếu mã phiên, MSSV hoặc tình huống', kq)
    nd6 = {'mssv': m6, 'ho_ten': TEN[m6], 'tinh_huong': '1', 'de': '00'}
    tep6, h6 = tao_tep(nd6)
    kq = goi('ls_nop', {**Y6, 'phien': p6, 'tep': tep6, 'thiet_bi': A6})
    kiem('Y6 nộp', kq.get('ok') and kq['ma'] == py_nop(tep6)[0], kq)
    kq = goi('ls_kiem_nop', {**Y6, 'mssv': m6, 'th': '1', 'sha256': h6})
    kq2 = goi('ls_kiem_nop', {**Y6, 'mssv': m6, 'th': '2', 'sha256': h6})
    kiem('Y6 kiem_nop theo th', kq == {'ok': True, 'da_nhan': True} and kq2 == {'ok': True, 'da_nhan': False}, (kq, kq2))
    kq = goi('ls_gt_dang_nhap', {**Y6, 'ma': MA['gt']})
    th6 = goi('ls_gt_tinh_hinh', {**Y6, 'the': kq.get('the')})
    kiem('gt tinh_hinh Y6 đúng khuôn (chua_vao loai cho_th2, dot.so_de)', th6.get('ok') and 'ca' not in th6
         and th6['chua_vao'] == [{'mssv': m6, 'ho_ten': TEN[m6], 'dot': 1, 'stt': 1, 'thieu': ['2'], 'loai': 'cho_th2'}]
         and th6['dot']['so_de'] == 1, th6)
    THE6 = {**Y6, 'the': kq.get('the')}

    # ===== [18/12] Chặn trình duyệt AI tự động =====
    kq = goi('ls_chao', Y6, ua=UA_AI)
    kiem('AI: chao với user agent Google-Agent → báo chặn, không trả đợt', kq.get('may_chu_thi') and kq.get('ai') and kq.get('dot_thi') is None, kq)
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'], 'mssv': m6, 'th': '2', 'thiet_bi': A6}, ua=UA_AI)
    kiem('AI: mở đề bằng Google-Agent (mã đúng) → chặn, không trả đề', kq.get('ai') and 'noi_dung' not in kq, kq)
    kq = goi('ls_luu', {**Y6, 'phien': ph(), 'trang_thai': trang_thai(m6, '2', '00', 'A', may='05'), 'thiet_bi': A6}, them={'Signature-Agent': '"https://chatgpt.com"'})
    kiem('AI: lưu bài từ tác tử ký yêu cầu (signature-agent) → chặn', kq.get('ai'), kq)
    th6b = goi('ls_gt_tinh_hinh', THE6)
    kiem('AI: bảng giám thị thấy lần chặn (chan_ai, có lý do, không MSSV; hai lần liền nhau chỉ ghi một dòng)', len(th6b.get('chan_ai', [])) == 1
         and all('CHẶN TRÌNH DUYỆT AI' in c['dong'] and m6 not in c['dong'] for c in th6b['chan_ai']), th6b.get('chan_ai'))
    ma, kq = DA.sql("""do $$ declare r1 text; r2 text; r3 text; r4 text; r5 text := 'nhận'; begin
      begin insert into ls.chan_ai (mau, loai) values ('136.121.24.0-31', 'ip'); exception when others then r5 := 'từ chối'; end;
      perform set_config('request.headers', '{"user-agent":"Mozilla/5.0 Chrome","cf-connecting-ip":"136.121.27.5"}', true); r1 := ls.la_ai();
      perform set_config('request.headers', '{"user-agent":"Mozilla/5.0 Chrome","x-forwarded-for":"2001:4860:c::15, 1.1.1.1"}', true); r2 := ls.la_ai();
      perform set_config('request.headers', '{"user-agent":"Mozilla/5.0 Chrome","cf-connecting-ip":"113.185.81.75"}', true); r3 := ls.la_ai();
      perform set_config('request.headers', '{"user-agent":"Mozilla/5.0 Chrome","cf-connecting-ip":"khong-phai-ip"}', true); r4 := ls.la_ai();
      raise exception 'KQ:%', json_build_object('r1', r1, 'r2', r2, 'r3', r3, 'r4', r4, 'r5', r5);
    end $$""")
    t = kq.get('message', '') if isinstance(kq, dict) else str(kq)
    x = json.loads(t[t.index('KQ:') + 3:].split('\n')[0]) if 'KQ:' in t else {}
    kiem('AI: dải địa chỉ sai khuôn bị từ chối khi chèn', x.get('r5') == 'từ chối', x or t[:300])
    kiem('AI: IP trong dải Google (IPv4, IPv6) bị nhận; IP Việt Nam, IP hỏng thì không', x.get('r1') == 'IP 136.121.24.0/21'
         and x.get('r2') == 'IP 2001:4860:c::10/124' and x.get('r3') is None and x.get('r4') is None, x or t[:300])

    # ===== [16/12] Y6 không mở lại tình huống đã nộp =====
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'], 'mssv': m6, 'th': '1', 'thiet_bi': A6})
    kiem('Y6 đã nộp TH1: mở lại Phần A TH1 bị từ chối (da_nop, không trả đề)', kq.get('ok') is False and kq.get('da_nop')
         and 'đã nộp Tình huống 1' in kq.get('loi', '') and 'noi_dung' not in kq, kq)
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': 'SAI-0002', 'mssv': m6, 'th': '1', 'thiet_bi': A6})
    kiem('Y6 mã sai + MSSV đã nộp: chỉ báo sai mã (không lộ ai đã nộp)', kq == {'ok': False}, kq)
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'], 'mssv': m6, 'th': '2', 'thiet_bi': A6})
    kiem('Y6 TH2 chưa nộp: mở Phần A được', kq.get('ok') and 'noi_dung' in kq, kq)
    p62 = ph()
    goi('ls_luu', {**Y6, 'phien': p62, 'trang_thai': trang_thai(m6, '2', '00', 'A', may='05'), 'con_lai': 1200, 'thiet_bi': A6})

    # ===== [16/12] Kiểm bài cuối buổi =====
    tk = goi('ls_gt_tong_ket', THE6)
    r6 = next((r for r in tk.get('hang', []) if r['mssv'] == m6), {})
    kiem('tong_ket Y6: phần 1, 2; TH1 đã nộp (giờ, mã, 1 lần), TH2 đang làm Phần A', tk.get('ok') and tk['phan'] == ['1', '2'] and tk['khoa_luc'] is None
         and r6.get('ho_ten') == TEN[m6] and r6['stt'] == 1 and r6['phan']['1'].get('so_lan') == 1 and len(r6['phan']['1'].get('ma', '')) == 14
         and r6['phan']['2'].get('dang') == 'A', tk)
    kq = goi('ls_gt_tong_ket', {**Y6, 'the': 'x' * 32})
    kiem('tong_ket thẻ sai → can_dang_nhap', kq == {'ok': False, 'can_dang_nhap': True}, kq)

    # ===== [16/12] Khóa đợt =====
    kq = goi('ls_gt_khoa_dot', THE6)
    kiem('giám thị khóa đợt Y6', kq.get('ok') and len(kq.get('khoa_luc') or '') == 8, kq)
    kq = goi('ls_chao', Y6)
    kiem('đợt đã khóa: chao báo kết thúc (không trả đợt)', kq.get('may_chu_thi') and kq.get('da_khoa') and kq.get('dot_thi') is None, kq)
    kq = goi('ls_mo_de', {**Y6, 'de': '00', 'phan': 'B', 'ma': MA['00']['B'], 'thiet_bi': A6})
    kiem('đợt đã khóa: không trả đề', kq.get('da_khoa') and 'noi_dung' not in kq, kq)
    kq = goi('ls_luu', {**Y6, 'phien': p62, 'trang_thai': trang_thai(m6, '2', '00', 'A', may='05'), 'con_lai': 1100, 'thiet_bi': A6})
    kiem('đợt đã khóa: không lưu (da_khoa)', kq.get('ok') is False and kq.get('da_khoa'), kq)
    tep62, _ = tao_tep({**nd6, 'tinh_huong': '2'})
    kq = goi('ls_nop', {**Y6, 'phien': p62, 'tep': tep62, 'thiet_bi': A6})
    kiem('đợt đã khóa: không nộp (da_khoa)', kq.get('ok') is False and kq.get('da_khoa'), kq)
    kq = goi('ls_tiep_tuc', {**Y6, 'phien': p62, 'thiet_bi': A6})
    kiem('đợt đã khóa: không tiếp tục', kq.get('da_khoa') and 'ma' not in kq, kq)
    kq = goi('ls_kiem_nop', {**Y6, 'mssv': m6, 'th': '1', 'sha256': h6})
    kiem('đợt đã khóa: kiem_nop vẫn trả lời bài đã nhận', kq == {'ok': True, 'da_nhan': True}, kq)
    kq = goi('ls_gt_dang_nhap', {**Y6, 'ma': MA['gt']})
    kq2 = goi('ls_gt_tinh_hinh', {**Y6, 'the': kq.get('the')})
    kq3 = goi('ls_gt_tong_ket', {**Y6, 'the': kq.get('the')})
    kiem('đợt đã khóa: giám thị vẫn đăng nhập, xem tình hình, kiểm bài (khoa_luc)', kq.get('ok') and kq2.get('khoa_luc') and kq3.get('khoa_luc')
         and len(kq3['hang']) == 1, (kq, kq2.get('khoa_luc'), kq3.get('khoa_luc')))
    tt = goi('ls_cc_tinh_trang', {}, khoa='bi_mat')
    x6 = next((x for x in tt.get('dot', []) if x['ma_dot'] == DE_Y6), {})
    kiem('cc_tinh_trang: đợt đã khóa có khoa_luc, mo false', x6.get('khoa_luc') and x6.get('mo') is False, x6)

    # ===== [16/12] Chỉ quản trị xóa đợt thật, mở khóa =====
    MA_QT = TEP_QUAN_TRI.read_text('utf-8').strip()
    kq = goi('ls_cc_mo_khoa', {'ma_dot': DE_Y6, 'ma_quan_tri': 'SAI-SAI'}, khoa='bi_mat')
    kiem('mở khóa sai mã quản trị → từ chối', kq.get('ok') is False and kq.get('can_quan_tri'), kq)
    kq = goi('ls_cc_mo_khoa', {'ma_dot': DE_Y6, 'ma_quan_tri': MA_QT}, khoa='bi_mat')
    kq2 = goi('ls_luu', {**Y6, 'phien': p62, 'trang_thai': trang_thai(m6, '2', '00', 'A', may='05'), 'con_lai': 1000, 'thiet_bi': A6})
    kiem('quản trị mở khóa: lưu lại được (đợt ẩn giữ mo)', kq.get('ok') and kq2 == {'ok': True}, (kq, kq2))
    goi('ls_gt_khoa_dot', THE6)
    bai6, sau = [], 0
    while True:
        kq = goi('ls_cc_keo_ve', {'ma_dot': DE_Y6, 'sau_id': sau}, khoa='bi_mat')
        bai6 += kq['bai']
        sau = kq['sau_id']
        if not kq['con_bai']:
            break
    sha6 = {f"{b['thu_muc']}/{b['ten']}": hashlib.sha256(b['tep'].encode('utf-8')).hexdigest() for b in bai6}
    DA.sql(f"update ls.dot set an = false where ma_dot = '{DE_Y6}' and khoa_luc is not null")  # giả đợt thật (đã khóa, không mở)
    try:
        kq = goi('ls_cc_xoa_dot', {'ma_dot': DE_Y6, 'sha': sha6}, khoa='bi_mat')
        kq2 = goi('ls_cc_xoa_dot', {'ma_dot': DE_Y6, 'sha': sha6, 'ma_quan_tri': 'SAI-SAI'}, khoa='bi_mat')
        kq3 = goi('ls_kiem_xoa_het', {'tien_to': DE_Y6}, khoa='bi_mat')
        kiem('đợt thật: không mã / sai mã quản trị → không xóa; dọn theo tiền tố không xóa đợt thật', kq.get('can_quan_tri') and kq2.get('can_quan_tri')
             and kq3.get('so_dot') == 0, (kq, kq2, kq3))
        kq = goi('ls_kiem_xoa_het', {}, khoa='bi_mat')
        kiem('xóa hết lược đồ không mã quản trị → từ chối', kq.get('ok') is False and kq.get('can_quan_tri'), kq)
        kq = goi('ls_cc_xoa_dot', {'ma_dot': DE_Y6, 'sha': sha6, 'ma_quan_tri': MA_QT}, khoa='bi_mat')
        kiem('đợt thật: đúng mã quản trị + đủ bài → xóa', kq.get('ok') and kq['so_bai'] == len(sha6) == 1, kq)
    finally:
        DA.sql(f"update ls.dot set an = true where ma_dot = '{DE_Y6}'")

    # ===== Thân lớn (bài + PDF base64) =====
    for kb in (300, 900):
        ndl = {**nd1, 'tinh_huong': '2', 'de': '99', 'mssv': m, 'tra_loi_B': {'cau_5': 'Chữ dài có dấu. ' * (kb * 60)}}
        tepl, _ = tao_tep(ndl)
        pdf = base64.b64encode(secrets.token_bytes(75_000)).decode()
        bd = time.time()
        kq = goi('ls_nop', {**Y3, 'phien': ph(), 'tep': tepl, 'pdf': pdf, 'thiet_bi': A1})
        kiem(f'thân yêu cầu ~{(len(tepl.encode()) + len(pdf)) // 1024} KB nộp được ({time.time() - bd:.1f} giây)', kq.get('ok'), str(kq)[:200])

    # ===== Kéo về: từng byte; xóa đợt =====
    tat_ca, sau = [], 0
    while True:
        kq = goi('ls_cc_keo_ve', {'ma_dot': DE_Y3, 'sau_id': sau, 'kem_phien': sau == 0}, khoa='bi_mat')
        tat_ca += kq['bai']
        if sau == 0:
            dau = kq
        sau = kq['sau_id']
        if not kq['con_bai']:
            break
    theo = {f"{b['thu_muc']}/{b['ten']}": b for b in tat_ca}
    kiem('keo_ve: tên tệp, thư mục như Python', {'Dot1/BaiLam_99990001_TN', 'Dot1/BaiLam_99990001_TN_lan2', 'Dot1/BaiLam_99990001_TN_lan3',
                                                 'Dot1/BaiLam_99990001_TH1_De00', 'Dot1/BaiLam_99990001_TH2_De99'} <= set(theo), sorted(theo))
    kiem('keo_ve: tệp giữ nguyên từng byte, PDF giữ nguyên', theo['Dot1/BaiLam_99990001_TN']['tep'] == tep
         and base64.b64decode(theo['Dot1/BaiLam_99990001_TN']['pdf']) == b'%PDF-1.4 thu', '')
    kiem('keo_ve: kèm phiên, hiện hành, ca, ca_cua, tn_chon, nhật ký', all(k in dau for k in ('phien', 'hien_hanh', 'ca', 'ca_cua', 'tn_chon'))
         and dau['ca_cua'].get('99990099') == 1 and any('NỘP TRẮC NGHIỆM' in n['dong'] for n in dau['nhat_ky']), list(dau))
    kq = goi('ls_cc_keo_ve', {'ma_dot': DE_Y3, 'sau_id': 10 ** 12, 'kem_phien': True, 'sau_luc': dau['luc'] + 120}, khoa='bi_mat')
    kiem('keo_ve sau_luc: không trả lại phiên chưa đổi; bài, nhật ký hết trang', kq.get('phien') == [] and kq['bai'] == [] and kq['con_bai'] is False
         and len(dau['phien']) > 0, (len(kq.get('phien') or []), len(dau['phien'])))
    sha = {k: hashlib.sha256(b['tep'].encode('utf-8')).hexdigest() for k, b in theo.items()}
    thieu1 = dict(list(sha.items())[1:])
    kq = goi('ls_cc_xoa_dot', {'ma_dot': DE_Y3, 'sha': thieu1}, khoa='bi_mat')
    kiem('xoa_dot thiếu một bài → từ chối, không xóa', kq.get('ok') is False and len(kq.get('thieu', [])) == 1, kq)

    # ===== [16/12] Y3 đợt đã khóa: không vào =====
    goi('ls_gt_khoa_dot', THE)
    kq = goi('ls_vao', {**Y3, 'mssv': '99990001', 'ma_phong': MP, 'thiet_bi': A1})
    kiem('Y3 đợt đã khóa: không vào', kq.get('ok') is False and kq.get('da_khoa'), kq)
    goi('ls_cc_mo_khoa', {'ma_dot': DE_Y3, 'ma_quan_tri': TEP_QUAN_TRI.read_text('utf-8').strip()}, khoa='bi_mat')

    # ===== LK02 (phần cuối): đợt đã đóng =====
    goi('ls_cc_dong_dot', {'ma_dot': DE_Y3}, khoa='bi_mat')
    kq = goi('ls_vao', {**Y3, 'mssv': '99990001', 'ma_phong': MP, 'thiet_bi': A1})
    kq2 = goi('ls_mo_de', {**Y3, 'de': '00', 'phan': 'A', 'ma': ve_a, 'thiet_bi': A1})
    kq3 = goi('ls_mo_de', {**Y3, 'dot': DE_Y3, 'de': '00', 'phan': 'A', 'ma': MA['00']['A'], 'thiet_bi': A1})
    kiem('LK02 đợt đã đóng: không vào, không trả đề (vé hay mã thật)', kq.get('ok') is False and kq2.get('ok') is False and kq3.get('ok') is False
         and 'noi_dung' not in kq2 and 'noi_dung' not in kq3, (kq, kq2, kq3))

    kq = goi('ls_cc_xoa_dot', {'ma_dot': DE_Y3, 'sha': sha}, khoa='bi_mat')
    kiem('xoa_dot đủ → xóa hết dữ liệu đợt', kq.get('ok') and kq['so_bai'] == len(sha), kq)
    ma, kq = DA.sql(f"select (select count(*) from ls.bai_nop where ma_dot = '{DE_Y3}') + (select count(*) from ls.phien where ma_dot = '{DE_Y3}') n")
    kiem('sau xóa: đếm bằng 0', kq[0]['n'] == 0, kq)

    # ===== LK03: trả lời của hàm thí sinh không có mã thật, tên người khác, đáp án =====
    cam = [MA['gt'], MA['TN']] + [MA[s][p] for s in ('00', '99') for p in 'AB']
    cam += [chuan(x) for x in cam] + [DAP_AN_GIA, MUOI]
    lo = [(ten, c) for ten, t in TRA_TS for c in cam if c in t or c.lower() in t.lower()]
    kiem(f'LK03 {len(TRA_TS)} trả lời của hàm thí sinh: không có mã thật, muối, đáp án', not lo, [x[0] for x in lo])
    lo = []
    for ten, t in TRA_TS:
        co = [n for n in TEN.values() if n in t]
        if ten != 'ls_khoi_phuc' and co:
            lo.append((ten, co))
        if ten == 'ls_khoi_phuc' and len(co) > 1:
            lo.append((ten, co))
    kiem('LK03 không trả họ tên thí sinh (khôi phục chỉ có tên của chính thí sinh đó)', not lo, lo)
    loi = [t for ten, t in TRA_TS if 'lỗi máy chủ' in t]
    kiem('không lần nào trả lỗi máy chủ', not loi, loi[:3])

    # ===== Đo thời gian =====
    print('\nThời gian gọi (giây, từ máy này):')
    for ten in sorted(DO):
        x = DO[ten]
        print(f'  {ten:24s} n={len(x):3d}  tb={sum(x) / len(x):.2f}  max={max(x):.2f}')
    if not giu:
        print('Dọn:', goi('ls_kiem_xoa_het', {'tien_to': TIEN_TO}, khoa='bi_mat'))
    dat = sum(1 for _, d in KQ if d)
    print(f'\nKẾT QUẢ: {dat}/{len(KQ)} đạt')
    return 0 if dat == len(KQ) else 1


if __name__ == '__main__':
    sys.exit(main())
