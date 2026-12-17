-- ls_1002: hàm bảng giám thị (đặc tả mục 5). Cầu nối gửi kèm `the` (thẻ đăng nhập); sai hoặc hết hạn → {ok:false, can_dang_nhap:true}.
-- Chạy sau ls_1000, ls_1001. Chạy lại được nhiều lần.

-- Đợt của thẻ giám thị còn hạn (null nếu không có).
create or replace function ls.dot_the(d jsonb) returns text
language sql stable set search_path = '' as $$
  select ma_dot from ls.the_gt where the = d ->> 'the' and het_han > now()
$$;

create or replace function ls.can_dn() returns jsonb
language sql immutable set search_path = '' as $$
  select jsonb_build_object('ok', false, 'can_dang_nhap', true)
$$;

create or replace function ls.ma_phong_moi(cu text) returns text
language plpgsql volatile set search_path = '' as $$
declare
  x text;
begin
  loop
    x := lpad((abs(('x' || encode(extensions.gen_random_bytes(4), 'hex'))::bit(32)::int::bigint) % 1000000)::text, 6, '0');
    exit when x is distinct from cu;
  end loop;
  return x;
end $$;

-- ===== POST /api/dang_nhap {ma} =====
create or replace function public.ls_gt_dang_nhap(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  tb text := ls.tb(d);
  v_the text;
  x jsonb;
begin
  x := ls.loi_dot(md, false);
  if x is not null and not ls.that(x -> 'da_khoa') then  -- đợt đã khóa: giám thị vẫn vào xem danh sách bài
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if ls.qua_sai(tb) then
    return ls.loi_sai();
  end if;
  if t.ma_gt_bam is null or ls.bam(t.muoi, d ->> 'ma') <> t.ma_gt_bam then
    perform ls.ghi_sai(tb);
    return jsonb_build_object('ok', false);
  end if;
  delete from ls.the_gt where het_han < now();
  v_the := ls.hex(16);
  insert into ls.the_gt (the, ma_dot, het_han) values (v_the, md, now() + interval '12 hours');
  return jsonb_build_object('ok', true, 'the', v_the);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_dang_nhap', sqlerrm);
end $$;

-- ===== GET /api/tinh_hinh: chép khuôn tinh_hinh() của Y3 và Y6 =====
create or replace function public.ls_gt_tinh_hinh(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
  t ls.dot;
  y3 boolean;
  bay timestamptz := now();
  co_ds boolean;
  bo1 text[];
  bo2 text[];
  may_dl jsonb;
  ip_dong text;
  w record;
  cach double precision;
  con double precision;
  canh jsonb;
  hang jsonb := '[]';
  chua jsonb;
  x jsonb;
begin
  if md is null then
    return ls.can_dn();
  end if;
  select * into t from ls.dot where ma_dot = md;
  y3 := t.doi_tuong = 'Y3';
  co_ds := exists (select 1 from ls.thi_sinh where ma_dot = md and not ngoai_ds);
  bo1 := ls.bo_de(md, '1');
  bo2 := ls.bo_de(md, '2');
  -- 40 máy dễ chọn nhầm số máy: hai thí sinh đang làm cùng số thì bảng báo
  select coalesce(jsonb_object_agg(may, n), '{}') into may_dl from (
    select p.may, count(distinct h.mssv) n from ls.hien_hanh h join ls.phien p on p.phien = h.phien
     where h.ma_dot = md and coalesce(p.may, '') <> '' and p.giai_doan is distinct from 'da_nop' group by p.may) q;
  -- [Mới] mạng khác phòng: IP đông nhất của các bài chưa nộp, khi có từ 3 máy
  select p.ip into ip_dong from ls.hien_hanh h join ls.phien p on p.phien = h.phien
   where h.ma_dot = md and coalesce(p.ip, '') <> '' and p.giai_doan is distinct from 'da_nop'
   group by p.ip having count(*) >= 3 order by count(*) desc, p.ip limit 1;

  for w in
    select h.mssv as k_mssv, h.th as k_th, p.*, s.ho_ten as ten_ds, s.dot_so, s.ngoai_ds, s.ca as ca_so, c.so as ca_sv, c.de1, c.de2
      from ls.hien_hanh h
      join ls.phien p on p.phien = h.phien
      left join ls.thi_sinh s on s.ma_dot = h.ma_dot and s.mssv = h.mssv
      left join ls.ca c on c.ma_dot = h.ma_dot and c.so = s.ca
     where h.ma_dot = md
     order by coalesce(nullif(p.may, ''), '99') collate "C", h.mssv collate "C", array_position(array['TN', '1', '2'], h.th)
  loop
    cach := extract(epoch from bay - coalesce(w.lan_cuoi, 'epoch'));
    con := case when w.giai_doan = any (case when y3 then array['TN', 'A', 'B'] else array['A', 'B'] end) and w.con_lai is not null
                then w.con_lai - extract(epoch from bay - w.luc_con_lai) end;
    canh := '[]';
    if w.giai_doan is distinct from 'da_nop' and cach > 30 then
      canh := canh || to_jsonb('mất kết nối ' || trunc(cach)::bigint || ' giây');
    end if;
    if ls.that(w.dem -> 'roi') then
      canh := canh || to_jsonb('rời cửa sổ ' || ls.chu(w.dem -> 'roi') || ' lần ('
                               || case when w.dem ? 'roi_giay' then ls.chu(w.dem -> 'roi_giay') else '0' end || ' giây)');
    end if;
    if ls.that(w.dem -> 'toan_mh') then
      canh := canh || to_jsonb('thoát toàn màn hình ' || ls.chu(w.dem -> 'toan_mh'));
    end if;
    if ls.that(w.dem -> 'dan') then
      canh := canh || to_jsonb('dán bị chặn ' || ls.chu(w.dem -> 'dan'));
    end if;
    if not co_ds then
      null;  -- chưa nạp danh sách thi: không đối chiếu
    elsif w.ten_ds is null or w.ngoai_ds then
      canh := canh || to_jsonb('MSSV ngoài danh sách'::text);
    elsif upper(btrim(regexp_replace(w.ten_ds, '\s+', ' ', 'g'))) <> upper(btrim(regexp_replace(coalesce(w.ho_ten, ''), '\s+', ' ', 'g'))) then
      canh := canh || to_jsonb('tên khác danh sách'::text);
    end if;
    if ls.that(w.trang_thai -> 'trinh_duyet') and w.trang_thai ->> 'trinh_duyet' <> 'Chrome' then
      canh := canh || to_jsonb('trình duyệt ' || ls.chu(w.trang_thai -> 'trinh_duyet'));
    end if;
    if w.khoi_phuc_tu is not null then
      canh := canh || to_jsonb('đã đổi máy'::text);
    end if;
    if y3 then
      if w.giai_doan is distinct from 'da_nop' and coalesce(w.may, '') <> '' and coalesce((may_dl ->> w.may)::int, 0) > 1 then
        canh := canh || to_jsonb('trùng số máy ' || w.may || ' với thí sinh khác');
      end if;
      if w.da_nhan is not null and w.toan_ven is false then
        canh := canh || to_jsonb('MÃ KHÔNG KHỚP'::text);
      end if;
      if w.k_th <> 'TN' and coalesce(w.de, '') <> '' and not (w.de = any (bo1)) then
        canh := canh || to_jsonb('đề ' || w.de || ' không thuộc bộ đề đợt thi này');
      end if;
      if w.ca_sv is not null and w.k_th <> 'TN' and w.de is distinct from (case w.k_th when '1' then w.de1 else w.de2 end) then
        canh := canh || to_jsonb('đề ' || coalesce(w.de, 'None') || ' khác đề của ca ' || w.ca_sv);
      end if;
    else
      if w.da_nhan is not null and w.toan_ven is false then
        canh := canh || to_jsonb('MÃ KHÔNG KHỚP'::text);
      end if;
      if coalesce(w.de, '') <> '' and not (w.de = any (ls.bo_de(md, w.k_th))) then
        canh := canh || to_jsonb('đề ' || w.de || ' không thuộc Tình huống ' || w.k_th || ' của đợt này');
      end if;
      if w.giai_doan is distinct from 'da_nop' and coalesce(w.may, '') <> '' and coalesce((may_dl ->> w.may)::int, 0) > 1 then
        canh := canh || to_jsonb('trùng số máy ' || w.may || ' với thí sinh khác');
      end if;
    end if;
    -- [Mới]
    if w.canh_thiet_bi > 0 then
      canh := canh || to_jsonb('thiết bị khác gửi bài ' || w.canh_thiet_bi || ' lần');
    end if;
    if w.seb is false then
      canh := canh || to_jsonb('không dùng SEB'::text);
    end if;
    if ip_dong is not null and w.giai_doan is distinct from 'da_nop' and coalesce(w.ip, '') <> ip_dong then
      canh := canh || to_jsonb('mạng khác phòng'::text);
    end if;
    x := jsonb_build_object('may', w.may, 'mssv', w.k_mssv, 'th', w.k_th);
    if y3 then
      x := x || jsonb_build_object('ca', w.ca_so);
    end if;
    hang := hang || jsonb_build_array(x || jsonb_build_object(
      'ho_ten', w.ho_ten, 'dot', case when w.ngoai_ds then null else w.dot_so end, 'de', w.de, 'giai_doan', w.giai_doan,
      'con_lai', con, 'cach', trunc(cach)::bigint, 'mo_B', w.mo_b_luc is not null, 'ma', w.da_nhan,
      'nhan_luc', case when w.nhan_luc is not null then ls.gio(w.nhan_luc) else '' end, 'canh_bao', canh));
  end loop;

  if y3 then
    select coalesce(jsonb_agg(jsonb_build_object('mssv', s.mssv, 'ho_ten', s.ho_ten, 'dot', s.dot_so, 'stt', s.stt_dot) order by s.stt), '[]') into chua
      from (select s0.*, row_number() over (partition by s0.dot_so order by s0.stt) stt_dot
              from ls.thi_sinh s0 where s0.ma_dot = md and not s0.ngoai_ds) s
     where s.ca is null and not exists (select 1 from ls.hien_hanh h join ls.phien p on p.phien = h.phien where h.ma_dot = md and h.mssv = s.mssv);
  else
    -- loai: chua_vao = chưa vào Tình huống 1; cho_th2 = đã nộp TH1, chưa vào TH2
    select coalesce(jsonb_agg(jsonb_build_object('mssv', q.mssv, 'ho_ten', q.ho_ten, 'dot', q.dot_so, 'stt', q.stt_dot, 'thieu', to_jsonb(q.thieu),
                                                 'loai', case when '1' = any (q.thieu) then 'chua_vao' else 'cho_th2' end) order by q.stt), '[]') into chua
      from (select s.*, row_number() over (partition by s.dot_so order by s.stt) stt_dot,
                   array(select u from unnest(array['1', '2']) u
                          where not exists (select 1 from ls.hien_hanh h join ls.phien p on p.phien = h.phien
                                             where h.ma_dot = md and h.mssv = s.mssv and h.th = u)) thieu,
                   exists (select 1 from ls.hien_hanh h join ls.phien p on p.phien = h.phien
                            where h.ma_dot = md and h.mssv = s.mssv and h.th = '1' and p.giai_doan = 'da_nop') nop1
              from ls.thi_sinh s where s.ma_dot = md and not s.ngoai_ds) q
     where '1' = any (q.thieu) or (cardinality(q.thieu) > 0 and q.nop1);
  end if;

  x := jsonb_build_object('ok', true, 'chay_thu', t.chay_thu, 'tu_dong_B', t.tu_dong_b, 'gio', ls.gio(bay),
    'dia_chi', case jsonb_typeof(t.cau_hinh -> 'dia_chi') when 'array' then t.cau_hinh -> 'dia_chi'
                    when 'string' then jsonb_build_array(t.cau_hinh -> 'dia_chi')
                    else jsonb_build_array('https://drlekimlong-svg.github.io/thi-ngoai/' || lower(t.doi_tuong) || '/') end,
    'hang', hang, 'chua_vao', chua,
    'ds', jsonb_build_object('tong', (select count(*) from ls.thi_sinh where ma_dot = md and not ngoai_ds),
                             'dot', (select coalesce(jsonb_agg(jsonb_build_array(dot_so, n) order by dot_so nulls first), '[]')
                                       from (select dot_so, count(*) n from ls.thi_sinh where ma_dot = md and not ngoai_ds group by dot_so) q)),
    -- [Mới]
    'ma_phong', t.ma_phong, 'seb_che_do', coalesce(t.cau_hinh ->> 'seb', 'bao'),
    'khoa_luc', case when t.khoa_luc is not null then ls.gio(t.khoa_luc) end,
    -- [18/12] lần máy chủ chặn trình duyệt AI (mới nhất trước, tối đa 10)
    'chan_ai', (select coalesce(jsonb_agg(jsonb_build_object('luc', ls.gio(n.luc), 'dong', n.dong) order by n.id desc), '[]')
                  from (select id, luc, dong from ls.nhat_ky where ma_dot = md and dong like 'CHẶN TRÌNH DUYỆT AI%' order by id desc limit 10) n));
  if y3 then
    x := x || jsonb_build_object(
      'ca', (select coalesce(jsonb_agg(jsonb_build_object('so', c.so, 'de', jsonb_build_object('1', c.de1, '2', c.de2), 'mo', c.mo, 'luc', c.luc,
                                                          'da_mo_th', c.da_mo_th,
                                                          'so_sv', (select count(*) from ls.thi_sinh s where s.ma_dot = md and s.ca = c.so)) order by c.so), '[]')
               from ls.ca c where c.ma_dot = md),
      'ds_de', to_jsonb(bo1),
      'da_thi', (select coalesce(jsonb_agg(u order by u collate "C"), '[]') from unnest(t.da_thi) u),
      'dot', jsonb_build_object('bo_mon', t.bo_mon, 'ten_dot', t.ten_dot, 'ngay_thi', t.ngay_thi));
  else
    x := x || jsonb_build_object('dot', jsonb_build_object('bo_mon', t.bo_mon, 'ten_dot', t.ten_dot, 'ngay_thi', t.ngay_thi,
                                                           'so_de', cardinality(ls.bo_de(md, 'tat_ca'))));
  end if;
  return x;
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_tinh_hinh', sqlerrm);
end $$;

-- ===== POST /api/mo_ca {de1, de2, sua} (Y3) =====
create or replace function public.ls_gt_mo_ca(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
  t ls.dot;
  d1 text := case when ls.that(d -> 'de1') then ls.chu(d -> 'de1') else '' end;
  d2 text := case when ls.that(d -> 'de2') then ls.chu(d -> 'de2') else '' end;
  sua boolean := ls.that(d -> 'sua');
  cu ls.ca;
  co_cu boolean;
  trung text[];
  v_so int;
  nhom jsonb;
begin
  if md is null then
    return ls.can_dn();
  end if;
  select * into t from ls.dot where ma_dot = md;
  if t.doi_tuong <> 'Y3' then
    return jsonb_build_object('ok', false, 'loi', 'Đợt thi này không chia ca.');
  end if;
  if not (d1 = any (ls.bo_de(md, '1'))) or not (d2 = any (ls.bo_de(md, '1'))) then
    return jsonb_build_object('ok', false, 'loi', 'Số đề không có trong bộ đề của đợt thi này.');
  end if;
  if d1 = d2 then
    return jsonb_build_object('ok', false, 'loi', 'Hai tình huống phải là hai đề khác nhau.');
  end if;
  perform ls.khoa_dot(md);
  select * into cu from ls.ca where ma_dot = md and mo order by so limit 1;
  co_cu := found;
  if sua then
    if not co_cu then
      return jsonb_build_object('ok', false, 'loi', 'Không có ca đang mở để sửa.');
    end if;
    if cu.da_mo_th then
      return jsonb_build_object('ok', false, 'loi', 'Đã có thí sinh vào tình huống của ca ' || cu.so || ', không sửa đề được nữa.');
    end if;
  end if;
  select array(select u from unnest(array[d1, d2]) with ordinality q (u, k)
                where exists (select 1 from ls.ca c where c.ma_dot = md and not (sua and c.so = cu.so) and u in (c.de1, c.de2))
                order by k) into trung;
  if cardinality(trung) > 0 then
    return jsonb_build_object('ok', false, 'loi', 'Đề ' || array_to_string(trung, ', ') || ' đã dùng cho ca trước. Nhóm này phải bốc thăm đề khác.');
  end if;
  if sua then
    update ls.ca set de1 = d1, de2 = d2 where ma_dot = md and so = cu.so;
    v_so := cu.so;
  else
    if co_cu then
      update ls.ca set mo = false where ma_dot = md and so = cu.so;
    end if;
    v_so := (select count(*) + 1 from ls.ca where ma_dot = md);
    insert into ls.ca (ma_dot, so, de1, de2, mo, luc) values (md, v_so, d1, d2, true, ls.gio());
  end if;
  perform ls.nk(md, case when sua then 'SỬA' else 'MỞ' end || ' CA ' || v_so || ': tình huống 1 đề ' || d1 || ', tình huống 2 đề ' || d2);
  nhom := t.tinh_huong -> 'nhom';
  return jsonb_build_object('ok', true, 'canh',
    case when ls.that(nhom -> d1) and nhom -> d1 = nhom -> d2 then 'Lưu ý: hai đề cùng nhóm vấn đề (' || ls.chu(nhom -> d1) || ').' else '' end);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_mo_ca', sqlerrm);
end $$;

-- ===== POST /api/dong_ca =====
create or replace function public.ls_gt_dong_ca(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
  v_so int;
begin
  if md is null then
    return ls.can_dn();
  end if;
  perform ls.khoa_dot(md);
  for v_so in select so from ls.ca where ma_dot = md and mo order by so loop
    update ls.ca set mo = false where ma_dot = md and so = v_so;
    perform ls.nk(md, 'ĐÓNG CA ' || v_so || ': không nhận thêm thí sinh');
  end loop;
  return jsonb_build_object('ok', true);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_dong_ca', sqlerrm);
end $$;

-- ===== POST /api/mo_B {mssv, th} =====
create or replace function public."ls_gt_mo_B"(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
begin
  if md is null then
    return ls.can_dn();
  end if;
  insert into ls.cho_b (ma_dot, mssv, th) values (md, ls.chu(d -> 'mssv'), ls.chu(d -> 'th')) on conflict do nothing;
  perform ls.nk(md, 'Giám thị cho mở Phần B: ' || ls.chu(d -> 'mssv')
                    || case when (select doi_tuong from ls.dot where ma_dot = md) = 'Y6' then ' TH' || ls.chu(d -> 'th') else '' end);
  return jsonb_build_object('ok', true);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_mo_B', sqlerrm);
end $$;

-- ===== POST /api/tu_dong_B {bat} =====
create or replace function public."ls_gt_tu_dong_B"(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
  bat boolean := ls.that(d -> 'bat');
begin
  if md is null then
    return ls.can_dn();
  end if;
  update ls.dot set tu_dong_b = bat where ma_dot = md;
  perform ls.nk(md, 'Tự mở Phần B khi nộp A: ' || case when bat then 'BẬT' else 'TẮT' end);
  return jsonb_build_object('ok', true);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_tu_dong_B', sqlerrm);
end $$;

-- ===== [Mới] đổi mã phòng (6 chữ số): chỉ chặn người vào mới =====
create or replace function public.ls_gt_doi_ma_phong(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
  moi text;
begin
  if md is null then
    return ls.can_dn();
  end if;
  update ls.dot set ma_phong = ls.ma_phong_moi(ma_phong) where ma_dot = md returning ma_phong into moi;
  perform ls.nk(md, 'Giám thị đổi mã phòng');
  return jsonb_build_object('ok', true, 'ma_phong', moi);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_doi_ma_phong', sqlerrm);
end $$;

-- ===== [16/12] Kiểm bài cuối buổi: mỗi thí sinh (danh sách + người ngoài danh sách đã vào) một dòng, mỗi phần một ô =====
-- Ô phần: đã nộp {nop: giờ, de, ma, toan_ven, so_lan} | đang làm {dang: giai đoạn, cach: giây từ tin cuối} | chưa vào {}.
-- Lõi dùng chung cho bảng giám thị (ls_gt_tong_ket, theo thẻ) và app điều hành của quản trị (ls_cc_tong_ket, khóa bí mật).
create or replace function ls.tong_ket(md text) returns jsonb
language plpgsql stable set search_path = '' as $$
declare
  t ls.dot;
  ph text[];
  hang jsonb;
begin
  select * into t from ls.dot where ma_dot = md;
  ph := case when t.doi_tuong = 'Y3' then array['TN', '1', '2'] else array['1', '2'] end;
  with ai as (
    select s.mssv, s.ho_ten, s.dot_so, s.stt, s.ca, s.ngoai_ds from ls.thi_sinh s where s.ma_dot = md
    union all
    select x.mssv, null, null, null, null, true
      from (select mssv from ls.hien_hanh where ma_dot = md union select mssv from ls.bai_nop where ma_dot = md) x
     where not exists (select 1 from ls.thi_sinh s where s.ma_dot = md and s.mssv = x.mssv)
  ), so as (
    select ai.*, case when not ai.ngoai_ds then row_number() over (partition by ai.ngoai_ds, ai.dot_so order by ai.stt) end stt_dot from ai
  )
  select coalesce(jsonb_agg(jsonb_build_object(
           'mssv', so.mssv, 'dot', so.dot_so, 'stt', so.stt_dot, 'ngoai_ds', so.ngoai_ds, 'ca', so.ca,
           'ho_ten', coalesce(so.ho_ten, (select p.ho_ten from ls.phien p where p.ma_dot = md and p.mssv = so.mssv
                                           order by p.lan_cuoi desc nulls last limit 1)),
           'phan', (select jsonb_object_agg(u, coalesce(
               (select jsonb_build_object('nop', ls.gio(max(b.nhan_luc)), 'so_lan', count(*),
                                          'de', (array_agg(b.de order by b.id desc))[1], 'ma', (array_agg(b.ma order by b.id desc))[1],
                                          'toan_ven', bool_and(b.toan_ven))
                  from ls.bai_nop b where b.ma_dot = md and b.mssv = so.mssv and b.th = u having count(*) > 0),
               (select jsonb_build_object('dang', p.giai_doan, 'cach', trunc(extract(epoch from now() - coalesce(p.lan_cuoi, p.sua_luc)))::bigint)
                  from ls.hien_hanh h join ls.phien p on p.phien = h.phien where h.ma_dot = md and h.mssv = so.mssv and h.th = u),
               '{}'::jsonb)) from unnest(ph) u))
         order by so.ngoai_ds, so.dot_so nulls last, so.stt nulls last, so.mssv collate "C"), '[]')
    into hang from so;
  return jsonb_build_object('ok', true, 'doi_tuong', t.doi_tuong, 'phan', to_jsonb(ph), 'gio', ls.gio(),
    'khoa_luc', case when t.khoa_luc is not null then ls.gio(t.khoa_luc) end, 'hang', hang);
end $$;

create or replace function public.ls_gt_tong_ket(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
begin
  if md is null then
    return ls.can_dn();
  end if;
  return ls.tong_ket(md);
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_tong_ket', sqlerrm);
end $$;

-- ===== [16/12] Khóa đợt (giám thị, sau khi kiểm đủ bài): đóng đợt và mọi ca, thí sinh không vào, lưu, nộp được nữa.
-- Bài đã nộp giữ nguyên trên mạng; chỉ quản trị mở khóa (ls_cc_mo_khoa) hay xóa (ls_cc_xoa_dot). =====
-- Lõi khóa đợt (ai: ai khóa, ghi nhật ký); trả giờ khóa. Đã khóa thì giữ giờ cũ, không ghi lại.
create or replace function ls.dat_khoa(md text, ai text) returns timestamptz
language plpgsql set search_path = '' as $$
declare
  v timestamptz;
  cu timestamptz;
begin
  perform ls.khoa_dot(md);
  select khoa_luc into cu from ls.dot where ma_dot = md;
  update ls.dot set khoa_luc = coalesce(khoa_luc, now()), mo = false where ma_dot = md returning khoa_luc into v;
  update ls.ca set mo = false where ma_dot = md and mo;
  if cu is null then
    perform ls.nk(md, 'KHÓA ĐỢT (' || ai || '): thí sinh không vào, không lưu, không nộp được nữa; bài đã nộp vẫn giữ trên mạng');
  end if;
  return v;
end $$;

create or replace function public.ls_gt_khoa_dot(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.dot_the(d);
begin
  if md is null then
    return ls.can_dn();
  end if;
  return jsonb_build_object('ok', true, 'khoa_luc', ls.gio(ls.dat_khoa(md, 'giám thị, ' || ls.ip())));
exception when others then
  return ls.loi_may_chu(md, 'ls_gt_khoa_dot', sqlerrm);
end $$;

revoke execute on all functions in schema ls from public, anon, authenticated;
revoke execute on function public.ls_gt_dang_nhap(jsonb), public.ls_gt_tinh_hinh(jsonb), public.ls_gt_mo_ca(jsonb), public.ls_gt_dong_ca(jsonb),
  public."ls_gt_mo_B"(jsonb), public."ls_gt_tu_dong_B"(jsonb), public.ls_gt_doi_ma_phong(jsonb), public.ls_gt_tong_ket(jsonb),
  public.ls_gt_khoa_dot(jsonb) from public, anon, authenticated;
grant execute on function public.ls_gt_dang_nhap(jsonb), public.ls_gt_tinh_hinh(jsonb), public.ls_gt_mo_ca(jsonb), public.ls_gt_dong_ca(jsonb),
  public."ls_gt_mo_B"(jsonb), public."ls_gt_tu_dong_B"(jsonb), public.ls_gt_doi_ma_phong(jsonb), public.ls_gt_tong_ket(jsonb),
  public.ls_gt_khoa_dot(jsonb) to anon, authenticated, service_role;
