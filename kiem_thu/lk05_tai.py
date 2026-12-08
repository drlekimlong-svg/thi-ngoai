"""LK05: tải N máy một ca Y3 trên xq2627-thu; đo thân yêu cầu tối đa Supabase nhận được.

Mỗi máy: vào gần cùng lúc (rải 0–3 giây), nửa vào trước khi mở ca; TN → TH1 → TH2; lưu mỗi 2,5 giây; nộp kèm PDF 75 KB.
Giám thị hỏi bảng mỗi 5 giây. Đạt: không lỗi HTTP, không mất bài (N × 3 bài, đúng mã), p95 mỗi hàm < 1 giây.
Không chạy ngày XQ thực hành 15, 17, 19/12.
"""
import random
import threading
import time

from chung import DotGia, KetQua, MayChuMang, Supabase, ThiSinh, keo_ve

NGAY_CAM = {(12, 15), (12, 17), (12, 19)}


def thong_ke(do):
    ra = {}
    for ten, ds in sorted(do.items()):
        g = sorted(x[0] for x in ds)
        ra[ten] = {'so': len(g), 'loi_http': sum(1 for x in ds if not 200 <= x[1] < 300), 'p50': round(g[len(g) // 2], 3),
                   'p95': round(g[min(len(g) - 1, int(len(g) * 0.95))], 3), 'cham_nhat': round(g[-1], 3), 'than_lon_nhat_kb': round(max(x[2] for x in ds) / 1024, 1)}
    return ra


def do_than(sb, k):
    """Gửi ls_chao kèm phần đệm lớn dần; ghi cỡ lớn nhất được nhận."""
    nhan, tu_choi, toc = 0, None, None
    for mb in (0.4, 1, 2, 4):  # 08/12 đã thử tới 16 MB vẫn nhận
        t0 = time.perf_counter()
        ma, chu = sb.tho('POST', '/rest/v1/rpc/ls_chao', {'d': {'doi_tuong': 'Y3', 'dem': 'x' * int(mb * 1024 * 1024)}})
        if 200 <= ma < 300:
            nhan = mb
            if mb == 1:
                toc = 1024 / (time.perf_counter() - t0)  # KB/giây tải lên từ máy chạy phép kiểm
        else:
            tu_choi = f'{mb} MB: HTTP {ma} {chu[:120]}'
            break
    k.so_lieu['than_toi_da_nhan_MB'] = nhan
    k.so_lieu['than_bi_tu_choi'] = tu_choi or f'không (tới {nhan} MB vẫn nhận)'
    k.so_lieu['tai_len_KB_giay'] = round(toc or 0, 1)
    k.kiem(nhan >= 1, 'Supabase nhận thân yêu cầu ≥ 1 MB (nộp bài + PDF ~400 KB cần)', tu_choi)
    return toc


def lk05(sb, dang_ky, ngu_canh, so_may=50, so_luu=12, nghi=2.5):
    k = KetQua('LK05', f'Tải {so_may} máy một ca Y3: vào gần cùng lúc, TN → TH1 → TH2, lưu mỗi {nghi} giây, nộp kèm PDF 75 KB')
    if (time.localtime().tm_mon, time.localtime().tm_mday) in NGAY_CAM:
        k.kiem(False, 'hôm nay là ngày XQ thực hành (15, 17, 19/12): không chạy tải')
        return k.xong()
    s5 = Supabase()  # đo riêng phép tải
    s5.tra_loi = sb.tra_loi
    toc = do_than(s5, k) or 1e9
    s5.do.clear()
    dot = DotGia('Y3', so_may).dua_len(sb)
    dang_ky.append(dot)
    gt = MayChuMang(s5, dot.ma_dot, 'Y3')
    ma_phong = dot.ma_phong(gt)
    ts = [ThiSinh(MayChuMang(s5, dot.ma_dot, 'Y3'), dot, m, t, f'{i + 1:02d}', thiet_bi=f'{0x5000 + i:016x}', ma_phong=ma_phong,
                  nghi=nghi, so_luu=so_luu) for i, (m, t, _) in enumerate(dot.ts)]
    rng = random.Random(1)

    def mot_may(x):
        time.sleep(rng.uniform(0, 3))
        try:
            x.ca_y3(600)
        except Exception as e:  # một máy lỗi không dừng cả phép tải
            x.loi.append(f'ngoại lệ: {e!r}')

    dung = threading.Event()
    bang = {'lan': 0, 'loi': 0}

    def giam_thi():
        while not dung.wait(5):
            x = gt.goi('tinh_hinh')
            bang['lan'] += 1
            bang['loi'] += not x.get('ok')

    t0 = time.time()
    luong = [threading.Thread(target=mot_may, args=(x,)) for x in ts]
    lg = threading.Thread(target=giam_thi)
    lg.start()
    for l in luong[:so_may // 2]:
        l.start()
    time.sleep(5)
    gt.goi('mo_ca', {'de1': dot.de[0], 'de2': dot.de[-1]})
    for l in luong[so_may // 2:]:
        l.start()
    for l in luong:
        l.join()
    dung.set()
    lg.join()
    k.so_lieu['giay'] = round(time.time() - t0, 1)
    tk = thong_ke(s5.do)
    k.so_lieu['ham'] = tk
    k.so_lieu['mat_ket_noi_da_thu_lai'] = dict(s5.loi_mang)
    k.so_lieu['bang_giam_thi'] = bang
    loi_ts = [(x.mssv, x.loi[:2]) for x in ts if x.loi]
    k.kiem(not loi_ts, f'{so_may} máy đi trọn ca không lỗi', loi_ts[:5])
    k.kiem(all(v['loi_http'] == 0 for v in tk.values()), 'không lời gọi nào lỗi HTTP', {t: v['loi_http'] for t, v in tk.items() if v['loi_http']})
    k.kiem(bang['lan'] > 0 and bang['loi'] == 0, f'bảng giám thị hỏi {bang["lan"]} lần không lỗi', bang)
    import tempfile
    with tempfile.TemporaryDirectory() as tam:
        so, _, dau = keo_ve(sb, dot.ma_dot, tam)
    k.kiem(so == so_may * 3, f'kéo về đủ {so_may * 3} bài (không mất bài)', {'so_bai': so})
    ma = {(x.mssv, th): kq.get('ma') for x in ts for th, kq in x.da_nop.items()}
    k.kiem(len(ma) == so_may * 3 and all(ma.values()), 'mỗi máy nhận đủ ba mã xác thực', {'so_ma': len(ma)})
    for ten, v in tk.items():
        nguong = round(1.0 + v['than_lon_nhat_kb'] / toc, 2)  # 1 giây phía máy chủ + thời gian tải thân lên từ laptop này
        k.kiem(v['p95'] < nguong, f'{ten}: p95 {v["p95"]} giây < {nguong} (chậm nhất {v["cham_nhat"]} giây, {v["so"]} lần)', v)
    return k.xong()
