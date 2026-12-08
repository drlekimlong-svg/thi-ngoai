"""LK01, LK02, LK03, LK06, LK07, LK09 (phần tự động): gọi thẳng hàm trên xq2627-thu, đợt giả, MSSV 9999xxxx."""
import base64
import hashlib
import json
import re
import secrets
import tempfile
import time

from chung import APP, KHO, UA_CHROME, DotGia, KetQua, MayChuMang, Supabase, ThiSinh, bam, chuan, doc, keo_ve, pdf_gia

SQL = KHO / 'supabase'


def _sql():
    return '\n'.join(p.read_text('utf-8') for p in sorted(SQL.glob('ls_*.sql')))


def dot_mo(sb, doi_tuong='Y3', so_ts=6, ca=True, **kw):
    """Đợt giả đã đưa lên, giám thị đăng nhập, (Y3) mở ca 00 + 99. Trả (dot, mc giám thị, mã phòng)."""
    dot = DotGia(doi_tuong, so_ts, **kw).dua_len(sb)
    mc = MayChuMang(sb, dot.ma_dot, doi_tuong)
    ma_phong = dot.ma_phong(mc)
    if doi_tuong == 'Y3' and ca:
        mc.goi('mo_ca', {'de1': dot.de[0], 'de2': dot.de[-1]})
    return dot, mc, ma_phong


def thi_sinh(sb, dot, ma_phong, i=0, mssv=None, so_luu=1):
    m, t, _ = dot.ts[i] if mssv is None else (mssv, dot.ho_ten.get(mssv, 'Ngoài Danh Sách Giả'), 0)
    return ThiSinh(MayChuMang(sb, dot.ma_dot, dot.doi_tuong), dot, m, t, f'{i + 1:02d}', ma_phong=ma_phong, nghi=0, so_luu=so_luu)


def mo_tn(ts):
    """Vào, mở trắc nghiệm, dựng trạng thái như app (chưa lưu lần nào)."""
    x = ts.vao()
    nd = ts.goi('mo_de', {'de': 'TN', 'phan': 'TN', 'ma': x.get('ma'), 'mssv': ts.mssv})
    ts.S = ts.moi('TN', 'TN', 'TN', x['ca']['so'], x['ca']['de'])
    cau = nd['noi_dung']['cau']
    ts.S['tn'] = {'ids': [c['id'] for c in cau], 'lc': {c['id']: [l['k'] for l in c['lc']] for c in cau}}
    return ts


def khong_de(x):
    return not x.get('ok') and 'noi_dung' not in x


def hang(mc, mssv, th):
    return next((h for h in (mc.goi('tinh_hinh').get('hang') or []) if h.get('mssv') == mssv and str(h.get('th')) == th), {})


