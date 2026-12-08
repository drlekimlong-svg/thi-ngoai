#!/usr/bin/env python3
"""Quét trước khi đẩy kho công khai thi-ngoai (gói L6). Chỉ thư viện chuẩn.

Chặn khi tệp sắp đẩy có:
  - chữ của đề, đáp án, barem, câu và đáp án trắc nghiệm Y3, Y6 (mẫu lấy lúc chạy từ Giam_thi_MAT và nguồn ngân hàng đề);
  - bản mã hóa đề của app USB, app giám khảo (mẫu base64), khối script ngan-hang có nội dung;
  - MSSV, họ tên sinh viên thật (ds_thi*.json, Quản lý THLS), số dạng MSSV;
  - mã trong Giam_thi_MAT (ma_bi_mat, ma_giam_khao) và Bai_lam/_ma_dot.json;
  - khóa bí mật: sb_secret_…, sbp_…, JWT service_role, nội dung tệp trong APP THI ONLINE/BI_MAT.
Phần trùng với đề chạy thử (00, 99), khung app, bảng giám thị thì bỏ qua (được phép công khai).
Chỉ in tên tệp, dòng và LOẠI trùng; không bao giờ in giá trị trùng.

  python quet_truoc_khi_day.py                  quét cây làm việc (tệp đã theo dõi + chưa theo dõi, trừ .gitignore)
  python quet_truoc_khi_day.py <tệp|thư mục>…   quét đúng các đường này
  python quet_truoc_khi_day.py --hook <remote>  (pre-push) quét mọi blob sắp đẩy, đọc ref từ stdin
  python quet_truoc_khi_day.py --tu_kiem        tự kiểm: mẫu từng loại phải bị bắt, đề chạy thử phải qua
Mã thoát: 0 sạch; 1 có trùng (không đẩy); 2 không nạp được nguồn mẫu (không đẩy).
"""
import ast
import base64
import bisect
import gzip
import html
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

KHO = Path(__file__).resolve().parent
GOC = KHO.parent  # K:\THỰC TẬP LÂM SÀNG\claude_Y6
Y3, Y6 = GOC / 'Y3_Thi_tren_may', GOC / 'Y6_Thi_tren_may'
NGUON_Y3 = GOC / 'Y3_De_thi_tinh_huong' / '_nguon'
NGUON_Y6 = GOC / 'Bo_tinh_huong_Ung_thu_dai_truc_trang' / 'De_thi_ca_nhan' / '_nguon'
BI_MAT = Path(r'K:\CLB NGOẠI KHOA\XQ BỤNG 2026-2027\APP THI ONLINE\BI_MAT')
QL_DB = GOC / 'Quan_ly_THLS' / 'du_lieu' / 'qlthls.sqlite3'

L_CHU, BUOC_CHU = 40, 20      # cửa sổ chữ đã chuẩn hóa: chép từ ~60 ký tự trở lên chắc chắn bị bắt
L_B64, BUOC_B64 = 48, 240     # mẫu base64: chép từ ~290 ký tự trở lên chắc chắn bị bắt
ANH = {'.png', '.jpg', '.jpeg', '.gif', '.ico', '.webp', '.woff', '.woff2', '.ttf', '.otf'}
BO_QUA_DIR = {'.git', '__pycache__', 'node_modules'}


def chuan_chu(s):
    """Chuẩn hóa để so chữ: bỏ \\uXXXX, thẻ HTML, thực thể; NFC, chữ thường; chỉ giữ các từ, cách nhau một dấu cách."""
    s = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)
    s = html.unescape(re.sub(r'<[^>]*>', ' ', s.replace('\\n', ' ')))
    return ' '.join(re.findall(r'[^\W_]+', unicodedata.normalize('NFC', s).lower()))


def chuan_ma(s):
    return re.sub(r'[^0-9A-Z]', '', str(s).upper())


