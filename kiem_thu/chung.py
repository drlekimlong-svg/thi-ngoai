"""Phần chung của bộ kiểm L6: nối Supabase (dự án thử), máy chủ Python, đợt giả, thí sinh giả mô phỏng app. Chỉ thư viện chuẩn.

Chỉ dùng đề chạy thử (00, 99), câu trắc nghiệm chạy thử, MSSV giả 9999xxxx, mã sinh ngẫu nhiên giữ trong bộ nhớ.
Khóa Supabase đọc từ APP THI ONLINE/BI_MAT/du_an_thu.json bằng mã; không bao giờ in ra.
"""
import base64
import hashlib
import http.client
import json
import random
import re
import secrets
import ssl
import threading
import time
import urllib.parse
from pathlib import Path

KHO = Path(__file__).resolve().parents[1]
GOC = KHO.parent  # K:\THỰC TẬP LÂM SÀNG\claude_Y6
APP = {'Y3': GOC / 'Y3_Thi_tren_may', 'Y6': GOC / 'Y6_Thi_tren_may'}
BI_MAT = Path(r'K:\CLB NGOẠI KHOA\XQ BỤNG 2026-2027\APP THI ONLINE\BI_MAT')
DU_LIEU = KHO / 'kiem_thu' / '_du_lieu'
KET_QUA = KHO / 'kiem_thu' / '_ket_qua'
TIEN_TO = 'KT'          # ma_dot của mọi đợt do bộ kiểm tạo bắt đầu bằng KT
UA_SEB = 'ThiNgoaiSEB'  # quy ước L3
UA_MAY = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 ThiNgoaiSEB/1 kiem-thu-L6'
UA_CHROME = UA_MAY.replace(' ThiNgoaiSEB/1', '')
BANG_CHU = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
CAC_BAI = {'Y3': ('TN', '1', '2'), 'Y6': ('1', '2')}
DONG_DOT_KHAC = False   # chay_het --dong_dot_khac: cho phép đóng đợt của phiên khác đang mở trên dự án thử
GT = {'dang_nhap', 'tinh_hinh', 'mo_ca', 'dong_ca', 'mo_B', 'tu_dong_B', 'doi_ma_phong'}


def chuan(ma):
    return re.sub(r'[^0-9A-Z]', '', str(ma or '').upper())


def bam(muoi, ma):
    return hashlib.sha256((muoi + chuan(ma)).encode()).hexdigest()


def tao_ma():
    s = ''.join(secrets.choice(BANG_CHU) for _ in range(8))
    return f'{s[:4]}-{s[4:]}'


def doc(p):
    return json.loads(Path(p).read_text('utf-8'))


def du_lieu_app(doi_tuong):
    """Khối du-lieu của app chạy thử (ma_ky_thi, ban_dung, thu_nghiem) để bài giả giống bài app thật làm ra."""
    t = (APP[doi_tuong] / 'USB_chay_thu' / f'Chay_thu_may_{doi_tuong}.html').read_text('utf-8')
    return json.loads(re.search(r'<script id="du-lieu" type="application/json">(.*?)</script>', t, re.S).group(1))