# ------------------------------------------------------------------ LK01
def lk01(sb, dang_ky):
    k = KetQua('LK01', 'Khóa công khai: không đọc được bảng ls.*, không gọi được ls_cc_*, ls_kiem_*, hàm nội bộ ls.*')
    sql = _sql()
    bang = sorted(set(re.findall(r'create table if not exists ls\.(\w+)', sql)))
    kiem = ' '.join(p.read_text('utf-8') for p in sorted(SQL.glob('ls_19*.sql')))  # hàm chỉ có ở dự án thử (ls_kiem_xoa_het…)
    ham_an = sorted(set(re.findall(r'function public\.(ls_cc_\w+)', sql)) | set(re.findall(r'function public\.(ls_\w+)', kiem)))
    ham_ls = sorted(set(re.findall(r'function ls\.(\w+)', sql)))
    k.so_lieu.update(so_bang=len(bang), so_ham_cc_kiem=len(ham_an), so_ham_noi_bo=len(ham_ls))
    k.kiem(bang and ham_an, 'đọc được danh sách bảng, hàm từ supabase/ls_*.sql', {'bang': len(bang), 'ham': len(ham_an)})
    for t in bang:
        for dau in ({}, {'Accept-Profile': 'ls'}):
            ma, chu = sb.tho('GET', f'/rest/v1/{t}?select=*&limit=1', dau=dau)
            k.kiem(not 200 <= ma < 300, f'đọc ls.{t} {"(Accept-Profile: ls)" if dau else "(không profile)"} bị từ chối', f'HTTP {ma}: {chu[:150]}')
        for pt, duong in (('POST', f'/rest/v1/{t}'), ('PATCH', f'/rest/v1/{t}?ma_dot=eq.x'), ('DELETE', f'/rest/v1/{t}?ma_dot=eq.x')):
            ma, chu = sb.tho(pt, duong, {} if pt != 'DELETE' else None, dau={'Content-Profile': 'ls', 'Prefer': 'return=minimal'})
            k.kiem(not 200 <= ma < 300, f'{pt} ls.{t} bị từ chối', f'HTTP {ma}: {chu[:150]}')
    for f in ham_an:
        ma, chu = sb.tho('POST', f'/rest/v1/rpc/{f}', {'d': {}})
        k.kiem(not 200 <= ma < 300, f'gọi {f} bằng khóa công khai bị từ chối', f'HTTP {ma}: {chu[:150]}')
    for f in ham_ls:
        ma, chu = sb.tho('POST', f'/rest/v1/rpc/{f}', {}, dau={'Content-Profile': 'ls'})
        k.kiem(not 200 <= ma < 300, f'gọi ls.{f} (Content-Profile: ls) bị từ chối', f'HTTP {ma}: {chu[:150]}')
    ma, chu = sb.tho('GET', '/rest/v1/', dau={'Accept': 'application/openapi+json'})
    if 200 <= ma < 300:
        lo = [f for f in ham_an if f in chu]
        k.kiem(not lo, 'tài liệu OpenAPI (khóa công khai) không liệt kê ls_cc_*, ls_kiem_*', lo)
    return k.xong()


