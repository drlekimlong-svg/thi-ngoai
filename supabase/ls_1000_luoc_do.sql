-- ls_1000: lược đồ ls (thi Y3, Y6 khoa Ngoại trên mạng), bảng, thu quyền, hàm phụ trợ.
-- Đặc tả: Ke_hoach_app_thi_chung/DAC_TA_L0_HAM_LS_v0.1.md mục 2, 3. Chạy lại được nhiều lần.
-- Không đụng lược đồ xq, th của XQ. Thứ tự chạy: ls_1000 → ls_1001 → ls_1002 → ls_1003 (→ ls_1900 chỉ dự án thử).
-- Chạy lại khi đã có lược đồ thì không khóa bảng nào (cột, chỉ mục, RLS chỉ làm khi còn thiếu): ALTER TABLE, CREATE INDEX
-- khóa bảng trước khi xét IF NOT EXISTS, từng gây deadlock với ls_luu, ls_nop đang chạy (08/12 14:30, phép kiểm 40 máy của L4).

create extension if not exists pgcrypto with schema extensions;
create schema if not exists ls;

-- Không hàm, bảng mới nào trong ls tự cấp quyền cho vai API.
alter default privileges in schema ls revoke execute on functions from public, anon, authenticated;
alter default privileges in schema ls revoke all on tables from public, anon, authenticated;
alter default privileges in schema ls revoke all on sequences from public, anon, authenticated;
revoke all on schema ls from public, anon, authenticated;

-- ===== Đợt thi và dữ liệu đưa lên từ laptop =====
create table if not exists ls.dot (
  ma_dot text primary key,
  doi_tuong text not null check (doi_tuong in ('Y3', 'Y6')),
  ten_dot text not null default '',
  co_so text not null default '',
  bo_mon text not null default '',
  ngay_thi text not null default '',
  ma_ky_thi text,
  de_chon text[] not null default '{}',
  tinh_huong jsonb not null default '{}',
  da_thi text[] not null default '{}',
  cau_hinh jsonb not null default '{}',
  ma_gt_bam text,
  muoi text not null default '',
  ma_phong text,
  tu_dong_b boolean not null default true,
  mo boolean not null default false,
  chay_thu boolean not null default false,
  tao_luc timestamptz not null default now()
);
-- an: đợt ẩn (phép kiểm của các gói chạy song song): không tự được chọn, chỉ vào bằng dot=<mã đợt>; không tính khi xét "một đợt mở".
do $$ begin
  if not exists (select 1 from information_schema.columns where table_schema = 'ls' and table_name = 'dot' and column_name = 'an') then
    alter table ls.dot add column an boolean not null default false;
  end if;
  -- khoa_luc: giám thị đã khóa đợt (ls_gt_khoa_dot): thí sinh không vào, không lưu, không nộp được nữa; bài đã nộp vẫn giữ (16/12)
  if not exists (select 1 from information_schema.columns where table_schema = 'ls' and table_name = 'dot' and column_name = 'khoa_luc') then
    alter table ls.dot add column khoa_luc timestamptz;
  end if;
end $$;

