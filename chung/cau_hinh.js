/* Cấu hình dự án Supabase cho Y3, Y6. Chọn bằng ?du_an=thu hoặc ?du_an=that (như XQ).
   Không ghi: dùng dự án thật; riêng khi dự án thật chưa điền thì dùng dự án thử.
   Chỉ để khóa CÔNG KHAI (sb_publishable_…). TUYỆT ĐỐI không dán khóa bí mật (sb_secret_…) vào đây. */
(function () {
  var CH = {
    thu: {url: 'https://jcyscxggjlsnlmjxtqrn.supabase.co', khoa: 'sb_publishable_5M9lZXfHG7KaLEl4242KeQ_d8UM3KN0'},
    // Dự án thật của XQ: điền khi có (chạy lại ls_1000→ls_1003 trên dự án đó trước).
    that: {url: '', khoa: ''}
  };
  var q = new URLSearchParams(location.search).get('du_an');
  var ten = q === 'thu' || q === 'that' ? q : (CH.that.url ? 'that' : 'thu');
  window.CAU_HINH = {ten: ten, url: CH[ten].url, khoa: CH[ten].khoa};
})();