# ------------------------------------------------------------------ LK02
def lk02(sb, dang_ky):
    k = KetQua('LK02', 'Gọi sai thứ tự không trả đề')
    dot = DotGia('Y3', 6).dua_len(sb)
    dang_ky.append(dot)
    gt = MayChuMang(sb, dot.ma_dot, 'Y3')
    ma_phong = dot.ma_phong(gt)
    k.kiem(re.fullmatch(r'\d{6}', ma_phong or ''), 'tinh_hinh của giám thị có mã phòng 6 chữ số', {'co': bool(ma_phong)})
    a, b = thi_sinh(sb, dot, ma_phong, 0), thi_sinh(sb, dot, ma_phong, 1)
    # thiếu thẻ giám thị
    tran = MayChuMang(sb, dot.ma_dot, 'Y3')
    x = tran.goi('tinh_hinh')
    k.kiem(not x.get('ok') and x.get('can_dang_nhap'), 'bảng giám thị không có thẻ: can_dang_nhap', x)
    x = tran.goi('mo_ca', {'de1': '00', 'de2': '99'})
    k.kiem(not x.get('ok'), 'mở ca không có thẻ bị từ chối', x)
    x = tran.goi('dang_nhap', {'ma': 'ABCD-EFGH'})
    k.kiem(not x.get('ok') and not x.get('the'), 'đăng nhập giám thị sai mã bị từ chối', x)
    # mã phòng sai
    sai = f'{(int(ma_phong or 0) + 1) % 1000000:06d}'
    x = a.goi('vao', {'mssv': a.mssv, 'ma_phong': sai})
    k.kiem(not x.get('ok') and 'ma' not in x, 'vào với mã phòng sai: từ chối, không có vé', x)
    # chưa có ca
    x = a.vao()
    k.kiem(x.get('ok') and x.get('ca') is None and 'ma' not in x, 'vào khi chưa mở ca: ca null, không vé', x)
    for phan, de in (('A', '00'), ('B', '00'), ('TN', 'TN')):
        x = a.goi('mo_de', {'de': de, 'phan': phan, 'ma': secrets.token_hex(12), 'mssv': a.mssv})
        k.kiem(khong_de(x), f'mở {phan} bằng vé bịa khi chưa có ca: không đề', x)
    # mở ca, lấy vé TN
    x = gt.goi('mo_ca', {'de1': '00', 'de2': '99'})
    k.kiem(x.get('ok'), 'giám thị mở ca 00 + 99', x)
    x = gt.goi('mo_ca', {'de1': '00', 'de2': '00'})
    k.kiem(not x.get('ok'), 'mở ca hai đề trùng nhau bị từ chối', x)
    x = gt.goi('mo_ca', {'de1': '00', 'de2': '77'})
    k.kiem(not x.get('ok'), 'mở ca đề ngoài bộ đề bị từ chối', x)
    va = a.vao()
    ve_tn = va.get('ma')
    k.kiem(va.get('ok') and va.get('tiep') == 'TN' and re.fullmatch(r'[0-9a-f]{24}', ve_tn or ''), 'vào sau khi mở ca: TN, vé 24 hex', va)
    k.kiem(chuan(ve_tn) not in {chuan(dot.ma['trac_nghiem']), chuan(dot.ma['giam_thi'])}, 'vé không phải mã thật của đợt')
    x = b.goi('mo_de', {'de': 'TN', 'phan': 'TN', 'ma': ve_tn, 'mssv': a.mssv})
    k.kiem(khong_de(x), 'vé TN của máy A dùng trên máy B (cùng MSSV A): không đề', x)
    x = b.goi('mo_de', {'de': 'TN', 'phan': 'TN', 'ma': ve_tn, 'mssv': b.mssv})
    k.kiem(khong_de(x), 'vé TN của máy A dùng trên máy B (MSSV B): không đề', x)
    x = a.goi('mo_de', {'de': '00', 'phan': 'A', 'ma': ve_tn, 'mssv': a.mssv})
    k.kiem(khong_de(x), 'vé TN dùng mở Phần A: không đề', x)
    # làm TN rồi lấy vé A của tình huống 1
    a.lam_tn(va)
    va = a.vao()
    ve_a = va.get('ma')
    de1 = (va.get('ca') or {}).get('de', {}).get('1')
    khac = '99' if de1 == '00' else '00'
    k.kiem(va.get('tiep') == '1' and ve_a, 'nộp TN xong, vào lại: tình huống 1, có vé A', va)
    x = a.goi('mo_de', {'de': khac, 'phan': 'A', 'ma': ve_a, 'mssv': a.mssv})
    k.kiem(khong_de(x), 'vé A đề của ca dùng cho đề khác: không đề', x)
    x = a.goi('mo_de', {'de': de1, 'phan': 'B', 'ma': ve_a, 'mssv': a.mssv})
    k.kiem(khong_de(x), 'vé A dùng mở Phần B (B trước khi nộp A): không đề', x)
    x = a.goi('mo_de', {'de': de1, 'phan': 'A', 'ma': ve_a, 'mssv': a.mssv})
    k.kiem(x.get('ok') and x.get('noi_dung'), 'vé A đúng máy, đúng đề: có Phần A', x)
    k.kiem(isinstance(x.get('du_phong'), dict) and 'B' in x.get('du_phong', {}), 'mở A trả kèm du_phong.B (mục 4.9)', {'du_phong': bool(x.get('du_phong'))})
    a.S = a.moi('1', de1, 'A', va['ca']['so'], va['ca']['de'])
    a.go('A', 0)
    x = a.luu()
    k.kiem(x.get('ok') and not x.get('ma_B'), 'lưu Phần A: không có vé B', x)
    x = b.goi('tiep_tuc', {'phien': a.S['phien']})
    k.kiem(not x.get('ok') and 'ma' not in x, 'tiếp tục phiên của A từ máy B: từ chối', x)
    x = a.goi('tiep_tuc', {'phien': a.S['phien']})
    k.kiem(x.get('ok') and x.get('ma'), 'tiếp tục đúng máy (đang làm A): có vé A', x)
    a.S['giai_doan'] = 'cho_B'
    x = a.luu()
    k.kiem(not x.get('ma_B'), 'cho_B mà chưa có nop_A, hash_A: không có vé B', x)
    gt.goi('tu_dong_B', {'bat': False})
    a.S['t']['nop_A'] = a.S['t']['bat_dau_A'] + 1000
    a.S['hash_A'] = hashlib.sha256(json.dumps(a.S['tl']['A']).encode()).hexdigest()
    x = a.luu()
    k.kiem(not x.get('ma_B'), 'tắt tự mở B: nộp A xong chưa có vé B', x)
    gt.goi('mo_B', {'mssv': a.mssv, 'th': '1'})
    x = a.luu()
    k.kiem(x.get('ma_B') and x.get('ma_B') != ve_a, 'giám thị mở B cho thí sinh: có vé B', x)
    gt.goi('tu_dong_B', {'bat': True})
    # mã thật sai nhiều lần (đếm theo thiết bị)
    c = thi_sinh(sb, dot, ma_phong, 2)
    cuoi = None
    for _ in range(16):
        cuoi = c.goi('mo_de', {'de': '00', 'phan': 'A', 'ma': 'ZZZZ-ZZZZ', 'mssv': c.mssv})
    k.kiem(khong_de(cuoi) and 'nhiều lần' in str(cuoi.get('loi', '')), 'sai mã 16 lần trên một máy: báo sai nhiều lần', cuoi)
    x = c.goi('mo_de', {'de': '00', 'phan': 'A', 'ma': dot.ma['de']['00']['A'], 'mssv': c.mssv})
    k.kiem(khong_de(x), 'đang bị chặn vì sai nhiều lần: mã đúng cũng không mở', x)
    x = c.goi('kiem_gt', {'ma': 'ZZZZ-ZZZZ'})
    k.kiem(not x.get('ok'), 'kiem_gt sai mã: ok false', x)
    # MSSV ngoài danh sách: được thi, không thấy tên ai
    n = thi_sinh(sb, dot, ma_phong, 3, mssv='99990999')
    x = n.vao()
    k.kiem(x.get('ok') and x.get('ca'), 'MSSV ngoài danh sách vào được ca (bảng giám thị báo)', x)
    # đợt đã đóng
    sb.cc('ls_cc_dong_dot', {'ma_dot': dot.ma_dot})
    d = thi_sinh(sb, dot, ma_phong, 4)
    x = d.vao()
    k.kiem(not x.get('ok') and 'ma' not in x, 'đợt đã đóng: vào mới bị từ chối', x)
    x = a.goi('mo_de', {'de': de1, 'phan': 'A', 'ma': ve_a, 'mssv': a.mssv})
    k.kiem(khong_de(x), 'đợt đã đóng: vé còn hạn cũng không mở đề', x)
    x = a.luu()
    k.kiem(x.get('ok'), 'đợt đã đóng: bài đang làm vẫn lưu được', x)
    # SEB bắt buộc: máy không SEB bị chặn tới khi giám thị gõ mã trên máy đó
    sb2 = Supabase(UA_CHROME)
    sb2.tra_loi = sb.tra_loi
    dot2 = DotGia('Y3', 2, seb='bat_buoc').dua_len(sb)
    dang_ky.append(dot2)
    gt2 = MayChuMang(sb, dot2.ma_dot, 'Y3')
    mp2 = dot2.ma_phong(gt2)
    gt2.goi('mo_ca', {'de1': '00', 'de2': '99'})
    c = thi_sinh(sb2, dot2, mp2, 0)
    x = c.vao()
    k.kiem(not x.get('ok') and 'Safe Exam Browser' in str(x.get('loi')) and 'ma' not in x, 'SEB bắt buộc, máy không SEB: vào bị chặn', x)
    k.kiem(c.goi('kiem_gt', {'ma': dot2.ma['giam_thi']}).get('ok'), 'giám thị gõ mã trên máy đó (kiem_gt): đúng')
    x = c.vao()
    k.kiem(x.get('ok') and x.get('ma'), 'sau khi giám thị cho phép: máy đó vào được', x)
    d2 = thi_sinh(sb, dot2, mp2, 1)
    x = d2.vao()
    k.kiem(x.get('ok') and x.get('ma'), 'SEB bắt buộc, máy chạy SEB: vào được', x)
    return k.xong()


