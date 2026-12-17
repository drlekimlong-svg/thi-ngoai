// Tự kiểm cầu nối (chạy: node chung/kiem_cau_noi.js). Hai đợt mở song song: hiện nút chọn nhóm, chọn rồi gửi đúng đợt, vào nhầm thì chỉ sang nhóm đúng. 500 rồi 200 → ls_luu gửi lại một lần; ls_gt_tinh_hinh không gửi lại; 500 hai lần → báo lỗi mạng.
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
// Một trang giả: chạy cau_noi.js trong ngữ cảnh riêng; chao(d) trả lời ls_chao, trả về {body, goi, dotThi, chay(), fetch}.
function trang(duong, chao, kho0 = {}) {
  const nut = () => { const e = {style: {}, con: [], appendChild(x) { this.con.push(x); }, focus() {}, remove() {},
    querySelector(q) { return this.con.find(x => x.tag === q) || null; }}; return e; };
  const t = {body: nut(), goi: [], dotThi: {textContent: ''}, daChay: 0, loc: {href: 'https://x' + duong}};
  const u = new URL(t.loc.href), ss = {...kho0};
  const bang = /giam-thi/.test(duong);
  const s = {textContent: 'app', parentNode: {replaceChild() { t.daChay++; }}};
  const g = {CAU_HINH: {url: 'https://sb', khoa: 'k'}, URL, URLSearchParams, Response, AbortController, setTimeout, clearTimeout, crypto, Math, String, JSON, Array, Promise,
    Event: class {}, sessionStorage: {getItem: k => ss[k] ?? null, setItem: (k, v) => { ss[k] = String(v); }}, localStorage: kho(),
    location: {pathname: u.pathname, search: u.search, origin: 'https://x', get href() { return t.loc.href; }, set href(v) { t.loc.href = v; t.chuyen = v; }},
    document: {readyState: 'complete', body: t.body, createElement: tag => Object.assign(nut(), {tag}), querySelectorAll: () => (bang ? [] : [s]),
      getElementById: id => (id === 'dot-thi' ? t.dotThi : t.body.con.find(x => x.id === id) || null)},
    fetch: (url, init) => { const ten = url.split('/').pop(), d = JSON.parse(init.body).d; t.goi.push([ten, d]);
      return Promise.resolve(new Response(JSON.stringify(ten === 'ls_chao' ? chao(d) : t.traLoi || {ok: true}))); }};
  g.window = g; g.window.dispatchEvent = () => {}; t.g = g; t.ss = ss;
  require('vm').runInNewContext(require('fs').readFileSync(require('path').join(__dirname, 'cau_noi.js'), 'utf8'), g);
  return t;
}
const cho = () => new Promise(r => setTimeout(r, 20));
const NHIEU = [{ma_dot: 'AB1', bo_mon: 'TỔ BỘ MÔN NGOẠI – BV. AN BÌNH'}, {ma_dot: 'ND1', bo_mon: 'TỔ BỘ MÔN NGOẠI – BV. NHÂN DÂN GIA ĐỊNH'}];
const chao2 = d => (d.dot ? (NHIEU.some(x => x.ma_dot === d.dot) ? {may_chu_thi: true, dot_thi: {ma_dot: d.dot}} : {may_chu_thi: true, dot_thi: null, loi: 'Chưa có đợt'})
  : {may_chu_thi: true, dot_thi: null, loi: 'nhiều đợt', nhieu_dot: NHIEU});
const hop = t => t.body.con.find(x => x.id === 'ls-man-nhom');
const cacNut = t => hop(t).con[0].con.filter(x => x.tag === 'button');
async function kiemNhom() {
  let t = trang('/thi-ngoai/y3/?du_an=thu', chao2); await cho();   // hai đợt mở: hai nút, chưa chạy app
  assert.deepStrictEqual(cacNut(t).map(n => n.textContent), ['BV. AN BÌNH', 'BV. NHÂN DÂN GIA ĐỊNH']); assert.strictEqual(t.daChay, 0);
  cacNut(t)[1].onclick(); assert.strictEqual(t.chuyen, 'https://x/thi-ngoai/y3/?du_an=thu&dot=ND1');
  t = trang('/thi-ngoai/y3/?du_an=thu&dot=ND1', chao2); await cho();   // đã chọn: chạy app, mọi lời gọi kèm đúng đợt
  assert.strictEqual(t.daChay, 1); assert.strictEqual(JSON.parse(t.dotThi.textContent).ma_dot, 'ND1');
  t.traLoi = {ok: false, doi_dot: NHIEU[0], loi: 'nhầm'}; await t.g.fetch('/api/vao', {method: 'POST', body: '{}'}); await cho();
  assert.strictEqual(t.goi.pop()[1].dot, 'ND1'); assert.strictEqual(cacNut(t).length, 1);   // vào nhầm: một nút sang đúng nhóm
  t = trang('/thi-ngoai/y3/', d => ({may_chu_thi: true, dot_thi: {ma_dot: 'AB1'}})); await cho();   // mở trang lúc mới có một đợt: giữ đợt đó về sau
  await t.g.fetch('/api/vao', {method: 'POST', body: '{}'}); assert.strictEqual(t.goi.pop()[1].dot, 'AB1');
  t = trang('/thi-ngoai/y3/?dot=CU', chao2); await cho();   // đường dẫn của đợt cũ: hỏi lại nhóm
  assert.strictEqual(cacNut(t).length, 2);
  t = trang('/thi-ngoai/y3/giam-thi.html', chao2); await cho();   // bảng giám thị: chọn nhóm coi thi
  assert.strictEqual(cacNut(t).length, 2);
  t = trang('/thi-ngoai/y3/giam-thi.html?dot=ND1', chao2, {'ls_the_gt:Y3:AB1': 'the-AB'}); await cho();   // thẻ của đợt kia không dùng lẫn
  await t.g.fetch('/api/tinh_hinh'); assert.strictEqual(t.goi.pop()[1].the, ''); assert.strictEqual(hop(t), undefined);
}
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
  await kiemNhom();
  console.log('cau_noi: 11/11 dat');
})().catch(e => { console.error('HONG', e); process.exit(1); });
