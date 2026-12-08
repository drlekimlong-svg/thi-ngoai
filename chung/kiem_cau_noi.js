// Tự kiểm cầu nối (chạy: node chung/kiem_cau_noi.js): 500 rồi 200 → ls_luu gửi lại một lần; ls_gt_tinh_hinh không gửi lại; 500 hai lần → báo lỗi mạng.
const assert = require('assert');
const kichBan = [];           // trạng thái trả về lần lượt
const goi = [];
const kho = () => { const m = {}; return {getItem: k => m[k] ?? null, setItem: (k, v) => { m[k] = String(v); }}; };
global.window = global; global.location = {pathname: '/thi-ngoai/y3/', search: '', origin: 'https://x'};
global.localStorage = kho(); global.sessionStorage = kho();
global.document = {readyState: 'complete', querySelectorAll: () => []};
global.CAU_HINH = {url: 'https://sb', khoa: 'k'};
global.fetch = (url, init) => { goi.push(url.split('/').pop()); const s = kichBan.shift() ?? 200;
  return Promise.resolve(new Response(JSON.stringify({ok: true, ten: url}), {status: s})); };
require(require('path').join(__dirname, 'cau_noi.js'));
(async () => {
  kichBan.push(500, 200); goi.length = 0;
  const x = await (await window.fetch('/api/luu', {method: 'POST', body: '{"phien":"p"}'})).json();
  assert.deepStrictEqual(goi, ['ls_luu', 'ls_luu']); assert.ok(x.ok);
  kichBan.push(503, 200); goi.length = 0;
  await window.fetch('/api/nop', {method: 'POST', body: '{}'}); assert.deepStrictEqual(goi, ['ls_nop', 'ls_nop']);
  kichBan.push(500); goi.length = 0;
  await assert.rejects(window.fetch('/api/tinh_hinh')); assert.deepStrictEqual(goi, ['ls_gt_tinh_hinh']);
  kichBan.push(500, 500); goi.length = 0;
  await assert.rejects(window.fetch('/api/mo_de', {method: 'POST', body: '{}'})); assert.deepStrictEqual(goi, ['ls_mo_de', 'ls_mo_de']);
  kichBan.push(400); goi.length = 0;
  await assert.rejects(window.fetch('/api/vao', {method: 'POST', body: '{}'})); assert.deepStrictEqual(goi, ['ls_vao']);
  console.log('cau_noi: 5/5 dat');
})().catch(e => { console.error('HONG', e); process.exit(1); });