# ------------------------------------------------------------------ LK03
def lk03(sb, dang_ky):
    """Quét mọi trả lời của hàm thí sinh đã ghi trong lần chạy này (LK02, LK06, LK07, LK09, LK05)."""
    k = KetQua('LK03', 'Trả lời hàm thí sinh không có mã thật, tên thí sinh khác, đáp án, băm mã')
    log = sb.tra_loi or []
    hs = [x for x in log if not x[0].startswith(('ls_gt_', 'ls_cc_', 'ls_kiem_'))]
    k.so_lieu['so_tra_loi'] = len(hs)
    k.kiem(len(hs) >= 20, 'có đủ trả lời để quét (chạy kèm LK02/06/07)', {'so': len(hs)})
    ma = {}
    ten = {}
    bam_ = set()
    for dot in dang_ky:
        for loai, m in [('giam_thi', dot.ma['giam_thi']), ('trac_nghiem', dot.ma['trac_nghiem'])] + \
                [(f'đề {s}{p}', dot.ma['de'][s][p]) for s in dot.ma['de'] for p in 'AB']:
            ma[chuan(m)] = loai
            bam_.add(bam(dot.muoi, m))
        bam_.add(dot.muoi)
        ten.update({t.lower(): mssv for mssv, t in dot.ho_ten.items()})
    tn_khoa = doc(APP['Y3'] / 'Giam_thi_MAT' / 'dap_an_tn_chay_thu.json')
    giai = {v.get('giai', '') for v in tn_khoa.values() if len(str(v.get('giai', ''))) >= 20}
    re_ma = re.compile('|'.join('[-\\s]?'.join(c) for c in ma), re.I) if ma else None
    loi = {}
    for ham, mssv, chu in hs:
        th = chu.lower()
        if re_ma and re_ma.search(chu):
            loi.setdefault(f'{ham}: có mã thật của đợt', 0)
            loi[f'{ham}: có mã thật của đợt'] += 1
        for b in bam_:
            if b in chu:
                loi[f'{ham}: có băm mã hoặc muối'] = loi.get(f'{ham}: có băm mã hoặc muối', 0) + 1
        for t, m in ten.items():
            if t in th and not (ham == 'ls_khoi_phuc' and m == mssv):
                loi[f'{ham}: có họ tên thí sinh khác'] = loi.get(f'{ham}: có họ tên thí sinh khác', 0) + 1
        if re.search(r'"(dung|giai|dap_an|barem|khoa)"\s*:', chu) or any(g in chu for g in giai):
            loi[f'{ham}: có đáp án'] = loi.get(f'{ham}: có đáp án', 0) + 1
    for mo_ta, so in sorted(loi.items()):
        k.kiem(False, mo_ta, f'{so} trả lời')
    k.kiem(not loi, f'quét {len(hs)} trả lời của {len({h for h, _, _ in hs})} hàm thí sinh: sạch')
    return k.xong()