-- [18/12] Dấu hiệu trình duyệt AI tự động (trợ lý AI làm bài thay; thi thử 16/12: 4 bạn Y6 dùng Google-Agent từ máy chủ Google):
-- loai 'ua' = chuỗi con trong user agent, 'ip' = dải IP. Thêm dấu hiệu mới bằng INSERT, không cần sửa hàm (ls.la_ai).
create table if not exists ls.chan_ai (
  mau text primary key,
  loai text not null check (loai in ('ua', 'ip')),
  nguon text not null default '',
  check (case when loai = 'ip' then mau::inet is not null else mau <> '' end)  -- dải sai khuôn bị từ chối ngay khi chèn, không làm hỏng ls.la_ai
);
insert into ls.chan_ai (mau, loai, nguon) values
  ('Google-Agent', 'ua', 'user agent tác tử AI'),
  ('ChatGPT-User', 'ua', 'user agent tác tử AI'),
  ('OAI-SearchBot', 'ua', 'user agent tác tử AI'),
  ('GPTBot', 'ua', 'user agent tác tử AI'),
  ('Claude-User', 'ua', 'user agent tác tử AI'),
  ('ClaudeBot', 'ua', 'user agent tác tử AI'),
  ('Claude-SearchBot', 'ua', 'user agent tác tử AI'),
  ('Perplexity-User', 'ua', 'user agent tác tử AI'),
  ('PerplexityBot', 'ua', 'user agent tác tử AI'),
  ('MistralAI-User', 'ua', 'user agent tác tử AI'),
  ('Bytespider', 'ua', 'user agent tác tử AI'),
  ('136.121.16.0/24', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('136.121.24.0/21', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('136.121.40.0/21', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('136.122.0.0/16', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.0/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.112/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.16/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.32/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.48/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.64/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.80/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('74.125.232.96/28', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::10/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::20/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::30/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::40/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::50/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::60/124', 'ip', 'Google user-triggered-agents.json 16/12/2026'),
  ('2001:4860:c::70/124', 'ip', 'Google user-triggered-agents.json 16/12/2026')
on conflict (mau) do nothing;

-- Dấu băm sha256 của mã quản trị (chỉ thầy Long giữ mã, tệp MẬT trên máy thầy): ls_cc_xoa_dot, ls_cc_mo_khoa đòi mã này. Đặt bằng tay.
create table if not exists ls.quan_tri (
  id int primary key default 1 check (id = 1),
  bam text not null
);

create table if not exists ls.ma_de (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  de text not null,
  phan text not null check (phan in ('A', 'B', 'TN')),
  ma_bam text not null,
  primary key (ma_dot, de, phan)
);

-- ma_hoa, vo: đối tượng {salt, iv, ct} như trong bản USB (dự phòng mất mạng, mục 4.9)
create table if not exists ls.de (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  de text not null,
  phan text not null check (phan in ('A', 'B')),
  noi_dung jsonb not null,
  ma_hoa jsonb,
  vo jsonb,
  primary key (ma_dot, de, phan)
);

create table if not exists ls.tn_cau (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  id text not null,
  cau jsonb not null,
  primary key (ma_dot, id)
);

-- du_lieu: đối tượng ảnh như noi_dung_tn.json['anh'][ten] ({src, tg, gp, nang, sua})
create table if not exists ls.tn_anh (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  ten text not null,
  du_lieu jsonb not null,
  primary key (ma_dot, ten)
);

-- Bộ dự phòng: mssv = '_du_phong_01'…; dung_cho = MSSV ngoài danh sách đã nhận bộ đó.
create table if not exists ls.tn_chon (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  ids text[] not null,
  dung_cho text,
  primary key (ma_dot, mssv)
);

-- stt: thứ tự trong tệp danh sách (toàn bộ, từ 1); số thứ tự trong từng Đợt tính khi trả ra.
-- ngoai_ds: MSSV ngoài danh sách đã vào ca (Python giữ trong ca_cua); vao_tb: thiết bị đã qua mã phòng.
create table if not exists ls.thi_sinh (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  ho_ten text,
  dot_so int,
  stt int,
  ca int,
  ngoai_ds boolean not null default false,
  vao_tb text,
  primary key (ma_dot, mssv)
);

create table if not exists ls.ca (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  so int not null,
  de1 text not null,
  de2 text not null,
  mo boolean not null default true,
  da_mo_th boolean not null default false,
  luc text,
  primary key (ma_dot, so)
);

-- ===== Trạng thái buổi thi (chỉ hàm ghi) =====
create table if not exists ls.phien (
  phien text primary key,
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  th text not null,
  thiet_bi text,
  ho_ten text,
  de text,
  ca text,
  may text,
  giai_doan text,
  con_lai double precision,
  luc_con_lai timestamptz,
  lan_cuoi timestamptz,
  mang text,
  dem jsonb not null default '{}',
  ip text,
  ua text,
  seb boolean,
  trang_thai jsonb not null default '{}',
  mo_b_luc timestamptz,
  hash_a text,
  da_nhan text,
  nhan_luc timestamptz,
  toan_ven boolean,
  tep text,
  bi_thay boolean not null default false,
  khoi_phuc_tu text,
  canh_thiet_bi int not null default 0,
  sua_luc timestamptz not null default now()
);

create table if not exists ls.hien_hanh (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  th text not null,
  phien text not null,
  primary key (ma_dot, mssv, th)
);

create table if not exists ls.cho_b (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  th text not null,
  primary key (ma_dot, mssv, th)
);

-- Vé mở một phần (thay việc gửi mã thật xuống máy thí sinh).
create table if not exists ls.ve (
  ve text primary key,
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  th text not null,
  phan text not null,
  de text not null,
  thiet_bi text not null default '',
  luc timestamptz not null default now(),
  unique (ma_dot, mssv, th, phan, de, thiet_bi)
);

create table if not exists ls.bai_nop (
  id bigserial primary key,
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  mssv text not null,
  th text not null,
  de text not null,
  thu_muc text not null,
  ten text not null,
  tep text not null,
  sha256 text,
  ma text not null,
  toan_ven boolean not null,
  pdf text,
  phien text,
  nhan_luc timestamptz not null default now(),
  unique (ma_dot, thu_muc, ten)
);

create table if not exists ls.nhat_ky (
  id bigserial primary key,
  ma_dot text references ls.dot (ma_dot) on delete cascade,
  luc timestamptz not null default now(),
  dong text not null
);

create table if not exists ls.the_gt (
  the text primary key,
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  het_han timestamptz not null
);

-- Thiết bị giám thị đã cho phép (gõ đúng mã giám thị trên máy đó): được vào khi chưa chạy SEB ở chế độ bat_buoc.
create table if not exists ls.ngoai_le (
  ma_dot text not null references ls.dot (ma_dot) on delete cascade,
  thiet_bi text not null,
  luc timestamptz not null default now(),
  primary key (ma_dot, thiet_bi)
);

-- Đếm sai mã và giới hạn số lần gọi: loai 'tb' (thiết bị), 'ip', 'kt' (trang kiểm tra máy).
create table if not exists ls.dem_sai (
  khoa text not null,
  loai text not null,
  so int not null default 0,
  tu_luc timestamptz not null default now(),
  primary key (khoa, loai)
);

create table if not exists ls.kiem_may (
  id bigserial primary key,
  mssv text,
  ho_ten text,
  doi_tuong text,
  he_dieu_hanh text,
  ua text,
  seb boolean,
  seb_trang boolean,
  go_viet boolean,
  luu_tep boolean,
  thiet_bi text,
  ip text,
  luc timestamptz not null default now()
);

-- ===== RLS bật trên mọi bảng, không chính sách nào; không quyền cho vai API =====
do $$ declare t text; begin
  for t in select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
            where n.nspname = 'ls' and c.relkind = 'r' and not c.relrowsecurity loop
    execute format('alter table ls.%I enable row level security', t);
  end loop;
  -- chỉ mục: tạo khi chưa có
  if to_regclass('ls.phien_dot_mssv_idx') is null then create index phien_dot_mssv_idx on ls.phien (ma_dot, mssv); end if;
  -- không đánh chỉ mục sua_luc: cột đổi ở mỗi lượt lưu, có chỉ mục thì không cập nhật HOT được (lưu chậm, nhiều WAL khi tải cao)
  if to_regclass('ls.phien_sua_idx') is not null then drop index ls.phien_sua_idx; end if;
  if to_regclass('ls.bai_nop_mssv_idx') is null then create index bai_nop_mssv_idx on ls.bai_nop (ma_dot, mssv, th); end if;
  if to_regclass('ls.nhat_ky_dot_idx') is null then create index nhat_ky_dot_idx on ls.nhat_ky (ma_dot, id); end if;
end $$;
revoke all on all tables in schema ls from public, anon, authenticated;
revoke all on all sequences in schema ls from public, anon, authenticated;

-- ===== Hàm phụ trợ (không security definer; gọi từ hàm public security definer) =====
create or replace function ls.chuan(ma text) returns text
language sql immutable set search_path = '' as $$
  select upper(regexp_replace(coalesce(ma, ''), '[^[:alnum:]]', '', 'g'))
$$;

create or replace function ls.bam(muoi text, ma text) returns text
language sql immutable set search_path = '' as $$
  select encode(sha256(convert_to(coalesce(muoi, '') || ls.chuan(ma), 'UTF8')), 'hex')
$$;

create or replace function ls.dau() returns jsonb
language sql stable set search_path = '' as $$
  select coalesce(nullif(current_setting('request.headers', true), '')::jsonb, '{}')
$$;

-- Như xq.ip(): cf-connecting-ip, rồi phần đầu x-forwarded-for.
create or replace function ls.ip() returns text
language plpgsql stable set search_path = '' as $$
declare
  h jsonb := ls.dau();
  x text;
begin
  x := nullif(trim(h ->> 'cf-connecting-ip'), '');
  if x is null then
    x := nullif(trim(split_part(coalesce(h ->> 'x-forwarded-for', ''), ',', 1)), '');
  end if;
  return coalesce(x, '');
end $$;

create or replace function ls.ua() returns text
language sql stable set search_path = '' as $$
  select left(coalesce(ls.dau() ->> 'user-agent', ''), 500)
$$;

-- SEB: user agent chứa chuỗi nhận diện của đợt (cau_hinh.ua_seb), hoặc hậu tố chung ThiNgoaiSEB của các tệp .seb (quy ước L3).
create or replace function ls.la_seb(ua_seb text) returns boolean
language sql stable set search_path = '' as $$
  select (coalesce(ua_seb, '') <> '' and strpos(ls.ua(), ua_seb) > 0) or strpos(ls.ua(), 'ThiNgoaiSEB') > 0
$$;

-- [18/12] Trình duyệt AI tự động: lý do (null nếu không). Tác tử ký yêu cầu (đầu signature-agent, vd ChatGPT agent),
-- user agent có chuỗi trong ls.chan_ai, hoặc IP trong dải của ls.chan_ai.
create or replace function ls.la_ai() returns text
language plpgsql stable set search_path = '' as $$
declare
  h jsonb := ls.dau();
  u text := lower(coalesce(h ->> 'user-agent', ''));
  i text := ls.ip();
  r text;
begin
  if coalesce(h ->> 'signature-agent', '') <> '' then
    return 'signature-agent ' || left(h ->> 'signature-agent', 60);
  end if;
  select 'user agent ' || c.mau into r from ls.chan_ai c where c.loai = 'ua' and strpos(u, lower(c.mau)) > 0 order by c.mau limit 1;
  if r is null and i ~ '^[0-9a-fA-F:.]+$' then
    begin
      select 'IP ' || c.mau into r from ls.chan_ai c where c.loai = 'ip' and i::inet <<= c.mau::inet order by c.mau limit 1;
    exception when others then
      r := null;
    end;
  end if;
  return r;
end $$;

-- Lỗi trả thí sinh khi là trình duyệt AI (null nếu không); ghi: ghi nhật ký đợt, mỗi dòng giống nhau tối đa một lần mỗi phút
-- (màn chờ ca hỏi lại mỗi 3 giây, nộp thử lại mỗi 4 giây); không ghi ở ls_luu.
create or replace function ls.loi_ai(p_ma_dot text, ghi boolean) returns jsonb
language plpgsql set search_path = '' as $$
declare
  r text := ls.la_ai();
  v_dong text := 'CHẶN TRÌNH DUYỆT AI (' || r || ', ' || ls.ip() || ')';
begin
  if r is null then
    return null;
  end if;
  if ghi and exists (select 1 from ls.dot where ma_dot = p_ma_dot)
     and not exists (select 1 from ls.nhat_ky n where n.ma_dot = p_ma_dot and n.dong = v_dong and n.luc > now() - interval '1 minute') then
    perform ls.nk(p_ma_dot, v_dong);
  end if;
  return jsonb_build_object('ok', false, 'ai', true,
    'loi', 'Máy chủ thi không nhận trình duyệt có trợ lý AI tự động. Mở bài thi bằng Safe Exam Browser hoặc Chrome thường; báo giám thị.');
end $$;

-- Thiết bị do cầu nối gửi (16 hex); sai dạng thì coi như không có.
create or replace function ls.tb(d jsonb) returns text
language sql immutable set search_path = '' as $$
  select case when d ->> 'thiet_bi' ~ '^[0-9a-f]{16}$' then d ->> 'thiet_bi' end
$$;

-- Giá trị "đúng" theo Python (bool(x)): null, false, 0, '', [], {} là sai.
create or replace function ls.that(x jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select case jsonb_typeof(x)
    when 'boolean' then x::boolean
    when 'number' then x::numeric <> 0
    when 'string' then x #>> '{}' <> ''
    when 'array' then jsonb_array_length(x) > 0
    when 'object' then x <> '{}'::jsonb
    else false end
$$;

-- Số trong JSON (khác số thì null).
create or replace function ls.so(x jsonb) returns double precision
language sql immutable set search_path = '' as $$
  select case when jsonb_typeof(x) = 'number' then x::text::double precision end
$$;

-- Chữ như Python str(x) trong f-string: null → 'None'.
create or replace function ls.chu(x jsonb) returns text
language sql immutable set search_path = '' as $$
  select case jsonb_typeof(x) when 'string' then x #>> '{}' when 'boolean' then case when x::boolean then 'True' else 'False' end
    when 'null' then 'None' when 'number' then x::text else coalesce(x::text, 'None') end
$$;

-- Giờ như Python gio(): HH:MM:SS giờ Việt Nam.
create or replace function ls.gio(t timestamptz default now()) returns text
language sql stable set search_path = '' as $$
  select to_char(t at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI:SS')
$$;

create or replace function ls.epoch(t timestamptz) returns double precision
language sql immutable set search_path = '' as $$
  select extract(epoch from t)::double precision
$$;

create or replace function ls.hex(so_byte int) returns text
language sql volatile set search_path = '' as $$
  select encode(extensions.gen_random_bytes(so_byte), 'hex')
$$;

-- Ghi nhật ký đợt (cùng câu chữ nhat_ky() của Python).
create or replace function ls.nk(p_ma_dot text, dong text) returns void
language sql set search_path = '' as $$
  insert into ls.nhat_ky (ma_dot, dong) values (p_ma_dot, dong)
$$;

-- Khóa thay `with self.khoa`: một thí sinh, hoặc cả đợt. Khóa hai số nguyên, không chung không gian khóa với XQ.
create or replace function ls.khoa_ts(p_ma_dot text, p_mssv text) returns void
language sql set search_path = '' as $$
  select pg_advisory_xact_lock(1000, hashtext('ls:' || p_ma_dot || ':' || coalesce(p_mssv, '')))
$$;

create or replace function ls.khoa_dot(p_ma_dot text) returns void
language sql set search_path = '' as $$
  select pg_advisory_xact_lock(1000, hashtext('ls:' || p_ma_dot))
$$;

-- Chọn đợt: d.dot nếu có; không thì đợt mở duy nhất của d.doi_tuong; không có đợt mở thì đợt tạo sau cùng
-- (đã đóng: bài đang làm vẫn lưu, nộp được). Trả '!nhieu' khi có nhiều đợt cùng mở, null khi không có đợt nào.
create or replace function ls.chon_dot(d jsonb) returns text
language plpgsql stable set search_path = '' as $$
declare
  dt text := nullif(d ->> 'doi_tuong', '');
  r text;
  n int;
begin
  if coalesce(d ->> 'dot', '') <> '' then
    select ma_dot into r from ls.dot where ma_dot = d ->> 'dot' and (dt is null or doi_tuong = dt);
    return r;
  end if;
  select count(*), min(ma_dot) into n, r from ls.dot where mo and not an and (dt is null or doi_tuong = dt);
  if n > 1 then
    return '!nhieu';
  elsif n = 1 then
    return r;
  end if;
  select ma_dot into r from ls.dot where not an and (dt is null or doi_tuong = dt) order by tao_luc desc limit 1;
  return r;
end $$;

-- Đợt đã khóa (null nếu chưa). Hàm thí sinh gọi qua loi_dot, hoặc thẳng khi đã biết đợt từ phiên (ls_luu, ls_nop, ls_tiep_tuc).
create or replace function ls.loi_khoa(p_ma_dot text) returns jsonb
language sql stable set search_path = '' as $$
  select jsonb_build_object('ok', false, 'da_khoa', true, 'loi', 'Đợt thi đã kết thúc: giám thị đã khóa đợt. Bài đã nộp vẫn được lưu.')
    from ls.dot where ma_dot = p_ma_dot and khoa_luc is not null
$$;

-- Lỗi khi chọn đợt (null nếu chọn được). can_mo: hàm cần đợt đang mở. Đợt đã khóa: lỗi da_khoa (bảng giám thị, ls_kiem_nop bỏ qua lỗi này).
create or replace function ls.loi_dot(p_ma_dot text, can_mo boolean) returns jsonb
language sql stable set search_path = '' as $$
  select case
    when p_ma_dot = '!nhieu' then jsonb_build_object('ok', false, 'loi', 'Có nhiều đợt đang mở: dùng đường dẫn riêng của đợt.')
    when p_ma_dot is null then jsonb_build_object('ok', false, 'loi', 'Chưa có đợt thi nào đang mở.')
    when ls.loi_khoa(p_ma_dot) is not null then ls.loi_khoa(p_ma_dot)
    when can_mo and not (select mo from ls.dot where ma_dot = p_ma_dot) then jsonb_build_object('ok', false, 'loi', 'Chưa có đợt thi nào đang mở.')
  end
$$;

-- Mã quản trị đúng (so dấu băm trong ls.quan_tri).
create or replace function ls.la_quan_tri(ma text) returns boolean
language sql stable set search_path = '' as $$
  select exists (select 1 from ls.quan_tri where bam = encode(sha256(convert_to(coalesce(ma, ''), 'UTF8')), 'hex'))
$$;

-- Bộ đề của đợt cho một tình huống ('1', '2'; 'tat_ca' = hợp hai tình huống), lọc theo de_chon, xếp như Python sorted().
create or replace function ls.bo_de(p_ma_dot text, p_th text default '1') returns text[]
language sql stable set search_path = '' as $$
  select coalesce(array_agg(distinct x collate "C" order by x collate "C"), '{}')
    from ls.dot t,
         jsonb_array_elements_text(case when p_th = 'tat_ca' then coalesce(t.tinh_huong -> '1', '[]') || coalesce(t.tinh_huong -> '2', '[]')
                                        else coalesce(t.tinh_huong -> p_th, '[]') end) x
   where t.ma_dot = p_ma_dot and (cardinality(t.de_chon) = 0 or x = any (t.de_chon))
$$;

-- Đếm: đã quá trần chưa (không tăng). Cửa sổ tính từ lần đếm đầu.
create or replace function ls.da_qua(p_khoa text, p_loai text, tran int, cua_so interval) returns boolean
language sql stable set search_path = '' as $$
  select exists (select 1 from ls.dem_sai where khoa = coalesce(p_khoa, '') and loai = p_loai and so >= tran and tu_luc > now() - cua_so)
$$;

create or replace function ls.tang(p_khoa text, p_loai text, cua_so interval) returns void
language sql set search_path = '' as $$
  insert into ls.dem_sai as x (khoa, loai, so, tu_luc) values (coalesce(p_khoa, ''), p_loai, 1, now())
  on conflict (khoa, loai) do update
    set so = case when x.tu_luc <= now() - cua_so then 1 else x.so + 1 end,
        tu_luc = case when x.tu_luc <= now() - cua_so then now() else x.tu_luc end
$$;

-- Sai mã (giám thị, mã đề, mã phòng): 15 lần / 10 phút mỗi thiết bị (không có thiết bị thì theo IP), 300 lần / 10 phút mỗi IP.
create or replace function ls.qua_sai(p_tb text) returns boolean
language sql stable set search_path = '' as $$
  select ls.da_qua(coalesce(p_tb, 'ip:' || ls.ip()), 'tb', 15, interval '10 minutes')
      or ls.da_qua(ls.ip(), 'ip', 300, interval '10 minutes')
$$;

create or replace function ls.ghi_sai(p_tb text) returns void
language plpgsql set search_path = '' as $$
begin
  perform ls.tang(coalesce(p_tb, 'ip:' || ls.ip()), 'tb', interval '10 minutes');
  perform ls.tang(ls.ip(), 'ip', interval '10 minutes');
end $$;

create or replace function ls.loi_sai() returns jsonb
language sql immutable set search_path = '' as $$
  select jsonb_build_object('ok', false, 'loi', 'Sai mã nhiều lần, chờ 10 phút hoặc báo giám thị.')
$$;

-- Vé mở một phần, gắn thiết bị; cùng (thí sinh, phần, đề, thiết bị) thì dùng lại vé cũ.
create or replace function ls.cap_ve(p_ma_dot text, p_mssv text, p_th text, p_phan text, p_de text, p_tb text) returns text
language plpgsql set search_path = '' as $$
declare
  v text;
begin
  insert into ls.ve (ve, ma_dot, mssv, th, phan, de, thiet_bi)
  values (ls.hex(12), p_ma_dot, p_mssv, p_th, p_phan, p_de, coalesce(p_tb, ''))
  on conflict (ma_dot, mssv, th, phan, de, thiet_bi) do nothing;
  select ve into v from ls.ve
   where ma_dot = p_ma_dot and mssv = p_mssv and th = p_th and phan = p_phan and de = p_de and thiet_bi = coalesce(p_tb, '');
  return v;
end $$;

-- Lỗi nội bộ: ghi nhật ký như Python 'LỖI xử lý …' và trả như Python.
create or replace function ls.loi_may_chu(p_ma_dot text, ten text, loi text) returns jsonb
language plpgsql set search_path = '' as $$
begin
  insert into ls.nhat_ky (ma_dot, dong)
  values ((select ma_dot from ls.dot where ma_dot = p_ma_dot), 'LỖI xử lý ' || ten || ' từ ' || ls.ip() || ': ' || loi);
  return jsonb_build_object('ok', false, 'loi', 'lỗi máy chủ');
end $$;

revoke execute on all functions in schema ls from public, anon, authenticated;
