/* Cầu nối app thi, bảng giám thị Y3, Y6 với Supabase (đặc tả L0 mục 6). Nạp sau cau_hinh.js, trước mã app.
   App vẫn gọi fetch('/api/<tên>') như với máy chủ laptop; ở đây đổi thành POST /rest/v1/rpc/ls_<tên> thân {d: …}.
   Mã app (thẻ <script type="text/plain" data-cho-dot>) chỉ chạy sau khi ls_chao điền #dot-thi. Không tải thư viện ngoài. */
(function () {
  'use strict';
  window.THI_TREN_MANG = true;
  var CH = window.CAU_HINH || {};
  var m = location.pathname.match(/\/(y3|y6)\//i);
  var DOI_TUONG = m ? m[1].toUpperCase() : '';
  var GT = {dang_nhap: 1, tinh_hinh: 1, mo_ca: 1, dong_ca: 1, mo_B: 1, tu_dong_B: 1, doi_ma_phong: 1, tong_ket: 1, khoa_dot: 1};   // hàm giám thị: ls_gt_<tên>, gửi kèm thẻ

  function nho(kho, k, v) {   // đọc (v bỏ trống) hoặc ghi sessionStorage/localStorage; trình duyệt chặn lưu thì bỏ qua
    try { if (v === undefined) return window[kho].getItem(k) || ''; window[kho].setItem(k, v); } catch (e) {}
    return '';
  }
  var q = new URLSearchParams(location.search).get('dot');
  if (q) nho('sessionStorage', 'ls_dot:' + DOI_TUONG, q);
  var DOT = q || nho('sessionStorage', 'ls_dot:' + DOI_TUONG);
  var KHOA_THE = 'ls_the_gt:' + DOI_TUONG;

  var tbTam = '';
  function thietBi() {   // 16 hex, một mã cho mỗi trình duyệt (chung khóa với trang kiểm tra máy)
    var v = nho('localStorage', 'ls_thiet_bi');
    if (/^[0-9a-f]{16}$/.test(v)) return v;
    v = tbTam || Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(8)), function (x) { return (x + 256).toString(16).slice(1); }).join('');
    tbTam = v; nho('localStorage', 'ls_thiet_bi', v);
    return v;
  }

  var traVe = function (x) { return new Response(JSON.stringify(x), {status: 200, headers: {'Content-Type': 'application/json'}}); };
  var goc = window.fetch.bind(window);

  // Hàm chịu được gửi lại (L1): quá tải thì Supabase trả 500 (hết giờ câu lệnh) hoặc 503; thử lại một lần sau 0,3–1,5 giây ngẫu nhiên
  // để cả phòng không cùng dội lại một lúc. Hàm khác (giám thị…) và lỗi khác: báo ngay như mất kết nối.
  var GUI_LAI = {ls_vao: 1, ls_mo_de: 1, ls_luu: 1, ls_nop: 1};
  function goiHam(ten, d, init, lan) {
    init = init || {};
    return goc(CH.url + '/rest/v1/rpc/' + ten, {method: 'POST', cache: 'no-store', signal: init.signal, keepalive: !!init.keepalive,
      headers: {'Content-Type': 'application/json', apikey: CH.khoa}, body: JSON.stringify({d: d})})
      .then(function (r) {
        if ((r.status === 500 || r.status === 503) && GUI_LAI[ten] && !lan)
          return new Promise(function (xong) { setTimeout(xong, 300 + Math.random() * 1200); })
            .then(function () { return goiHam(ten, d, init, 1); });
        if (!r.ok) throw new TypeError('Máy chủ thi trả lỗi ' + r.status);   // app coi như mất kết nối và thử lại
        return r.json();
      });
  }

  window.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    if (url.indexOf(location.origin + '/api/') === 0) url = url.slice(location.origin.length);
    if (url.indexOf('/api/') !== 0) return goc(input, init);
    var ten = url.slice(5).split(/[?#]/)[0];
    if (ten === 'nap_ds') return Promise.resolve(traVe({ok: false, loi: ['Nạp danh sách ở trang chuẩn bị trên laptop rồi Đưa lên mạng.']}));
    var d = {};
    if (init && typeof init.body === 'string') { try { d = JSON.parse(init.body) || {}; } catch (e) {} }
    d.thiet_bi = thietBi(); d.doi_tuong = DOI_TUONG;
    if (DOT) d.dot = DOT;
    if (GT[ten]) d.the = nho('sessionStorage', KHOA_THE);
    return goiHam('ls_' + (GT[ten] ? 'gt_' : '') + ten, d, init).then(function (x) {
      if (ten === 'dang_nhap' && x && x.ok && x.the) nho('sessionStorage', KHOA_THE, x.the);
      if (x && x.thiet_bi_khac) manChan();
      return traVe(x);
    });
  };

  // Màn chắn khi bài của MSSV này đang ở thiết bị khác (đặc tả 4.4). Nút phát sự kiện ls:lay_lai, app mở hộp "lấy lại bài".
  function manChan() {
    if (document.getElementById('ls-man-chan')) return;
    var d = document.createElement('div');
    d.id = 'ls-man-chan';
    d.style.cssText = 'position:fixed;inset:0;z-index:1000;background:rgba(20,25,32,.75);display:flex;align-items:center;justify-content:center;font:16px/1.5 "Segoe UI",Arial,sans-serif';
    d.innerHTML = '<div style="background:#fff;max-width:560px;margin:16px;padding:22px 26px;border-radius:10px;border-top:6px solid #c62828">' +
      '<h2 style="margin:0 0 10px;font-size:20px;color:#c62828">Máy này chưa được phép làm bài của MSSV này</h2>' +
      '<p>Mời giám thị bấm “lấy lại bài đang làm từ máy chủ” và nhập mã giám thị.</p>' +
      '<p style="text-align:right;margin:16px 0 0"><button type="button" style="font:inherit;font-weight:600;background:#0a58a8;color:#fff;border:0;border-radius:6px;padding:9px 16px;cursor:pointer">' +
      'Giám thị: lấy lại bài đang làm từ máy chủ</button></p></div>';
    d.querySelector('button').onclick = function () { d.remove(); window.dispatchEvent(new Event('ls:lay_lai')); };
    document.body.appendChild(d);
  }

  function daiDo(chu) {
    var d = document.createElement('div');
    d.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:1000;background:#c62828;color:#fff;padding:12px 16px;text-align:center;font:600 17px/1.4 "Segoe UI",Arial,sans-serif';
    d.textContent = chu;
    document.body.appendChild(d);
  }

  // Điền #dot-thi bằng ls_chao rồi chạy mã app theo đúng thứ tự (thẻ script tạo mới thì trình duyệt mới chạy).
  function chayApp() {
    var cho = document.querySelectorAll('script[data-cho-dot]');
    if (!cho.length) return;   // bảng giám thị: không có mã chờ
    if (!CH.url) return daiDo('Chưa cài địa chỉ máy chủ thi (chung/cau_hinh.js).');
    var lan = 0;
    (function thu() {
      var hd = new AbortController(), h = setTimeout(function () { hd.abort(); }, 10000);
      var d = {doi_tuong: DOI_TUONG, thiet_bi: thietBi()};
      if (DOT) d.dot = DOT;
      goiHam('ls_chao', d, {signal: hd.signal}).then(function (x) {
        clearTimeout(h);
        if (!x || !x.may_chu_thi) return daiDo((x && x.loi) || 'Máy chủ thi trả lời không đúng. Báo giám thị.');
        if (x.da_khoa) return daiDo(x.loi);   // giám thị đã khóa đợt (16/12): không chạy app
        if (x.dot_thi) document.getElementById('dot-thi').textContent = JSON.stringify(x.dot_thi);
        Array.prototype.forEach.call(cho, function (s) {
          var n = document.createElement('script');
          n.textContent = s.textContent;
          s.parentNode.replaceChild(n, s);
        });
      }, function () {
        clearTimeout(h);
        if (++lan < 3) setTimeout(thu, 1500 * lan);
        else daiDo('Chưa nối được máy chủ thi, kiểm tra Wi-Fi rồi tải lại trang.');
      });
    })();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chayApp);
  else chayApp();
})();