def chuoi_json(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from chuoi_json(v)
    elif isinstance(x, list):
        for v in x:
            yield from chuoi_json(v)
    elif isinstance(x, str):
        yield x


def chuoi_py(p):
    """Mọi hằng chuỗi trong tệp .py (đọc bằng ast, không chạy)."""
    return [n.value for n in ast.walk(ast.parse(p.read_text('utf-8'))) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def doc_json(p):
    return json.loads(p.read_text('utf-8'))


def khoi_json(trang, id_):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % id_, trang, re.S)
    return json.loads(m.group(1)) if m else None


class Mau:
    """Các mẫu chặn, nạp lúc chạy từ tệp MẬT trên laptop; không ghi ra đâu."""

    def __init__(self):
        self.chu = {}       # cửa sổ chữ -> loại
        self.b64 = {}       # cửa sổ base64 -> loại
        self.mssv = set()
        self.ten = set()
        self.ma = set()     # mã đã chuẩn hóa
        self.bi_mat = []    # (giá trị, loại)
        self.dai = []       # (chuỗi tìm nguyên văn, loại)
        self.thieu = []     # nguồn bắt buộc không nạp được
        self.nap()

    # --- nạp ---
    def them_chu(self, s, loai):
        s = chuan_chu(s)
        n = len(s)
        if n < L_CHU:
            return
        for i in list(range(0, n - L_CHU + 1, BUOC_CHU)) + [n - L_CHU]:
            self.chu.setdefault(s[i:i + L_CHU], loai)

    def them_b64(self, s, loai):
        for m in re.finditer(r'[A-Za-z0-9+/]{%d,}' % (L_B64 * 4), s):
            r = m.group()
            for i in range(0, len(r) - L_B64 + 1, BUOC_B64):
                self.b64.setdefault(r[i:i + L_B64], loai)

    def them_json(self, p, loai, bat_buoc=False):
        if not p.exists():
            if bat_buoc:
                self.thieu.append(str(p))
            return
        for s in chuoi_json(doc_json(p)):
            if s.startswith('data:') and ';base64,' in s[:60]:
                self.them_b64(s, loai + ' (ảnh)')
            else:
                self.them_chu(s, loai)

    def bo_duoc_phep(self, chu):
        """Bỏ mẫu trùng với nội dung được công khai (đề chạy thử, khung app)."""
        s = chuan_chu(chu)
        for i in range(len(s) - L_CHU + 1):
            self.chu.pop(s[i:i + L_CHU], None)
        for m in re.finditer(r'[A-Za-z0-9+/]{%d,}' % L_B64, chu):
            r = m.group()
            for i in range(len(r) - L_B64 + 1):
                self.b64.pop(r[i:i + L_B64], None)

    def nap(self):
        cong_khai = []
        # chữ đề, đáp án, barem, trắc nghiệm
        for th, goc, nguon, mau_py in (('Y3', Y3, NGUON_Y3, 'y3_de_*.py'), ('Y6', Y6, NGUON_Y6, 'de_*.py')):
            mat = goc / 'Giam_thi_MAT'
            self.them_json(mat / 'noi_dung_de.json', f'chữ đề {th}', bat_buoc=True)
            self.them_json(mat / 'noi_dung_tn.json', f'câu trắc nghiệm {th}', bat_buoc=(th == 'Y3'))
            self.them_json(mat / 'dap_an_tn.json', f'đáp án trắc nghiệm {th}', bat_buoc=(th == 'Y3'))
            tep_py = sorted(nguon.glob(mau_py))
            if not tep_py:
                self.thieu.append(str(nguon / mau_py))
            for p in tep_py:
                loai = f'đáp án, barem {th}' if p.stem.endswith('_dap_an') else f'chữ đề {th}'
                for s in chuoi_py(p):
                    self.them_chu(s, loai)
            # app USB thật: chỉ đề mã hóa (du-lieu.de) và ngân hàng TN là bí mật; phông, chú giải… là khung app, được công khai
            for p in sorted((goc / 'USB_thi_sinh').glob('*.html')):
                t = p.read_text('utf-8', 'ignore')
                dl = khoi_json(t, 'du-lieu') or {}
                nh = re.search(r'<script id=.ngan-hang[^>]*>(.*?)</script>', t, re.S)
                self.them_b64(json.dumps(dl.get('de', {})) + (nh.group(1) if nh else ''), f'bản mã hóa đề, đáp án {th}')
                cong_khai.append(json.dumps({k: v for k, v in dl.items() if k not in ('de', 'mssv', 'giam_thi')}))
                self.dai += [(x, 'MSSV dạng băm (du-lieu.mssv)') for x in (dl.get('mssv') or {}).get('ds', [])]
                self.dai += [(str(x), 'băm mã giám thị gốc (du-lieu.giam_thi)') for x in (dl.get('giam_thi') or {}).values() if len(str(x)) >= 16]
            for p in sorted((goc / 'Giam_khao').glob('*.html')):
                self.them_b64(p.read_text('utf-8', 'ignore'), f'bản mã hóa đề, đáp án {th}')
        # được công khai: đề chạy thử, khung app, bảng giám thị, phông chữ của app thật
        for chu in cong_khai:
            self.bo_duoc_phep(chu)
        for goc in (Y3, Y6):
            for p in (list((goc / 'Giam_thi_MAT').glob('*_chay_thu.json')) + list((goc / 'USB_chay_thu').glob('*.html'))
                      + [goc / '_nguon' / t for t in ('app_mau.html', 'bang_giam_thi.html', 'hien_thi_de.py', 'de_thu_nghiem.py')]):
                if p.exists():
                    chu = p.read_text('utf-8', 'ignore')
                    self.bo_duoc_phep(chu)
                    if p.suffix == '.json':  # chuỗi JSON có thể chứa \n, \" … : bỏ cả từng chuỗi đã giải
                        for s in chuoi_json(json.loads(chu)):
                            self.bo_duoc_phep(s)
        # MSSV, họ tên; mã
        for thu_muc, con, tep in os.walk(GOC):
            d = Path(thu_muc)
            con[:] = [x for x in con if x not in BO_QUA_DIR and d / x != KHO]
            for t in tep:
                p = d / t
                try:
                    if d.name == 'Giam_thi_MAT' and t.startswith('ds_thi') and t.endswith('.json'):
                        for k, v in doc_json(p).items():
                            self.mssv.add(str(k))
                            self.them_ten(v.get('ho_ten') if isinstance(v, dict) else None)
                    elif (d.name == 'Giam_thi_MAT' and t in ('ma_bi_mat.json', 'ma_giam_khao.json')) or (d.name == 'Bai_lam' and t == '_ma_dot.json'):
                        self.them_ma(doc_json(p))
                except (ValueError, OSError, AttributeError):
                    self.thieu.append(str(p))
        if QL_DB.exists():
            try:
                c = sqlite3.connect(QL_DB.resolve().as_uri() + '?mode=ro', uri=True)
                for mssv, ten in c.execute('select mssv, ho_ten from sinh_vien'):
                    self.mssv.add(str(mssv).strip())
                    self.them_ten(ten)
                c.close()
            except sqlite3.Error:
                self.thieu.append(str(QL_DB))
        if not self.mssv:
            self.thieu.append('ds_thi.json (MSSV)')
        if not self.ma:
            self.thieu.append('ma_bi_mat.json (mã)')
        # khóa bí mật trong BI_MAT
        for p in sorted(BI_MAT.glob('*')) if BI_MAT.exists() else []:
            chu = p.read_text('utf-8', 'ignore')
            try:
                d = json.loads(chu)
            except ValueError:
                d = None
            if isinstance(d, dict):
                for k, v in d.items():
                    if k in ('khoa_bi_mat',) or k.startswith('pin'):
                        self.bi_mat.append((str(v), 'khóa bí mật, PIN (BI_MAT)'))
                    elif k == 'vai_tu_xa':
                        self.bi_mat += [(s, 'khóa bí mật, PIN (BI_MAT)') for s in chuoi_json(v) if len(s) >= 6 and re.search(r'\d', s)]
            else:
                self.bi_mat += [(t, 'khóa bí mật, PIN (BI_MAT)') for t in re.findall(r'[A-Za-z0-9_\-.]+', chu) if len(t) >= 6 and re.search(r'\d', t)]
        if not any(v for v, _ in self.bi_mat if len(v) > 30):
            self.thieu.append(str(BI_MAT / 'du_an_thu.json (khoa_bi_mat)'))
        self.bi_mat = [(v, l) for v, l in self.bi_mat if v]
        self.re_ten = re.compile('(?<!\\w)(?:' + '|'.join(sorted(map(re.escape, self.ten), key=len, reverse=True)) + ')(?!\\w)') if self.ten else None
        self.re_ma = re.compile('(?<![A-Za-z0-9])(?:' + '|'.join('[-\\s]?'.join(map(re.escape, m)) for m in sorted(self.ma, key=len, reverse=True)) + ')(?![A-Za-z0-9])', re.I) if self.ma else None
        ngan = [re.escape(v) for v, _ in self.bi_mat if len(v) < 16]
        self.re_pin = re.compile('(?<![A-Za-z0-9])(?:' + '|'.join(ngan) + ')(?![A-Za-z0-9])') if ngan else None
        self.dai += [(v, l) for v, l in self.bi_mat if len(v) >= 16]

    def them_ten(self, ten):
        t = chuan_chu(ten or '')
        if len(t) >= 8 and ' ' in t:
            self.ten.add(t)

    def them_ma(self, d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k not in ('tao_luc', 'dung_cho'):
                    self.them_ma(v)
        elif isinstance(d, list):
            for v in d:
                self.them_ma(v)
        elif isinstance(d, str) and 6 <= len(chuan_ma(d)) <= 12:
            self.ma.add(chuan_ma(d))

    # --- quét ---
    def quet(self, chu):
        """Trả tập (dòng, loại). Không trả giá trị trùng."""
        kq = set()
        dau_dong = [0] + [m.end() for m in re.finditer('\n', chu)]

        def dong(i):
            return bisect.bisect_right(dau_dong, i)

        for m in re.finditer(r'(?<!\d)\d{10}(?!\d)', chu):
            if m.group() in self.mssv:
                kq.add((dong(m.start()), 'MSSV thật'))
            elif m.group()[0] == '2' and m.group() != '2147483647':
                kq.add((dong(m.start()), 'số dạng MSSV (10 chữ số)'))
        if self.re_ma:
            kq |= {(dong(m.start()), 'mã trong Giam_thi_MAT') for m in self.re_ma.finditer(chu)}
        if self.re_pin:
            kq |= {(dong(m.start()), 'khóa bí mật, PIN (BI_MAT)') for m in self.re_pin.finditer(chu)}
        for v, loai in self.dai:
            i = chu.find(v)
            while i >= 0:
                kq.add((dong(i), loai))
                i = chu.find(v, i + 1)
        for m in re.finditer(r'sb_secret_[A-Za-z0-9_\-]{10,}', chu):
            kq.add((dong(m.start()), 'khóa bí mật sb_secret_'))
        for m in re.finditer(r'sbp_[0-9a-fA-F]{20,}', chu):
            kq.add((dong(m.start()), 'mã truy cập sbp_'))
        for m in re.finditer(r'eyJ[A-Za-z0-9_\-]{5,}\.(eyJ[A-Za-z0-9_\-]{5,})\.[A-Za-z0-9_\-]{10,}', chu):
            try:
                tai = json.loads(base64.urlsafe_b64decode(m.group(1) + '=' * (-len(m.group(1)) % 4)))
            except ValueError:
                continue
            if isinstance(tai, dict) and tai.get('role') == 'service_role':
                kq.add((dong(m.start()), 'JWT service_role'))
        for m in re.finditer(r'<script[^>]*id=["\']ngan-hang["\'][^>]*>\s*[^<\s]', chu):
            kq.add((dong(m.start()), 'khối ngân hàng đề (ngan-hang)'))
        for m in re.finditer(r'[A-Za-z0-9+/]{%d,}' % L_B64, chu):
            r = m.group()
            for i in range(len(r) - L_B64 + 1):
                loai = self.b64.get(r[i:i + L_B64])
                if loai:
                    kq.add((dong(m.start() + i), loai))
                    break
        # chữ đã chuẩn hóa: chuẩn hóa từng dòng, nối lại, nhớ chỗ bắt đầu của từng dòng
        dong_chu = [chuan_chu(x) for x in chu.split('\n')]
        dau, n = [], 0
        for x in dong_chu:
            dau.append(n)
            n += len(x) + 1
        s = ' '.join(dong_chu)
        for i in range(len(s) - L_CHU + 1):
            loai = self.chu.get(s[i:i + L_CHU])
            if loai:
                kq.add((bisect.bisect_right(dau, i), loai))
        if self.re_ten:
            kq |= {(bisect.bisect_right(dau, m.start()), 'họ tên sinh viên') for m in self.re_ten.finditer(s)}
        return kq


def mo_chu(ten, b):
    """Bytes -> chữ để quét; None nếu là nhị phân không đọc được (chặn); '' nếu là ảnh, phông (bỏ qua)."""
    if Path(ten).suffix.lower() in ANH:
        return ''
    for dau in (b'plnd', b''):  # tệp .seb không mật khẩu: 'plnd' + gzip
        if b[len(dau):len(dau) + 2] == b'\x1f\x8b' and b.startswith(dau):
            try:
                b = gzip.decompress(b[len(dau):])
            except OSError:
                return None
    if b[:4] == b'PK\x03\x04':
        try:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                return '\n'.join(z.read(n).decode('utf-8', 'ignore') for n in z.namelist())
        except zipfile.BadZipFile:
            return None
    if b'\0' in b[:8000]:
        return None
    return b.decode('utf-8', 'replace')


def git(*a, du_lieu=None):
    r = subprocess.run(['git', *a], cwd=KHO, input=du_lieu, capture_output=True)
    if r.returncode:
        raise SystemExit(f'git {a[0]} lỗi: {r.stderr.decode("utf-8", "replace").strip()}')
    return r.stdout


def tep_cay_lam_viec():
    ds = git('ls-files', '-co', '--exclude-standard', '-z').decode('utf-8').split('\0')
    for t in filter(None, ds):
        p = KHO / t
        if p.is_file():
            yield t, p.read_bytes()


def tep_duong(ds):
    for x in ds:
        p = Path(x)
        for q in ([p] if p.is_file() else sorted(q for q in p.rglob('*') if q.is_file() and not BO_QUA_DIR & set(q.parts))):
            yield str(q), q.read_bytes()


def tep_sap_day(remote):
    """Mọi blob mới trong các commit sắp đẩy (cả lịch sử, không chỉ cây cuối)."""
    duong = {}
    for dong in sys.stdin.read().splitlines():
        phan = dong.split()
        if len(phan) != 4 or set(phan[1]) == {'0'}:
            continue  # dòng lạ hoặc xóa nhánh
        for x in git('rev-list', '--objects', phan[1], '--not', f'--remotes={remote}').decode('utf-8').splitlines():
            oid, _, ten = x.partition(' ')
            if ten:
                duong.setdefault(oid, ten)
    if not duong:
        return
    ra = git('cat-file', '--batch', du_lieu=''.join(o + '\n' for o in duong).encode())
    i = 0
    while i < len(ra):
        j = ra.index(b'\n', i)
        oid, kieu, co = ra[i:j].decode().split()
        noi = ra[j + 1:j + 1 + int(co)]
        i = j + 1 + int(co) + 1
        if kieu == 'blob':
            yield duong[oid], noi


def chay(mau, cac_tep):
    so_tep, loi = 0, []
    for ten, b in cac_tep:
        so_tep += 1
        chu = mo_chu(ten, b)
        if chu is None:
            loi.append((ten, 0, 'tệp nhị phân không quét được'))
            continue
        loi += [(ten, d, l) for d, l in mau.quet(chu)]
    return so_tep, sorted(set(loi))


def in_ket_qua(so_tep, loi):
    if not loi:
        print(f'Quét {so_tep} tệp: sạch.')
        return 0
    print(f'DỪNG: {len(loi)} chỗ trùng trong {len({t for t, _, _ in loi})} tệp (không in giá trị):')
    theo_tep = {}
    for t, d, l in loi:
        theo_tep.setdefault(t, []).append((d, l))
    for t, ds in theo_tep.items():
        for d, l in ds[:20]:
            print(f'  {t}:{d}  {l}')
        if len(ds) > 20:
            print(f'  {t}: … và {len(ds) - 20} chỗ nữa')
    return 1


def tu_kiem(mau):
    """Mỗi loại mẫu phải bị bắt; đề chạy thử, khung app phải sạch. Chỉ in tên loại."""
    de = doc_json(Y3 / 'Giam_thi_MAT' / 'noi_dung_de.json')
    th = next(iter(de.values()))['A']['tinh_huong']
    ma = doc_json(Y3 / 'Giam_thi_MAT' / 'ma_bi_mat.json')['giam_thi']
    b64 = max(re.findall(r'[A-Za-z0-9+/]{2000,}', (Y3 / 'USB_thi_sinh' / 'Thi_tinh_huong_Y3.html').read_text('utf-8', 'ignore')), key=len)
    da = next(s for s in chuoi_py(sorted(NGUON_Y6.glob('de_*_dap_an.py'))[0]) if len(chuan_chu(s)) > 120)
    dl = khoi_json((Y3 / 'USB_thi_sinh' / 'Thi_tinh_huong_Y3.html').read_text('utf-8'), 'du-lieu')
    can = {
        'chữ đề Y3': json.dumps({'x': th[200:400]}),                     # dạng \uXXXX như json.dumps
        'đáp án, barem Y6': '<p>' + html.escape(da[:200]) + '</p>',
        'MSSV thật': 'mssv=' + sorted(mau.mssv)[0] + ';',
        'mã trong Giam_thi_MAT': f'const m = "{ma.lower()}";',
        'khóa bí mật sb_secret_': 'k = "sb_secret_' + 'A1b2C3d4E5' * 3 + '"',
        'bản mã hóa đề, đáp án Y3': 'x="' + b64[5000:5600] + '"',
        'khóa bí mật, PIN (BI_MAT)': next(v for v, _ in mau.bi_mat if len(v) > 30),
        'họ tên sinh viên': 'Thí sinh: ' + sorted(mau.ten)[0].upper(),
        'MSSV dạng băm (du-lieu.mssv)': json.dumps({'mssv': dl['mssv']}),
        'băm mã giám thị gốc (du-lieu.giam_thi)': json.dumps({'giam_thi': dl['giam_thi']}),
    }
    hong = 0
    for loai, chu in can.items():
        thay = {l for _, l in mau.quet(chu)}
        ok = loai in thay
        hong += not ok
        print(f'  {"đạt " if ok else "HỎNG"}  bắt {loai}')
    for th in ('Y3', 'Y6'):
        dl = khoi_json((KHO.parent / f'{th}_Thi_tren_may' / 'USB_thi_sinh' / f'Thi_tinh_huong_{th}.html').read_text('utf-8'), 'du-lieu')
        thay = sorted({l for _, l in mau.quet(json.dumps({'font': dl.get('font'), 'chu_giai': dl.get('chu_giai')}))})
        hong += bool(thay)
        print(f'  {"đạt " if not thay else "HỎNG"}  phông, chú giải của app USB thật {th} sạch' + (f' (thấy: {", ".join(thay)})' if thay else ''))
    for ten, p in (('đề chạy thử Y3', Y3 / 'Giam_thi_MAT' / 'noi_dung_de_chay_thu.json'), ('app chạy thử Y3', Y3 / 'USB_chay_thu' / 'Chay_thu_may_Y3.html'),
                   ('app chạy thử Y6', Y6 / 'USB_chay_thu' / 'Chay_thu_may_Y6.html'), ('bảng giám thị Y3', Y3 / '_nguon' / 'bang_giam_thi.html')):
        # app USB chạy thử có sẵn khối ngan-hang (đề thử) và MSSV mẫu: chỉ đòi sạch chữ đề, đáp án, bản mã
        thay = sorted({l for _, l in mau.quet(p.read_text('utf-8', 'ignore')) if l.startswith(('chữ đề', 'đáp án', 'câu trắc', 'bản mã'))})
        ok = not thay
        hong += not ok
        print(f'  {"đạt " if ok else "HỎNG"}  {ten} sạch đề, đáp án' + ('' if ok else f' (thấy: {", ".join(thay)})'))
    print('Tự kiểm: ' + ('đạt.' if not hong else f'{hong} mục HỎNG.'))
    return 1 if hong else 0


def main(a):
    mau = Mau()
    if mau.thieu:
        print('DỪNG: không nạp được nguồn mẫu (thiếu hoặc hỏng):')
        for t in mau.thieu:
            print('  ' + t)
        return 2
    if a[:1] == ['--tu_kiem']:
        return tu_kiem(mau)
    if a[:1] == ['--hook']:
        return in_ket_qua(*chay(mau, tep_sap_day(a[1] if len(a) > 1 else 'origin')))
    return in_ket_qua(*chay(mau, tep_duong(a) if a else tep_cay_lam_viec()))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