# ---------------------------------------------------------------- Supabase
class Supabase:
    """Gọi RPC, REST của xq2627-thu. Mỗi luồng giữ một kết nối HTTPS (như trình duyệt); đo thời gian từng hàm."""

    def __init__(self, ua=UA_MAY):
        self.ua = ua
        c = doc(BI_MAT / 'du_an_thu.json')
        self.host = urllib.parse.urlsplit(c['url']).hostname
        self._khoa = {'cong_khai': c['khoa_cong_khai'], 'bi_mat': c['khoa_bi_mat']}
        self.tl = threading.local()
        self.khoa_do = threading.Lock()
        self.do = {}            # tên hàm -> [(giây, mã http, cỡ thân gửi)]
        self.loi_mang = {}      # tên hàm -> số lần đứt kết nối (đã thử lại)
        self.tra_loi = None     # list: (tên hàm, mssv gửi đi, chữ trả lời) nếu bật ghi cho LK03

    def _gui(self, phuong_thuc, duong, than, dau):
        for lan in range(2):
            k = getattr(self.tl, 'k', None)
            if k is None:
                k = self.tl.k = http.client.HTTPSConnection(self.host, timeout=90, context=ssl.create_default_context())
            try:
                k.request(phuong_thuc, duong, body=than, headers=dau)
                r = k.getresponse()
                return r.status, r.read().decode('utf-8', 'replace')
            except (http.client.HTTPException, OSError):
                k.close()
                self.tl.k = None
                if lan:
                    return 0, 'mất kết nối'
                with self.khoa_do:
                    self.loi_mang[duong] = self.loi_mang.get(duong, 0) + 1

    def tho(self, phuong_thuc, duong, than=None, dau=None, khoa='cong_khai'):
        """Trả (mã http, chữ trả lời). than: bytes hoặc đối tượng JSON."""
        # Supabase từ chối khóa bí mật khi user agent giống trình duyệt
        h = {'apikey': self._khoa[khoa], 'User-Agent': self.ua if khoa == 'cong_khai' else 'thi-ngoai-kiem-thu/1', **(dau or {})}
        if than is not None and not isinstance(than, bytes):
            than = json.dumps(than, ensure_ascii=False).encode()
        if than is not None:
            h.setdefault('Content-Type', 'application/json')
        return self._gui(phuong_thuc, duong, than, h)

    def rpc(self, ten, d=None, khoa='cong_khai', ghi=True):
        than = json.dumps({'d': d if d is not None else {}}, ensure_ascii=False).encode()
        t0 = time.perf_counter()
        ma, chu = self.tho('POST', f'/rest/v1/rpc/{ten}', than, khoa=khoa)
        giay = time.perf_counter() - t0
        if ghi:
            with self.khoa_do:
                self.do.setdefault(ten, []).append((giay, ma, len(than)))
                if self.tra_loi is not None and khoa == 'cong_khai':
                    S = (d or {}).get('trang_thai') or {}
                    self.tra_loi.append((ten, str((d or {}).get('mssv') or S.get('mssv') or ''), chu))
        try:
            kq = json.loads(chu)
        except ValueError:
            kq = None
        if not isinstance(kq, dict):
            kq = {'_gia_tri': kq} if 200 <= ma < 300 else {}
        if not 200 <= ma < 300:
            kq['_http'] = ma
            kq.setdefault('ok', False)
        return kq

    def cc(self, ten, d=None):
        """Hàm công cụ ls_cc_*, ls_kiem_*: khóa bí mật."""
        return self.rpc(ten, d, khoa='bi_mat', ghi=False)


class MayChuMang:
    """Máy chủ thi trên mạng: chuyển tên đường /api/<ten> thành RPC ls_<ten> như cầu nối chung/cau_noi.js."""

    def __init__(self, sb, ma_dot, doi_tuong):
        self.sb, self.ma_dot, self.doi_tuong, self.the = sb, ma_dot, doi_tuong, None

    def goi(self, ten, body=None, thiet_bi=None):
        d = dict(body or {}, doi_tuong=self.doi_tuong, dot=self.ma_dot)
        if thiet_bi:
            d['thiet_bi'] = thiet_bi
        if ten in GT:
            if self.the:
                d['the'] = self.the
            kq = self.sb.rpc('ls_gt_' + ten, d)
            if ten == 'dang_nhap' and kq.get('ok'):
                self.the = kq.get('the')
            return kq
        return self.sb.rpc('ls_' + ten, d)


class MayChuPython:
    """Máy chủ phòng thi may_chu_thi.py chạy trên máy này (bản sao trong thư mục tạm)."""

    def __init__(self, cong):
        self.cong, self.cookie = cong, ''

    def goi(self, ten, body=None, thiet_bi=None):
        k = http.client.HTTPConnection('127.0.0.1', self.cong, timeout=60)
        dau = {'Cookie': self.cookie} if self.cookie else {}
        if ten in ('chao', 'tinh_hinh'):
            k.request('GET', '/api/' + ten, headers=dau)
        else:
            k.request('POST', '/api/' + ten, body=json.dumps(body or {}, ensure_ascii=False).encode(), headers={**dau, 'Content-Type': 'application/json'})
        r = k.getresponse()
        m = re.match(r'(gt=[0-9a-f]+)', r.getheader('Set-Cookie') or '')
        if m:
            self.cookie = m.group(1)
        kq = json.loads(r.read() or b'{}')
        k.close()
        return kq