# ------------------------------------------------------------------ LK06
def lk06(sb, dang_ky):
    k = KetQua('LK06', 'Nộp lại, kiem_nop, _lan2, nộp trước gói lưu đầu, thân 1 MB, Khac/Dot2')
    dot, gt, ma_phong = dot_mo(sb, 'Y3', 6)
    dang_ky.append(dot)
    a = thi_sinh(sb, dot, ma_phong, 0)
    x = a.vao()
    kq = a.lam_tn(x)
    k.kiem(kq and kq.get('ok') and kq.get('toan_ven'), 'nộp TN: ok, toàn vẹn', kq)
    lan1 = a.S['nop']
    x = a.goi('nop', {'phien': a.S['phien'], 'may': a.may, 'tep': lan1['tep'], 'pdf': ''})
    k.kiem(x.get('ok') and x.get('ma') == lan1['ma'], 'gửi lại cùng bài: báo đã nhận, cùng mã', x)
    x = a.goi('kiem_nop', {'mssv': a.mssv, 'th': 'TN', 'sha256': lan1['h']})
    k.kiem(x.get('ok') and x.get('da_nhan') is True, 'kiem_nop đúng sha: da_nhan true', x)
    x = a.goi('kiem_nop', {'mssv': a.mssv, 'th': 'TN', 'sha256': secrets.token_hex(32)})
    k.kiem(x.get('ok') and x.get('da_nhan') is False, 'kiem_nop sha lạ: da_nhan false', x)
    x = a.goi('kiem_nop', {'mssv': dot.ts[1][0], 'th': 'TN', 'sha256': lan1['h']})
    k.kiem(not x.get('da_nhan'), 'kiem_nop sha đúng nhưng MSSV khác: không da_nhan', x)
    a.S['tl']['TN']['them'] = 'sửa'
    lan2 = a.dong_goi()
    x = a.goi('nop', {'phien': a.S['phien'], 'may': a.may, 'tep': lan2['tep'], 'pdf': ''})
    k.kiem(x.get('ok') and x.get('ma') == lan2['ma'], 'nộp bài khác nội dung: nhận, mã mới', x)
    x = a.luu()
    k.kiem(x.get('ok'), 'gói lưu đến sau lúc nộp: ok, không ghi đè', x)
    k.kiem(hang(gt, a.mssv, 'TN').get('giai_doan') == 'da_nop', 'bảng giám thị: TN của A vẫn da_nop', hang(gt, a.mssv, 'TN'))
    # nộp trước gói lưu đầu
    b = mo_tn(thi_sinh(sb, dot, ma_phong, dot.ts.index(next(t for t in dot.ts if t[2] == 2))))
    kq = b.nop(pdf=False)
    h = hang(gt, b.mssv, 'TN')
    k.kiem(kq.get('ok') and h.get('giai_doan') == 'da_nop' and h.get('ma') == kq.get('ma'), 'nộp trước gói lưu đầu: có dòng da_nop trên bảng giám thị', h)
    # mã không khớp
    c2 = mo_tn(thi_sinh(sb, dot, ma_phong, 1))
    c2.S['nop'] = c2.dong_goi()
    t = c2.S['nop']['tep'].replace(c2.S['nop']['h'], secrets.token_hex(32), 1)
    x = c2.goi('nop', {'phien': c2.S['phien'], 'may': c2.may, 'tep': t, 'pdf': ''})
    k.kiem(x.get('ok') and x.get('toan_ven') is False, 'tệp sửa sha: nhận nhưng toan_ven false', x)
    k.kiem('MÃ KHÔNG KHỚP' in ' '.join(hang(gt, c2.mssv, 'TN').get('canh_bao') or []), 'bảng giám thị báo MÃ KHÔNG KHỚP', hang(gt, c2.mssv, 'TN'))
    x = c2.goi('nop', {'phien': c2.S['phien'], 'may': c2.may, 'tep': 'không phải json', 'pdf': ''})
    k.kiem(not x.get('ok'), 'tệp hỏng: từ chối', x)
    # thân 1 MB
    e = mo_tn(thi_sinh(sb, dot, ma_phong, 2))
    e.S['nop'] = e.dong_goi()
    t0 = time.time()
    x = e.goi('nop', {'phien': e.S['phien'], 'may': e.may, 'tep': e.S['nop']['tep'], 'pdf': base64.b64encode(pdf_gia(e.mssv, 1000)).decode()})
    k.so_lieu['nop_1MB_giay'] = round(time.time() - t0, 2)
    k.kiem(x.get('ok'), 'nộp kèm PDF ~1 MB (thân ~1,35 MB): nhận', x)
    # ngoài danh sách → Khac
    n = thi_sinh(sb, dot, ma_phong, 5, mssv='99990998', so_luu=0)
    x = n.vao()
    kq = n.lam_tn(x) if x.get('ma') else None
    k.kiem(kq and kq.get('ok'), 'MSSV ngoài danh sách nộp TN được (bộ câu dự phòng)', kq or x)
    with tempfile.TemporaryDirectory() as tam:
        so, sha, _ = keo_ve(sb, dot.ma_dot, tam)
    ten = set(sha)
    k.so_lieu['so_bai_keo_ve'] = so
    k.kiem(f'Dot1/BaiLam_{a.mssv}_TN' in ten and f'Dot1/BaiLam_{a.mssv}_TN_lan2' in ten and f'Dot1/BaiLam_{a.mssv}_TN_lan3' not in ten,
           'kéo về: Dot1/BaiLam_<A>_TN và _lan2, không _lan3 (gửi lại không tạo tệp)', sorted(ten))
    k.kiem(f'Dot2/BaiLam_{b.mssv}_TN' in ten, 'thí sinh Đợt 2 vào thư mục Dot2', sorted(ten))
    k.kiem('Khac/BaiLam_99990998_TN' in ten, 'MSSV ngoài danh sách vào thư mục Khac', sorted(ten))
    return k.xong()


