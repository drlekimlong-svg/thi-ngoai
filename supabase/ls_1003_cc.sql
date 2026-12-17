-- ls_1003: hàm công cụ laptop (ls_cc_*, chỉ service_role) và hàm trang kiểm tra máy (ls_kt_ghi, anon).
-- Đặc tả mục 9. Chạy sau ls_1000. Chạy lại được nhiều lần.

-- ===== Trang kiểm tra máy =====
-- Vào: {mssv, ho_ten, doi_tuong, he_dieu_hanh, go_viet, luu_tep, seb_trang?, thiet_bi}. Tự lấy ua, seb. 20 lần / thiết bị / giờ.
create or replace function public.ls_kt_ghi(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  tb text := ls.tb(d);
  k text;
  seb boolean;
begin
  k := coalesce(tb, 'ip:' || ls.ip());
  if ls.da_qua(k, 'kt', 20, interval '1 hour') then
    return jsonb_build_object('ok', false, 'loi', 'Gửi quá nhiều lần, thử lại sau một giờ.');
  end if;
  if coalesce(d ->> 'mssv', '') !~ '^\d{4,15}$' then
    return jsonb_build_object('ok', false, 'loi', 'MSSV không hợp lệ.');
  end if;
  if length(trim(coalesce(d ->> 'ho_ten', ''))) not between 1 and 100 then
    return jsonb_build_object('ok', false, 'loi', 'Nhập họ và tên.');
  end if;
  perform ls.tang(k, 'kt', interval '1 hour');
  seb := ls.la_seb(null);
  insert into ls.kiem_may (mssv, ho_ten, doi_tuong, he_dieu_hanh, ua, seb, seb_trang, go_viet, luu_tep, thiet_bi, ip)
  values (d ->> 'mssv', left(regexp_replace(trim(d ->> 'ho_ten'), '\s+', ' ', 'g'), 100), left(d ->> 'doi_tuong', 10),
          left(d ->> 'he_dieu_hanh', 100), ls.ua(), seb, ls.that(d -> 'seb_trang'), ls.that(d -> 'go_viet'), ls.that(d -> 'luu_tep'), tb, ls.ip());
  return jsonb_build_object('ok', true, 'seb', seb);
exception when others then
  return ls.loi_may_chu(null, 'ls_kt_ghi', sqlerrm);
end $$;

-- Danh sách kết quả kiểm tra máy cho thầy. {doi_tuong?, xoa?}: xoa = true thì xóa các dòng vừa trả (sau khi in).
create or replace function public.ls_cc_kiem_may(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  dt text := nullif(d ->> 'doi_tuong', '');
  ra jsonb;
  n int := 0;
begin
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'mssv', mssv, 'ho_ten', ho_ten, 'doi_tuong', doi_tuong, 'he_dieu_hanh', he_dieu_hanh,
           'ua', ua, 'seb', seb, 'seb_trang', seb_trang, 'go_viet', go_viet, 'luu_tep', luu_tep, 'thiet_bi', thiet_bi,
           'luc', to_char(luc at time zone 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS')) order by id), '[]')
    into ra from ls.kiem_may where dt is null or doi_tuong = dt;
  if ls.that(d -> 'xoa') then
    delete from ls.kiem_may where id in (select (x ->> 'id')::bigint from jsonb_array_elements(ra) x);
    get diagnostics n = row_count;
  end if;
  return jsonb_build_object('ok', true, 'ds', ra, 'da_xoa', n);
end $$;

-- ===== Công cụ laptop (khuôn JSON: L4_ban_giao.md mục A) =====
-- Đối tượng JSON gửi dạng chuỗi (ma_hoa, vo) thì đổi về đối tượng.
create or replace function ls.json_doi(x jsonb) returns jsonb
language sql immutable set search_path = '' as $$
  select case jsonb_typeof(x) when 'string' then (x #>> '{}')::jsonb when 'null' then null else x end
$$;

create or replace function ls.nap_de(p_ma_dot text, ds jsonb) returns int
language plpgsql set search_path = '' as $$
declare
  n int;
begin
  insert into ls.de (ma_dot, de, phan, noi_dung, ma_hoa, vo)
  select p_ma_dot, e ->> 'de', e ->> 'phan', e -> 'noi_dung', ls.json_doi(e -> 'ma_hoa'), ls.json_doi(e -> 'vo')
    from jsonb_array_elements(coalesce(ds, '[]')) e
  on conflict (ma_dot, de, phan) do update set noi_dung = excluded.noi_dung, ma_hoa = excluded.ma_hoa, vo = excluded.vo;
  get diagnostics n = row_count;
  return n;
end $$;

-- Đưa đợt lên (tạo, hoặc thay khi gửi thay = true). Đợt đã có phiên: chỉ đổi được danh sách, bộ đề (không bỏ đề đã dùng cho ca),
-- tên, ngày, mã (băm lại); không đổi cơ sở. Đặt mo = true; đối tượng đã có đợt mở khác thì từ chối (kèm dot_khac), trừ khi gửi dong_dot_khac (khóa đợt đó).
-- song_song (17/12): đợt đang mở ở cơ sở KHÁC được mở cùng lúc (Y3 An Bình và Y3 NDGĐ thi chung giờ), miễn không MSSV nào nằm ở cả hai danh sách.
create or replace function public.ls_cc_dua_len(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  x jsonb := coalesce(d -> 'dot', '{}');
  md text := x ->> 'ma_dot';
  dt text := x ->> 'doi_tuong';
  cu ls.dot;
  co_dot boolean;
  co_phien boolean := false;
  v_chon text[] := array(select jsonb_array_elements_text(coalesce(x -> 'de_chon', '[]')) order by 1);
  v_bo text[];
  mat text[];
  khac text[];
  n_de int;
  ds jsonb := coalesce(d -> 'thi_sinh', '[]');
begin
  if coalesce(md, '') !~ '^[A-Za-z0-9_.-]{1,60}$' or coalesce(dt, '') not in ('Y3', 'Y6') then
    return jsonb_build_object('ok', false, 'loi', 'Thiếu mã đợt hoặc đối tượng (Y3, Y6).');
  end if;
  if coalesce(d ->> 'muoi', '') = '' or coalesce(d ->> 'ma_gt_bam', '') !~ '^[0-9a-f]{64}$' or jsonb_typeof(d -> 'tinh_huong') is distinct from 'object' then
    return jsonb_build_object('ok', false, 'loi', 'Thiếu muối, băm mã giám thị hoặc tình huống.');
  end if;
  if exists (select 1 from jsonb_array_elements(ds) e where coalesce(e ->> 'mssv', '') !~ '^\d{4,15}$') then
    return jsonb_build_object('ok', false, 'loi', 'Danh sách có MSSV không hợp lệ.');
  end if;
  if exists (select 1 from jsonb_array_elements(coalesce(d -> 'ma_de', '[]')) e
              where coalesce(e ->> 'phan', '') not in ('A', 'B', 'TN') or coalesce(e ->> 'de', '') = '' or coalesce(e ->> 'ma_bam', '') !~ '^[0-9a-f]{64}$') then
    return jsonb_build_object('ok', false, 'loi', 'Có dòng mã đề sai khuôn.');
  end if;
  perform ls.khoa_dot(md);
  select * into cu from ls.dot where ma_dot = md;
  co_dot := found;
  if co_dot then
    if not ls.that(d -> 'thay') then
      return jsonb_build_object('ok', false, 'loi', 'Đợt này đã có trên mạng. Chọn thay để ghi đè.', 'da_co', true);
    end if;
    if cu.doi_tuong <> dt then
      return jsonb_build_object('ok', false, 'loi', 'Mã đợt này đã dùng cho đối tượng khác.');
    end if;
    co_phien := exists (select 1 from ls.phien where ma_dot = md);
    if co_phien then
      if cu.co_so <> coalesce(x ->> 'co_so', '') then
        return jsonb_build_object('ok', false, 'loi', 'Đợt đã có bài làm, không đổi cơ sở thi được nữa.');
      end if;
      v_bo := array(select u from jsonb_array_elements_text(coalesce(d -> 'tinh_huong' -> '1', '[]') || coalesce(d -> 'tinh_huong' -> '2', '[]')) u
                     where cardinality(v_chon) = 0 or u = any (v_chon));
      mat := array(select distinct u from ls.ca c, unnest(array[c.de1, c.de2]) u where c.ma_dot = md and not (u = any (v_bo)) order by 1);
      if cardinality(mat) > 0 then
        return jsonb_build_object('ok', false, 'loi', 'Đề ' || array_to_string(mat, ', ') || ' đã dùng cho ca đã mở, không bỏ khỏi đợt được.');
      end if;
    else
      delete from ls.dot where ma_dot = md;
      co_dot := false;
    end if;
  end if;
  mat := array(select distinct s.mssv from ls.thi_sinh s join ls.dot o on o.ma_dot = s.ma_dot
                where ls.that(d -> 'song_song') and o.doi_tuong = dt and o.mo and o.an = ls.that(x -> 'an') and o.ma_dot <> md
                  and o.co_so <> coalesce(x ->> 'co_so', '') and not s.ngoai_ds and s.mssv in (select e ->> 'mssv' from jsonb_array_elements(ds) e) order by 1);
  if cardinality(mat) > 0 then
    raise exception 'TRUNG_DS %', array_to_string(mat[1:5], ', ') || case when cardinality(mat) > 5 then '…' else '' end;  -- hoàn tác cả lệnh xóa đợt cũ ở trên
  end if;
  khac := array(select ma_dot from ls.dot where doi_tuong = dt and mo and not an and ma_dot <> md and not ls.that(x -> 'an')
                 and not (ls.that(d -> 'song_song') and co_so <> coalesce(x ->> 'co_so', '')) order by 1);
  if cardinality(khac) > 0 then
    if not ls.that(d -> 'dong_dot_khac') then
      return jsonb_build_object('ok', false, 'loi', 'Đối tượng ' || dt || ' đang có đợt khác mở (' || array_to_string(khac, ', ') || '). Khóa đợt đó trước, hoặc gửi dong_dot_khac.',
        'dot_khac', (select jsonb_agg(jsonb_build_object('ma_dot', o.ma_dot, 'ten_dot', o.ten_dot,
                                                         'luc', to_char(o.tao_luc at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI DD/MM'),
                                                         'so_bai', (select count(*) from ls.bai_nop b where b.ma_dot = o.ma_dot)) order by o.tao_luc)
                       from ls.dot o where o.ma_dot = any (khac)));
    end if;
    -- [16/12] đợt cũ còn mở thì KHÓA, không chỉ đóng (thi thử 16/12: 4 đợt Y6 nối nhau, đợt cũ chỉ đóng nên vẫn lưu, nộp được); bài giữ nguyên
    insert into ls.nhat_ky (ma_dot, dong)
    select ma_dot, 'KHÓA ĐỢT: đưa đợt mới ' || md || ' lên thay; thí sinh đợt này không làm tiếp, không nộp được nữa'
      from ls.dot where ma_dot = any (khac);
    update ls.dot set mo = false, khoa_luc = coalesce(khoa_luc, now()) where ma_dot = any (khac);
  end if;

  insert into ls.dot as q (ma_dot, doi_tuong, ten_dot, co_so, bo_mon, ngay_thi, ma_ky_thi, de_chon, tinh_huong, da_thi, cau_hinh, ma_gt_bam, muoi,
                           ma_phong, mo, chay_thu, an)
  values (md, dt, coalesce(x ->> 'ten_dot', ''), coalesce(x ->> 'co_so', ''), coalesce(x ->> 'bo_mon', ''), coalesce(x ->> 'ngay_thi', ''),
          x ->> 'ma_ky_thi', v_chon, d -> 'tinh_huong', array(select jsonb_array_elements_text(coalesce(d -> 'da_thi', '[]'))),
          coalesce(d -> 'cau_hinh', '{}'), d ->> 'ma_gt_bam', d ->> 'muoi', ls.ma_phong_moi(null), true, ls.that(x -> 'chay_thu'), ls.that(x -> 'an'))
  on conflict (ma_dot) do update set
    ten_dot = excluded.ten_dot, co_so = excluded.co_so, bo_mon = excluded.bo_mon, ngay_thi = excluded.ngay_thi, ma_ky_thi = excluded.ma_ky_thi,
    de_chon = excluded.de_chon, tinh_huong = excluded.tinh_huong, da_thi = excluded.da_thi, cau_hinh = excluded.cau_hinh,
    ma_gt_bam = excluded.ma_gt_bam, muoi = excluded.muoi, mo = true, chay_thu = excluded.chay_thu, an = excluded.an;

  delete from ls.ma_de where ma_dot = md;  -- muối mới thì băm mới: thay cả bộ
  insert into ls.ma_de (ma_dot, de, phan, ma_bam)
  select md, e ->> 'de', e ->> 'phan', e ->> 'ma_bam' from jsonb_array_elements(coalesce(d -> 'ma_de', '[]')) e
  on conflict (ma_dot, de, phan) do update set ma_bam = excluded.ma_bam;
  n_de := ls.nap_de(md, d -> 'de');

  insert into ls.thi_sinh as q (ma_dot, mssv, ho_ten, dot_so, stt, ngoai_ds)
  select md, e ->> 'mssv', e ->> 'ho_ten', coalesce(e ->> 'dot_so', e ->> 'dot')::int, coalesce((e ->> 'stt')::int, i::int), false
    from jsonb_array_elements(ds) with ordinality a (e, i)
  on conflict (ma_dot, mssv) do update set ho_ten = excluded.ho_ten, dot_so = excluded.dot_so, stt = excluded.stt, ngoai_ds = false;
  -- Ra khỏi danh sách: đã vào thi thì giữ như MSSV ngoài danh sách, chưa thì xóa
  update ls.thi_sinh s set ngoai_ds = true, ho_ten = null, dot_so = null, stt = null
   where s.ma_dot = md and not s.ngoai_ds and s.mssv not in (select e ->> 'mssv' from jsonb_array_elements(ds) e)
     and (s.ca is not null or s.vao_tb is not null or exists (select 1 from ls.phien p where p.ma_dot = md and p.mssv = s.mssv));
  delete from ls.thi_sinh s
   where s.ma_dot = md and not s.ngoai_ds and s.mssv not in (select e ->> 'mssv' from jsonb_array_elements(ds) e);

  -- Câu trắc nghiệm đã chọn: không đổi bộ của MSSV đã có (có thể đã mở)
  insert into ls.tn_chon (ma_dot, mssv, ids)
  select md, k, v from (
    select e ->> 'mssv' k, array(select jsonb_array_elements_text(e -> 'ids')) v
      from jsonb_array_elements(case when jsonb_typeof(d -> 'tn_chon') = 'array' then d -> 'tn_chon' else '[]' end) e
    union all
    select key, array(select jsonb_array_elements_text(value))
      from jsonb_each(case when jsonb_typeof(d -> 'tn_chon') = 'object' then d -> 'tn_chon' else '{}' end)) q
  on conflict (ma_dot, mssv) do nothing;

  perform ls.nk(md, 'Đưa đợt lên mạng' || case when co_phien then ' (thay, giữ bài đang có)' when co_dot then ' (thay)' else '' end);
  return jsonb_build_object('ok', true, 'ma_dot', md, 'giu_bai', co_phien,
    'so_thi_sinh', (select count(*) from ls.thi_sinh where ma_dot = md and not ngoai_ds),
    'so_de', (select count(*) from ls.de where ma_dot = md), 'so_ma_de', (select count(*) from ls.ma_de where ma_dot = md),
    'so_tn_chon', (select count(*) from ls.tn_chon where ma_dot = md));
exception when others then
  if sqlerrm like 'TRUNG_DS %' then
    return jsonb_build_object('ok', false, 'loi', 'MSSV có trong cả danh sách này và đợt khác đang mở: ' || substr(sqlerrm, 10) || '. Sửa danh sách rồi đưa lên lại.');
  end if;
  return jsonb_build_object('ok', false, 'loi', 'Lỗi máy chủ: ' || sqlerrm);
end $$;

-- Lô câu, ảnh trắc nghiệm (và đề, nếu tách khỏi ls_cc_dua_len cho nhẹ): upsert.
create or replace function public.ls_cc_nap_tn(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := d ->> 'ma_dot';
  n_cau int;
  n_anh int;
  n_de int;
begin
  if not exists (select 1 from ls.dot where ma_dot = md) then
    return jsonb_build_object('ok', false, 'loi', 'Chưa có đợt này trên mạng: gọi ls_cc_dua_len trước.');
  end if;
  insert into ls.tn_cau (ma_dot, id, cau)
  select md, coalesce(e ->> 'id', e -> 'cau' ->> 'id'), coalesce(e -> 'cau', e)
    from jsonb_array_elements(coalesce(d -> 'tn_cau', '[]')) e
  on conflict (ma_dot, id) do update set cau = excluded.cau;
  get diagnostics n_cau = row_count;
  insert into ls.tn_anh (ma_dot, ten, du_lieu)
  select md, k, v from (
    select e ->> 'ten' k, e -> 'du_lieu' v
      from jsonb_array_elements(case when jsonb_typeof(d -> 'tn_anh') = 'array' then d -> 'tn_anh' else '[]' end) e
    union all
    select key, value from jsonb_each(case when jsonb_typeof(d -> 'tn_anh') = 'object' then d -> 'tn_anh' else '{}' end)) q
  on conflict (ma_dot, ten) do update set du_lieu = excluded.du_lieu;
  get diagnostics n_anh = row_count;
  n_de := ls.nap_de(md, d -> 'de');
  return jsonb_build_object('ok', true, 'so_cau', n_cau, 'so_anh', n_anh, 'so_de', n_de);
exception when others then
  return jsonb_build_object('ok', false, 'loi', 'Lỗi máy chủ: ' || sqlerrm);
end $$;

-- Kéo về: bài nộp theo trang 20 (kèm PDF), nhật ký mới (≤ 2000 dòng); kem_phien: phiên, hiện hành, ca, câu TN đã chọn (đủ của đợt).
-- sau_luc (tùy chọn, = `luc` của lần kéo trước): chỉ trả phiên đổi từ lúc đó (lùi 1 phút cho giao dịch chưa xong lúc kéo trước).
create or replace function public.ls_cc_keo_ve(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := d ->> 'ma_dot';
  sau_id bigint := coalesce((d ->> 'sau_id')::bigint, 0);
  sau_nk bigint := coalesce((d ->> 'sau_nk')::bigint, 0);
  tu timestamptz := to_timestamp(coalesce((d ->> 'sau_luc')::double precision, 0)) - interval '1 minute';
  bai jsonb;
  nk jsonb;
  cuoi_id bigint;
  cuoi_nk bigint;
  ra jsonb;
begin
  if not exists (select 1 from ls.dot where ma_dot = md) then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  select coalesce(jsonb_agg(jsonb_build_object('id', b.id, 'thu_muc', b.thu_muc, 'ten', b.ten, 'tep', b.tep, 'pdf', b.pdf,
           'nhan_luc', ls.epoch(b.nhan_luc), 'mssv', b.mssv, 'th', b.th, 'de', b.de, 'ma', b.ma, 'toan_ven', b.toan_ven,
           'sha256', b.sha256, 'phien', b.phien) order by b.id), '[]'), max(b.id)
    into bai, cuoi_id
    from (select * from ls.bai_nop where ma_dot = md and id > sau_id order by id limit 20) b;
  select coalesce(jsonb_agg(jsonb_build_object('id', n.id, 'luc', ls.epoch(n.luc),
           'luc_chu', to_char(n.luc at time zone 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS'), 'dong', n.dong) order by n.id), '[]'), max(n.id)
    into nk, cuoi_nk
    from (select * from ls.nhat_ky where ma_dot = md and id > sau_nk order by id limit 2000) n;
  ra := jsonb_build_object('ok', true, 'luc', ls.epoch(now()),
    'bai', bai, 'sau_id', coalesce(cuoi_id, sau_id),
    'con_bai', exists (select 1 from ls.bai_nop where ma_dot = md and id > coalesce(cuoi_id, sau_id)),
    'nhat_ky', nk, 'sau_nk', coalesce(cuoi_nk, sau_nk),
    'con_nk', exists (select 1 from ls.nhat_ky where ma_dot = md and id > coalesce(cuoi_nk, sau_nk)));
  if coalesce(ls.that(d -> 'kem_phien'), false) then
    ra := ra || jsonb_build_object(
      'phien', (select coalesce(jsonb_agg(to_jsonb(p) order by p.mssv, p.th, p.lan_cuoi), '[]') from ls.phien p where p.ma_dot = md and p.sua_luc > tu),
      'hien_hanh', (select coalesce(jsonb_agg(jsonb_build_object('mssv', h.mssv, 'th', h.th, 'phien', h.phien) order by h.mssv, h.th), '[]')
                      from ls.hien_hanh h where h.ma_dot = md),
      -- luc: chuỗi HH:MM:SS như Python gio() (ghi thẳng vào _ca_thi.json)
      'ca', (select coalesce(jsonb_agg(jsonb_build_object('so', c.so, 'de1', c.de1, 'de2', c.de2, 'mo', c.mo, 'da_mo_th', c.da_mo_th, 'luc', c.luc)
                                       order by c.so), '[]') from ls.ca c where c.ma_dot = md),
      'ca_cua', (select coalesce(jsonb_object_agg(s.mssv, s.ca), '{}') from ls.thi_sinh s where s.ma_dot = md and s.ca is not null),
      'tn_chon', (select coalesce(jsonb_agg(jsonb_build_object('mssv', t.mssv, 'ids', to_jsonb(t.ids), 'dung_cho', t.dung_cho) order by t.mssv), '[]')
                    from ls.tn_chon t where t.ma_dot = md));
  end if;
  return ra;
exception when others then
  return jsonb_build_object('ok', false, 'loi', 'Lỗi máy chủ: ' || sqlerrm);
end $$;

-- Xóa đợt sau khi kéo về: mọi bài trên mạng phải có trong sha {"<thu_muc>/<ten>": sha256 của cả tệp} và khớp; thiếu, lệch thì không xóa gì.
create or replace function public.ls_cc_xoa_dot(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := d ->> 'ma_dot';
  sha jsonb := case when jsonb_typeof(d -> 'sha') = 'object' then d -> 'sha' else '{}' end;
  thieu text[];
  khac text[];
  dem jsonb;
begin
  if not exists (select 1 from ls.dot where ma_dot = md) then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  -- [16/12] chỉ quản trị xóa được đợt thật (đợt ẩn của phép kiểm thì công cụ kiểm thử tự dọn)
  if not (select an from ls.dot where ma_dot = md) and not ls.la_quan_tri(d ->> 'ma_quan_tri') then
    return jsonb_build_object('ok', false, 'can_quan_tri', true,
      'loi', 'Chưa xóa gì: chỉ quản trị (thầy Long) xóa được đợt thi trên mạng. Bài vẫn giữ nguyên trên mạng.');
  end if;
  perform ls.khoa_dot(md);
  select coalesce(array_agg(k order by k) filter (where not sha ? k), '{}'),
         coalesce(array_agg(k order by k) filter (where sha ? k and lower(sha ->> k) <> h), '{}')
    into thieu, khac
    from (select thu_muc || '/' || ten k, encode(sha256(convert_to(tep, 'UTF8')), 'hex') h from ls.bai_nop where ma_dot = md) q;
  if cardinality(thieu) + cardinality(khac) > 0 then
    return jsonb_build_object('ok', false, 'loi', 'Chưa xóa gì: ' || cardinality(thieu) || ' bài chưa có trên laptop, ' || cardinality(khac) || ' bài khác bản trên laptop.',
                              'thieu', to_jsonb(thieu), 'khac', to_jsonb(khac));
  end if;
  dem := jsonb_build_object(
    'bai_nop', (select count(*) from ls.bai_nop where ma_dot = md), 'phien', (select count(*) from ls.phien where ma_dot = md),
    'thi_sinh', (select count(*) from ls.thi_sinh where ma_dot = md), 'nhat_ky', (select count(*) from ls.nhat_ky where ma_dot = md),
    'de', (select count(*) from ls.de where ma_dot = md), 'tn_cau', (select count(*) from ls.tn_cau where ma_dot = md),
    've', (select count(*) from ls.ve where ma_dot = md), 'the_gt', (select count(*) from ls.the_gt where ma_dot = md));
  delete from ls.dot where ma_dot = md;  -- mọi bảng ls.* của đợt xóa theo (on delete cascade)
  delete from ls.dem_sai where tu_luc < now() - interval '1 hour';
  return jsonb_build_object('ok', true, 'so_bai', dem -> 'bai_nop', 'da_xoa', dem);
exception when others then
  return jsonb_build_object('ok', false, 'loi', 'Lỗi máy chủ: ' || sqlerrm);
end $$;

create or replace function public.ls_cc_tinh_trang(d jsonb) returns jsonb
language sql security definer set search_path = '' as $$
  select jsonb_build_object('ok', true, 'dot', coalesce(jsonb_agg(jsonb_build_object(
    'ma_dot', x.ma_dot, 'doi_tuong', x.doi_tuong, 'ten_dot', x.ten_dot, 'co_so', x.co_so, 'ngay_thi', x.ngay_thi, 'mo', x.mo, 'chay_thu', x.chay_thu, 'an', x.an, 'khoa_luc', ls.epoch(x.khoa_luc),
    'tao_luc', ls.epoch(x.tao_luc),
    'so_thi_sinh', (select count(*) from ls.thi_sinh s where s.ma_dot = x.ma_dot and not s.ngoai_ds),
    'so_phien', (select count(*) from ls.phien p where p.ma_dot = x.ma_dot),
    'so_dang_lam', (select count(*) from ls.hien_hanh h join ls.phien p on p.phien = h.phien where h.ma_dot = x.ma_dot and p.da_nhan is null),
    'so_bai', (select count(*) from ls.bai_nop b where b.ma_dot = x.ma_dot),
    'bai_cuoi', (select ls.epoch(max(b.nhan_luc)) from ls.bai_nop b where b.ma_dot = x.ma_dot)) order by x.tao_luc), '[]'))
  from ls.dot x
$$;

create or replace function public.ls_cc_dong_dot(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  update ls.dot set mo = false where ma_dot = d ->> 'ma_dot';
  if not found then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  perform ls.nk(d ->> 'ma_dot', 'Đóng đợt: không nhận vào mới');
  return jsonb_build_object('ok', true);
end $$;

-- [16/12] Mở khóa đợt (quản trị): bỏ khóa; mở lại nhận vào mới khi khối đó không có đợt khác đang mở.
create or replace function public.ls_cc_mo_khoa(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := d ->> 'ma_dot';
  t ls.dot;
  khac boolean;
begin
  if not ls.la_quan_tri(d ->> 'ma_quan_tri') then
    return jsonb_build_object('ok', false, 'can_quan_tri', true, 'loi', 'Sai mã quản trị.');
  end if;
  select * into t from ls.dot where ma_dot = md;
  if not found then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  perform ls.khoa_dot(md);
  khac := exists (select 1 from ls.dot where doi_tuong = t.doi_tuong and co_so = t.co_so and mo and not an and ma_dot <> md);  -- cơ sở khác: được mở song song (17/12)
  update ls.dot set khoa_luc = null, mo = case when an then mo else not khac end where ma_dot = md;
  perform ls.nk(md, 'MỞ KHÓA ĐỢT (quản trị)' || case when khac then ': đợt khác cùng khối, cùng cơ sở đang mở nên chưa nhận vào mới' else '' end);
  return jsonb_build_object('ok', true, 'mo', not khac);
end $$;

-- [16/12] App điều hành thi trên máy quản trị (Ke_hoach_app_thi_chung\Quan_tri\dieu_hanh_thi.py): kiểm bài, khóa đợt bằng khóa bí mật.
create or replace function public.ls_cc_tong_ket(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if not exists (select 1 from ls.dot where ma_dot = d ->> 'ma_dot') then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  return ls.tong_ket(d ->> 'ma_dot');
end $$;

create or replace function public.ls_cc_khoa_dot(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if not exists (select 1 from ls.dot where ma_dot = d ->> 'ma_dot') then
    return jsonb_build_object('ok', false, 'loi', 'Không có đợt này trên mạng.');
  end if;
  return jsonb_build_object('ok', true, 'khoa_luc', ls.gio(ls.dat_khoa(d ->> 'ma_dot', 'quản trị')));
end $$;

revoke execute on all functions in schema ls from public, anon, authenticated;
revoke execute on function public.ls_kt_ghi(jsonb), public.ls_cc_kiem_may(jsonb), public.ls_cc_dua_len(jsonb), public.ls_cc_nap_tn(jsonb),
  public.ls_cc_keo_ve(jsonb), public.ls_cc_xoa_dot(jsonb), public.ls_cc_tinh_trang(jsonb), public.ls_cc_dong_dot(jsonb),
  public.ls_cc_mo_khoa(jsonb), public.ls_cc_tong_ket(jsonb), public.ls_cc_khoa_dot(jsonb) from public, anon, authenticated;
grant execute on function public.ls_kt_ghi(jsonb) to anon, authenticated, service_role;
grant execute on function public.ls_cc_kiem_may(jsonb), public.ls_cc_dua_len(jsonb), public.ls_cc_nap_tn(jsonb), public.ls_cc_keo_ve(jsonb),
  public.ls_cc_xoa_dot(jsonb), public.ls_cc_tinh_trang(jsonb), public.ls_cc_dong_dot(jsonb), public.ls_cc_mo_khoa(jsonb),
  public.ls_cc_tong_ket(jsonb), public.ls_cc_khoa_dot(jsonb) to service_role;