# ---------------------------------------------------------------- đợt giả
class DotGia:
    """Một đợt thi giả: đề chạy thử, MSSV 9999xxxx (hai Đợt), mã ngẫu nhiên. ts = [(mssv, ho_ten, dot_so)]."""

    def __init__(self, doi_tuong='Y3', so_ts=40, seb='bao', ten='', ma_dot=None, mssv_dau=1):
        self.doi_tuong = doi_tuong
        g = APP[doi_tuong] / 'Giam_thi_MAT'
        self.noi_dung = doc(g / 'noi_dung_de_chay_thu.json')
        self.bank = doc(g / 'noi_dung_tn_chay_thu.json') if doi_tuong == 'Y3' else None
        self.ma_dot = ma_dot or f'{TIEN_TO}{time.strftime("%Y%m%d%H%M%S")}{secrets.token_hex(2)}'
        self.muoi = secrets.token_hex(16)
        self.ma = {'giam_thi': tao_ma(), 'trac_nghiem': tao_ma(), 'de': {s: {'A': tao_ma(), 'B': tao_ma()} for s in self.noi_dung}}
        self.de = sorted(self.noi_dung)
        self.seb, self.ten = seb, ten or f'Phép kiểm L6 {time.strftime("%d/%m %H:%M")}'
        self.ts = [(f'9999{i:04d}', f'Giả Lập Thí Sinh {i:04d}', 1 if i <= (so_ts + 1) // 2 else 2) for i in range(mssv_dau, mssv_dau + so_ts)]
        self.ho_ten = {m: t for m, t, _ in self.ts}
        rng = random.Random(self.ma_dot)
        ids = [c['id'] for c in self.bank['cau']] if self.bank else []
        self.tn_chon = {m: rng.sample(ids, min(10, len(ids))) for m, _, _ in self.ts} if ids else {}
        self.tn_du_phong = {f'_du_phong_{i:02d}': rng.sample(ids, min(10, len(ids))) for i in range(1, 11)} if ids else {}
        self.app = du_lieu_app(doi_tuong)

    def goi_dua_len(self, dong_dot_khac=True):
        ma_de = [{'de': s, 'phan': p, 'ma_bam': bam(self.muoi, self.ma['de'][s][p])} for s in self.de for p in 'AB']
        if self.doi_tuong == 'Y3':
            ma_de.append({'de': 'TN', 'phan': 'TN', 'ma_bam': bam(self.muoi, self.ma['trac_nghiem'])})
        vo_gia = lambda: {'salt': secrets.token_hex(16), 'iv': secrets.token_hex(12), 'ct': base64.b64encode(secrets.token_bytes(64)).decode()}  # noqa: E731
        goi = {'dot': {'ma_dot': self.ma_dot, 'doi_tuong': self.doi_tuong, 'ten_dot': self.ten, 'co_so': 'BVAB', 'bo_mon': 'TỔ BỘ MÔN NGOẠI (phép kiểm)',
                       'ngay_thi': time.strftime('%d/%m/%Y'), 'ma_ky_thi': self.app['ma_ky_thi'], 'de_chon': self.de, 'chay_thu': True},
               'tinh_huong': {'1': self.de, '2': self.de, 'nhom': {}}, 'da_thi': [],
               'cau_hinh': {'seb': self.seb, 'ua_seb': UA_SEB, 'so_may': 60},
               'ma_gt_bam': bam(self.muoi, self.ma['giam_thi']), 'muoi': self.muoi,
               'thi_sinh': [{'mssv': m, 'ho_ten': t, 'dot_so': d, 'stt': i} for i, (m, t, d) in enumerate(self.ts, 1)],
               'ma_de': ma_de,
               'de': [{'de': s, 'phan': p, 'noi_dung': self.noi_dung[s][p], 'ma_hoa': vo_gia(), 'vo': vo_gia()} for s in self.de for p in 'AB'],
               'tn_chon': [{'mssv': m, 'ids': ids} for m, ids in {**self.tn_chon, **self.tn_du_phong}.items()],
               'thay': False, 'dong_dot_khac': dong_dot_khac}
        if self.doi_tuong == 'Y6':
            del goi['tn_chon']
        return goi

    def dua_len(self, sb):
        # ls_cc_dua_len đóng đợt cùng đối tượng đang mở: chỉ cho đóng đợt KT* của bộ kiểm, trừ khi có --dong_dot_khac
        khac = [d['ma_dot'] for d in sb.cc('ls_cc_tinh_trang', {}).get('dot') or []
                if d.get('mo') and d.get('doi_tuong') == self.doi_tuong and not str(d.get('ma_dot')).startswith(TIEN_TO)]
        if khac and not DONG_DOT_KHAC:
            raise LoiKiem(f'dừng: {len(khac)} đợt {self.doi_tuong} của phiên khác đang mở trên dự án thử (chạy lại sau, hoặc --dong_dot_khac)')
        kq = sb.cc('ls_cc_dua_len', self.goi_dua_len(True))
        if not kq.get('ok'):
            raise LoiKiem(f'ls_cc_dua_len từ chối: {kq.get("loi") or kq}')
        if self.bank:
            dung = {i for ids in {**self.tn_chon, **self.tn_du_phong}.values() for i in ids}
            cau = [{'id': c['id'], 'cau': c} for c in self.bank['cau'] if c['id'] in dung]
            anh = [{'ten': k, 'du_lieu': v} for k, v in self.bank['anh'].items() if any(c['cau'].get('anh') == k for c in cau)]
            kq = sb.cc('ls_cc_nap_tn', {'ma_dot': self.ma_dot, 'tn_cau': cau, 'tn_anh': anh})
            if not kq.get('ok'):
                raise LoiKiem(f'ls_cc_nap_tn từ chối: {kq.get("loi") or kq}')
        return self

    def ma_phong(self, mc):
        """Mã phòng của đợt: giám thị đăng nhập rồi đọc tinh_hinh (L4 không in mã phòng)."""
        if not mc.the:
            mc.goi('dang_nhap', {'ma': self.ma['giam_thi']})
        return (mc.goi('tinh_hinh') or {}).get('ma_phong') or ''

    def dot_thi(self):
        return {'ma_dot': self.ma_dot, 'co_so': 'BVAB'}


class LoiKiem(Exception):
    pass


def keo_ve(sb, ma_dot, thu_muc):
    """Kéo bài của đợt về thư mục (dự phòng khi keo_ve.py của L4 chưa dùng được): <thu_muc>/<ten>.json = tep nguyên văn.
    Trả (số bài, {"<thu_muc>/<ten>": sha256 cả tệp}, trang đầu (phiên, ca…))."""
    thu_muc, sau, sha, dau = Path(thu_muc), 0, {}, None
    while True:
        kq = sb.cc('ls_cc_keo_ve', {'ma_dot': ma_dot, 'sau_id': sau, 'sau_nk': 10 ** 12, 'kem_phien': dau is None})
        if not kq.get('ok'):
            raise LoiKiem(f'ls_cc_keo_ve: {kq.get("loi") or kq}')
        dau = dau or kq
        for b in kq.get('bai') or []:
            d = thu_muc / b['thu_muc']
            d.mkdir(parents=True, exist_ok=True)
            du = b['tep'].encode('utf-8')
            (d / f'{b["ten"]}.json').write_bytes(du)
            if b.get('pdf'):
                (d / f'{b["ten"].replace("BaiLam_", "BienNhan_")}.pdf').write_bytes(base64.b64decode(b['pdf']))
            sha[f'{b["thu_muc"]}/{b["ten"]}'] = hashlib.sha256(du).hexdigest()
            sau = max(sau, int(b['id']))
        if not kq.get('con_bai'):
            return len(sha), sha, dau


def don_dot(sb, ma_dot):
    """Đóng rồi xóa một đợt của bộ kiểm qua ls_cc_xoa_dot (đủ sha); trả True nếu đã xóa."""
    import tempfile
    sb.cc('ls_cc_dong_dot', {'ma_dot': ma_dot})
    with tempfile.TemporaryDirectory() as t:
        try:
            _, sha, _ = keo_ve(sb, ma_dot, t)
        except LoiKiem:
            return False
    return bool(sb.cc('ls_cc_xoa_dot', {'ma_dot': ma_dot, 'sha': sha}).get('ok'))


def don_sach(sb, cac_dot):
    """Dọn dữ liệu giả. Chỉ gọi ls_kiem_xoa_het (xóa sạch ls.*) khi trên dự án thử không có gì khác ngoài đồ của bộ kiểm:
    không đợt nào ngoài KT*, không bản ghi kiểm tra máy nào của MSSV thật. Ngược lại chỉ xóa từng đợt KT* của mình."""
    tt = sb.cc('ls_cc_tinh_trang', {})
    km = sb.cc('ls_cc_kiem_may', {})
    khac = [x for x in (tt.get('dot') or []) if not str(x.get('ma_dot', '')).startswith(TIEN_TO)]
    may_that = [x for x in (km.get('ds') or km.get('kiem_may') or km.get('_gia_tri') or []) if isinstance(x, dict) and not str(x.get('mssv', '')).startswith('9999')]
    if tt.get('ok') and km.get('ok', True) and not khac and not may_that:
        kq = sb.cc('ls_kiem_xoa_het', {})
        return 'ls_kiem_xoa_het: ' + ('đạt' if kq.get('ok') else f'LỖI {gon(kq)}')
    xong = [m for m in cac_dot if don_dot(sb, m)]
    return f'trên dự án thử còn {len(khac)} đợt khác, {len(may_that)} bản ghi kiểm tra máy thật: chỉ xóa riêng {len(xong)}/{len(cac_dot)} đợt KT*'


# ---------------------------------------------------------------- thí sinh giả (mô phỏng app_mau.html chế độ máy chủ)
def pdf_gia(mssv, kb=75):
    return b'%PDF-1.4\n%' + random.Random(mssv).randbytes(kb * 1024 - 20) + b'\n%%EOF\n'


class ThiSinh:
    """Một máy thí sinh. Nội dung bài tất định (theo MSSV, giờ gốc) để hai máy chủ nhận bài giống nhau từng byte."""

    def __init__(self, mc, dot, mssv, ho_ten, may, thiet_bi=None, ma_phong='', goc_gio=1765500000000, nghi=2.5, so_luu=3):
        self.mc, self.dot, self.mssv, self.ho_ten, self.may = mc, dot, mssv, ho_ten, may
        self.tb = thiet_bi or secrets.token_hex(8)
        self.ma_phong, self.goc, self.nghi, self.so_luu = ma_phong, goc_gio, nghi, so_luu
        self.rng = random.Random(mssv)
        self.app = dot.app
        self.S = None
        self.da_nop = {}   # th -> trả lời nop
        self.loi = []

    def goi(self, ten, body):
        return self.mc.goi(ten, body, self.tb)

    def moi(self, th, de, p, ca, de_ca):
        t0 = self.goc + {'TN': 0, '1': 1_000_000, '2': 3_000_000}[th]
        return {'ban_dung': self.app['ban_dung'], 'giai_doan': p, 'ho_ten': self.ho_ten, 'mssv': self.mssv, 'th': th, 'de': de, 'may': self.may,
                'phien': secrets.token_hex(8), 't': {'bat_dau_' + p: t0}, 'ca': ca, 'de_ca': de_ca, 'ma_truoc': {}, 'tn': None,
                'gia_han': {'TN': 0, 'A': 0, 'B': 0}, 'tu_nop': {'TN': False, 'A': False, 'B': False}, 'tl': {'TN': {}, 'A': {}, 'B': {}},
                'so_dong': {}, 'hash_A': '', 'dem': {'roi': 0, 'roi_giay': 0, 'toan_mh': 0, 'dan': 0, 'phim': 0, 'internet': 0},
                'nk': [{'t': t0, 'e': 'bat_dau_' + p, 'd': '' if th == 'TN' else de}, {'t': t0, 'e': 'mang', 'd': 'may_chu'}],
                'nop': None, 'nhap': {'TN': '', 'A': '', 'B': ''}, 'to': {'TN': [], 'A': [], 'B': []}, 'co_chu': 1, 'chu_giai': False,
                'trinh_duyet': 'Chrome'}

    def luu(self, con_lai=600):
        return self.goi('luu', {'phien': self.S['phien'], 'mang': 'may_chu', 'trang_thai': self.S, 'con_lai': con_lai})

    def dong_goi(self):
        S, la_tn = self.S, self.S['th'] == 'TN'
        dd = 'Y3TN-1' if la_tn else ('Y3TH-1' if self.dot.doi_tuong == 'Y3' else 'Y6TH-1')
        nd = {'dinh_dang': dd, 'ky_thi': self.app['ma_ky_thi'], 'ban_dung': self.app['ban_dung'], 'thu_nghiem': self.app['thu_nghiem'],
              'co_so': self.dot.dot_thi()['co_so'], 'ma_dot': self.dot.ma_dot, 'ho_ten': S['ho_ten'], 'mssv': S['mssv'], 'tinh_huong': S['th'],
              'de': S['de'], 'ca': S['ca'], 'thoi_gian': S['t'], 'gia_han_phut': S['gia_han'], 'tu_nop': S['tu_nop']}
        if self.dot.doi_tuong == 'Y6':  # app Y6 không có ca, không trắc nghiệm, so_tu 7 câu
            del nd['ca']
        if la_tn:
            nd.update(cau=S['tn']['ids'], thu_tu_lua_chon=S['tn']['lc'], tra_loi_TN=S['tl']['TN'])
        else:
            tl = {**S['tl']['A'], **S['tl']['B']}
            nd.update(tra_loi_A=S['tl']['A'], hash_A=S['hash_A'], tra_loi_B=S['tl']['B'],
                      so_tu={f'cau_{c}': sum(len(v.split()) for k, v in tl.items() if k.split('.')[0].startswith(c))
                             for c in ('1234567' if self.dot.doi_tuong == 'Y6' else '12345678')})
        nd.update(giam_sat={'roi_cua_so_lan': 0, 'roi_cua_so_giay': 0, 'thoat_toan_man_hinh': 0, 'dan_bi_chan': 0, 'phim_bi_chan': 0, 'phat_hien_internet': 0},
                  may={'trinh_duyet': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 ' + UA_SEB, 'man_hinh': '1920x1080'}, nhat_ky=S['nk'])
        chuoi = json.dumps(nd, ensure_ascii=False, separators=(',', ':'))
        h = hashlib.sha256(chuoi.encode()).hexdigest()
        ma = f'{h[:4]}-{h[4:8]}-{h[8:12]}'.upper()
        return {'h': h, 'ma': ma, 'tep': f'{{"dinh_dang":"{dd}","sha256":"{h}","ma_xac_thuc":"{ma}","noi_dung":{chuoi}}}'}

    def nop(self, pdf=True):
        S = self.S
        S['t']['nop_' + ('TN' if S['th'] == 'TN' else 'B')] = S['t'].get('bat_dau_' + ('TN' if S['th'] == 'TN' else 'B'), self.goc) + 600_000
        S['giai_doan'] = 'da_nop'
        S['nop'] = self.dong_goi()
        kq = self.goi('nop', {'phien': S['phien'], 'may': self.may, 'tep': S['nop']['tep'],
                              'pdf': base64.b64encode(pdf_gia(self.mssv)).decode() if pdf else ''})
        if not kq.get('ok'):  # như app: hỏi kiem_nop rồi gửi lại
            k = self.goi('kiem_nop', {'mssv': self.mssv, 'th': S['th'], 'sha256': S['nop']['h']})
            if not k.get('da_nhan'):
                kq = self.goi('nop', {'phien': S['phien'], 'may': self.may, 'tep': S['nop']['tep'], 'pdf': ''})
            else:
                kq = {'ok': True, 'ma': S['nop']['ma'], 'toan_ven': True}
        self.da_nop[S['th']] = kq
        if not kq.get('ok') or kq.get('ma') != S['nop']['ma']:
            self.loi.append(f'nộp {S["th"]}: {kq}')
        return kq

    def go(self, phan, n):
        """Gõ thêm một ý (tất định)."""
        if phan == 'TN':
            ids = self.S['tn']['ids']
            i = ids[n % len(ids)]
            self.S['tl']['TN'][i] = self.S['tn']['lc'][i][self.rng.randrange(len(self.S['tn']['lc'][i]))]
        else:
            self.S['tl'][phan][f'{n % 8 + 1}.{n}'] = f'Ý {n} của {self.mssv}: người bệnh tỉnh, sinh hiệu ổn định.'

    def lam_phan(self, phan):
        for n in range(self.so_luu):
            self.go(phan, n)
            kq = self.luu()
            if not kq.get('ok'):
                self.loi.append(f'lưu {self.S["th"]}/{phan}: {kq}')
            time.sleep(self.nghi)

    def vao(self):
        return self.goi('vao', {'mssv': self.mssv, 'ma_phong': self.ma_phong})

    def cho_ca(self, han=900):
        het = time.time() + han
        while time.time() < het:
            x = self.vao()
            if not x.get('ok') or x.get('ca') or x.get('xong_het') or x.get('dang_lam'):
                return x
            time.sleep(3)
        return {'ok': False, 'loi': 'chờ ca quá lâu'}

    def lam_tn(self, x):
        nd = self.goi('mo_de', {'de': 'TN', 'phan': 'TN', 'ma': x['ma'], 'mssv': self.mssv})
        if not nd.get('ok'):
            self.loi.append(f'mở TN: {nd}')
            return False
        self.S = self.moi('TN', 'TN', 'TN', x['ca']['so'], x['ca']['de'])
        self.S['tn'] = {'ids': [c['id'] for c in nd['noi_dung']['cau']],
                        'lc': {c['id']: [l['k'] for l in c['lc']] for c in nd['noi_dung']['cau']}}
        self.lam_phan('TN')
        return self.nop()

    def lam_th(self, th, de, ma_A, ca=None, de_ca=None):
        nd = self.goi('mo_de', {'de': de, 'phan': 'A', 'ma': ma_A, 'mssv': self.mssv})
        if not nd.get('ok'):
            self.loi.append(f'mở A TH{th}: {nd}')
            return False
        self.S = self.moi(th, de, 'A', ca or '', de_ca or {})
        self.lam_phan('A')
        S = self.S
        S['t']['nop_A'] = S['t']['bat_dau_A'] + 900_000
        S['hash_A'] = hashlib.sha256(json.dumps(S['tl']['A'], ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
        S['giai_doan'] = 'cho_B'
        S['nk'].append({'t': S['t']['nop_A'], 'e': 'nop_A', 'd': S['hash_A'][:12]})
        ma_B = None
        for _ in range(40):
            kq = self.luu()
            ma_B = kq.get('ma_B')
            if ma_B or kq.get('thiet_bi_khac') or kq.get('chuyen_may'):
                break
            time.sleep(self.nghi)
        if not ma_B:
            self.loi.append(f'TH{th}: không nhận ma_B')
            return False
        ndB = self.goi('mo_de', {'de': de, 'phan': 'B', 'ma': ma_B, 'mssv': self.mssv})
        if not ndB.get('ok'):
            self.loi.append(f'mở B TH{th}: {ndB}')
            return False
        S['giai_doan'] = 'B'
        S['t']['bat_dau_B'] = S['t']['nop_A'] + 60_000
        S['nk'].append({'t': S['t']['bat_dau_B'], 'e': 'bat_dau_B', 'd': 'máy chủ mở'})
        self.lam_phan('B')
        return self.nop()

    def ca_y3(self, han_cho=900):
        """Trọn một ca Y3: vào (mã phòng) → chờ ca → TN → TH1 → TH2 → vào lại thấy xong_het."""
        x = self.cho_ca(han_cho)
        while x.get('ok') and x.get('ca') and not x.get('xong_het'):
            tiep = x.get('tiep')
            ok = self.lam_tn(x) if tiep == 'TN' else self.lam_th(tiep, x['ca']['de'][tiep], x['ma'], x['ca']['so'], x['ca']['de'])
            if not ok:
                break
            x = self.vao()
        if not x.get('xong_het'):
            self.loi.append(f'không tới xong_het: {x}')
        return not self.loi

    def bai_y6(self, th, de, ma_A):
        """Y6: thí sinh gõ mã A trên phiếu (mã thật của đợt)."""
        return self.lam_th(th, de, ma_A)


# ---------------------------------------------------------------- ghi kết quả
AN = {'the', 'ma', 'ma_B', 'ma_phong', 'ma_gt', 'muoi', 'ma_gt_bam', 'ma_bam'}


def gon(x, n=300):
    """Trả lời rút gọn để ghi lỗi: bỏ thẻ, vé, mã; cắt ngắn."""
    if isinstance(x, dict):
        x = {k: ('…' if k in AN else (v if not isinstance(v, (dict, list)) or len(json.dumps(v)) < 200 else '…')) for k, v in x.items()}
    s = json.dumps(x, ensure_ascii=False) if not isinstance(x, str) else x
    return s[:n]


class KetQua:
    def __init__(self, ma, ten):
        self.ma, self.ten, self.muc, self.t0, self.so_lieu = ma, ten, [], time.time(), {}

    def kiem(self, dk, mo_ta, tra_loi=None):
        self.muc.append([bool(dk), mo_ta, '' if dk else gon(tra_loi)])
        return bool(dk)

    def xong(self, loi=None):
        if loi:
            self.muc.append([False, 'lỗi khi chạy', str(loi)[:300]])
        return {'ma': self.ma, 'ten': self.ten, 'dat': bool(self.muc) and all(m[0] for m in self.muc),
                'muc': self.muc, 'so_lieu': self.so_lieu, 'giay': round(time.time() - self.t0, 1)}