# ------------------------------------------------------------------ LK07
def lk07(sb, dang_ky):
    k = KetQua('LK07', 'Khóa thiết bị, giám thị khôi phục sang máy mới, máy cũ nhận chuyen_may')
    dot, gt, ma_phong = dot_mo(sb, 'Y3', 4)
    dang_ky.append(dot)
    a = mo_tn(thi_sinh(sb, dot, ma_phong, 0))
    a.go('TN', 0)
    k.kiem(a.luu().get('ok'), 'máy A lưu lần đầu: ok')
    b = thi_sinh(sb, dot, ma_phong, 0)  # cùng MSSV, thiết bị khác
    b.S = json.loads(json.dumps(a.S))
    b.S['phien'] = secrets.token_hex(8)
    b.S['t']['bat_dau_TN'] += 60_000
    x = b.luu()
    k.kiem(not x.get('ok') and x.get('thiet_bi_khac'), 'máy B (cùng MSSV, phiên mới hơn) lưu: thiet_bi_khac', x)
    b.luu()
    h = hang(gt, a.mssv, 'TN')
    k.kiem(any('thiết bị khác' in c for c in h.get('canh_bao') or []), 'bảng giám thị báo thiết bị khác gửi bài', h)
    x = b.vao()
    k.kiem('ma' not in x and (x.get('dang_lam') or not x.get('ok')), 'máy B vào: không có vé (đang làm trên máy khác)', x)
    # cùng máy A làm lại từ đầu: thay phiên
    cu = a.S['phien']
    a.S = json.loads(json.dumps(a.S))
    a.S['phien'] = secrets.token_hex(8)
    a.S['t']['bat_dau_TN'] += 120_000
    k.kiem(a.luu().get('ok'), 'máy A bắt đầu lại (phiên mới, cùng máy): thay phiên cũ')
    x = a.goi('luu', {'phien': cu, 'mang': 'may_chu', 'trang_thai': {**a.S, 'phien': cu, 't': {'bat_dau_TN': a.S['t']['bat_dau_TN'] - 120_000}}, 'con_lai': 600})
    k.kiem(not x.get('ok') and x.get('chuyen_may'), 'phiên cũ của A lưu: chuyen_may', x)
    # giám thị khôi phục sang máy C
    c = thi_sinh(sb, dot, ma_phong, 1)
    x = c.goi('khoi_phuc', {'mssv': a.mssv, 'ma_gt': 'ZZZZ-ZZZZ'})
    k.kiem(not x.get('ok') and 'trang_thai' not in x, 'khôi phục sai mã giám thị: từ chối', x)
    x = c.goi('khoi_phuc', {'mssv': a.mssv, 'ma_gt': dot.ma['giam_thi']})
    k.kiem(x.get('ok') and x.get('phien_moi') and (x.get('trang_thai') or {}).get('mssv') == a.mssv, 'khôi phục đúng mã: trả bài đang làm, phiên mới', x)
    c.mssv, c.ho_ten = a.mssv, a.ho_ten
    c.S = {**x.get('trang_thai', {}), 'phien': x.get('phien_moi'), 'may': '09'}
    k.kiem(c.luu().get('ok'), 'máy C lưu bằng phiên mới: ok')
    x = a.luu()
    k.kiem(not x.get('ok') and x.get('chuyen_may'), 'máy A (bài đã chuyển) lưu: chuyen_may', x)
    x = a.goi('tiep_tuc', {'phien': a.S['phien']})
    k.kiem(not x.get('ok') and 'ma' not in x, 'máy A tiếp tục phiên cũ: từ chối', x)
    x = b.goi('tiep_tuc', {'phien': c.S['phien']})
    k.kiem(not x.get('ok') and 'ma' not in x, 'máy B dùng phiên mới của C: từ chối (khác thiết bị)', x)
    x = c.goi('tiep_tuc', {'phien': c.S['phien']})
    k.kiem(x.get('ok') and x.get('ma'), 'máy C tiếp tục: có vé TN', x)
    kq = c.nop(pdf=False)
    k.kiem(kq.get('ok'), 'máy C nộp: nhận', kq)
    k.kiem(any('đổi máy' in w for w in hang(gt, a.mssv, 'TN').get('canh_bao') or []), 'bảng giám thị báo đã đổi máy', hang(gt, a.mssv, 'TN'))
    return k.xong()


# ------------------------------------------------------------------ LK09 (phần tự động)
def lk09(sb, dang_ky):
    k = KetQua('LK09', 'Y6 (tự động): gõ mã A trên phiếu, TH1 → TH2, B tự mở')
    dot, gt, _ = dot_mo(sb, 'Y6', 4)
    dang_ky.append(dot)
    a = thi_sinh(sb, dot, '', 0)
    de1 = dot.de[0]
    x = a.goi('mo_de', {'de': de1, 'phan': 'A', 'ma': 'ZZZZ-ZZZZ', 'mssv': a.mssv})
    k.kiem(khong_de(x), 'gõ sai mã A: không đề', x)
    x = a.goi('mo_de', {'de': de1, 'phan': 'B', 'ma': dot.ma['de'][de1]['A'], 'mssv': a.mssv})
    k.kiem(khong_de(x), 'mã A dùng mở Phần B: không đề', x)
    for th in ('1', '2'):
        kq = a.bai_y6(th, de1, dot.ma['de'][de1]['A'].lower().replace('-', ' '))
        k.kiem(kq and kq.get('ok') and kq.get('toan_ven'), f'TH{th}: mã A gõ thường, có dấu cách mở được; B tự mở; nộp toàn vẹn', kq or a.loi[-1:])
    tt = gt.goi('tinh_hinh')
    k.kiem(tt.get('ok') and isinstance(tt.get('chua_vao'), list) and all('loai' in c for c in tt.get('chua_vao') or []),
           'tinh_hinh Y6: chua_vao[].loai', {'chua_vao': (tt.get('chua_vao') or [])[:2]})
    rows = [h for h in tt.get('hang') or [] if h.get('mssv') == a.mssv]
    k.kiem(len(rows) == 2 and all(h.get('giai_doan') == 'da_nop' and h.get('mo_B') for h in rows), 'bảng giám thị: TH1, TH2 da_nop, đã mở B', rows)
    return k.xong()
