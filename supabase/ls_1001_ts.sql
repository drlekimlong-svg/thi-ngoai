-- ls_1001: hàm thí sinh (đặc tả mục 4). Mỗi hàm thay một đường /api/... của may_chu_thi.py (Y3, Y6): cùng tham số, cùng JSON.
-- Chạy sau ls_1000. Chạy lại được nhiều lần. Biến cục bộ không trùng tên cột (plpgsql báo lỗi khi mơ hồ).

-- Mốc bắt đầu bài như Python bd(): t.bat_dau_A, (Y3) t.bat_dau_TN, không có thì 0.
create or replace function ls.bd(x jsonb, y3 boolean) returns double precision
language sql immutable set search_path = '' as $$
  select coalesce(nullif(ls.so(x -> 't' -> 'bat_dau_A'), 0), case when y3 then nullif(ls.so(x -> 't' -> 'bat_dau_TN'), 0) end, 0)
$$;

-- Chặn máy không chạy SEB khi đợt đặt bat_buoc (trừ thiết bị giám thị đã cho phép bằng ls_kiem_gt).
create or replace function ls.chan_seb(p_ma_dot text, p_tb text) returns jsonb
language sql stable set search_path = '' as $$
  select jsonb_build_object('ok', false, 'loi', 'Bài thi phải mở bằng Safe Exam Browser. Báo giám thị.')
    from ls.dot x
   where x.ma_dot = p_ma_dot and x.cau_hinh ->> 'seb' = 'bat_buoc' and not ls.la_seb(x.cau_hinh ->> 'ua_seb')
     and not exists (select 1 from ls.ngoai_le n where n.ma_dot = p_ma_dot and n.thiet_bi = p_tb)
$$;

-- [Mới] Thiết bị đã được mở đề này cho thí sinh này (vé từ vao, luu, tiep_tuc; hoặc đã gõ đúng mã thật ở ls_mo_de, ghi với mssv '').
-- Trên Internet, thiếu điều kiện này thì người ngoài phòng biết MSSV gọi thẳng ls_luu, ls_nop chiếm trước bài của bạn khác.
create or replace function ls.co_ve(p_ma_dot text, p_mssv text, p_de text, p_tb text) returns boolean
language sql stable set search_path = '' as $$
  select exists (select 1 from ls.ve where ma_dot = p_ma_dot and mssv in (p_mssv, '') and de = p_de and thiet_bi = coalesce(p_tb, ''))
$$;

-- ===== GET /api/chao =====
create or replace function public.ls_chao(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  x jsonb;
begin
  if md is null or md = '!nhieu' then
    -- [17/12] nhieu_dot: hai đợt cùng khối thi song song (Y3 An Bình, Y3 NDGĐ), cầu nối hiện nút chọn nhóm rồi gửi dot=<mã đợt>
    return jsonb_build_object('may_chu_thi', true, 'chay_thu', false, 'mssv', null, 'dot_thi', null, 'dot_mo', false) || ls.loi_dot(md, false)
      || case when md = '!nhieu' then jsonb_build_object('nhieu_dot',
           (select jsonb_agg(jsonb_build_object('ma_dot', o.ma_dot, 'bo_mon', o.bo_mon, 'ten_dot', o.ten_dot) order by o.bo_mon, o.tao_luc)
              from ls.dot o where o.mo and not o.an and o.doi_tuong = coalesce(nullif(d ->> 'doi_tuong', ''), o.doi_tuong))) else '{}' end;
  end if;
  x := ls.loi_ai(md, true);
  if x is not null then
    return jsonb_build_object('may_chu_thi', true, 'chay_thu', false, 'mssv', null, 'dot_thi', null, 'dot_mo', false) || x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if t.khoa_luc is not null then
    return jsonb_build_object('may_chu_thi', true, 'chay_thu', t.chay_thu, 'mssv', null, 'dot_thi', null, 'dot_mo', false) || ls.loi_khoa(md);
  end if;
  x := jsonb_build_object('ma_dot', t.ma_dot, 'co_so', t.co_so, 'bo_mon', t.bo_mon);
  if t.doi_tuong = 'Y6' then
    x := x || jsonb_build_object('ten_dot', t.ten_dot);
  end if;
  if t.ngay_thi <> '' then
    x := x || jsonb_build_object('ngay_thi', t.ngay_thi);
  end if;
  if cardinality(t.de_chon) > 0 then
    x := x || jsonb_build_object('tinh_huong', jsonb_build_object('1', to_jsonb(ls.bo_de(md, '1')),
                                                                  '2', to_jsonb(ls.bo_de(md, case when t.doi_tuong = 'Y6' then '2' else '1' end))));
  end if;
  -- [Mới] mssv: null (không gửi danh sách băm); dot_mo: đợt còn nhận vào mới không
  return jsonb_build_object('may_chu_thi', true, 'chay_thu', t.chay_thu, 'mssv', null, 'dot_thi', x, 'dot_mo', t.mo);
exception when others then
  return ls.loi_may_chu(md, 'ls_chao', sqlerrm) || jsonb_build_object('may_chu_thi', true);
end $$;

-- ===== POST /api/vao (Y3) {mssv, ma_phong, thiet_bi} =====
create or replace function public.ls_vao(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  tb text := ls.tb(d);
  m text := coalesce(d ->> 'mssv', '');
  ts ls.thi_sinh;
  c ls.ca;
  r ls.phien;
  tiep text;
  v_de text;
  x jsonb;
  k ls.dot;
begin
  if m !~ '^\d{4,15}$' then
    return jsonb_build_object('ok', false, 'loi', 'MSSV không hợp lệ.');
  end if;
  x := coalesce(ls.loi_ai(md, true), ls.loi_dot(md, true));
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if t.doi_tuong <> 'Y3' then
    return jsonb_build_object('ok', false, 'loi', 'Đợt thi này không vào theo ca.');
  end if;
  select * into ts from ls.thi_sinh where ma_dot = md and mssv = m;
  -- [17/12] Hai đợt thi song song: MSSV ngoài danh sách đợt này mà có trong danh sách đợt kia thì không nhận, chỉ sang đúng nhóm.
  -- Chỉ trả lời khi mã phòng đúng của một trong hai đợt (không để người ngoài dò MSSV).
  if ts.ca is null and coalesce(ts.ngoai_ds, true) then
    select o.* into k from ls.thi_sinh s join ls.dot o on o.ma_dot = s.ma_dot
     where s.mssv = m and not s.ngoai_ds and o.ma_dot <> md and o.doi_tuong = t.doi_tuong and o.mo and o.an = t.an limit 1;
    if found and (ts.vao_tb = tb or ls.chuan(d ->> 'ma_phong') in (t.ma_phong, k.ma_phong)) then
      return jsonb_build_object('ok', false, 'doi_dot', jsonb_build_object('ma_dot', k.ma_dot, 'bo_mon', k.bo_mon, 'ten_dot', k.ten_dot),
        'loi', 'MSSV này thuộc danh sách của ' || k.bo_mon || '. Chuyển sang đúng nhóm rồi vào lại.');
    end if;
  end if;
  -- [Mới] mã phòng; cùng thiết bị đã qua mã phòng thì không hỏi lại (đổi mã chỉ chặn người vào mới)
  if tb is null or ts.vao_tb is distinct from tb then
    if ls.qua_sai(tb) then
      return ls.loi_sai();
    end if;
    if t.ma_phong is null or ls.chuan(d ->> 'ma_phong') <> t.ma_phong then
      perform ls.ghi_sai(tb);
      return jsonb_build_object('ok', false, 'loi', 'Mã phòng không đúng. Xem mã giám thị ghi trên bảng.');
    end if;
  end if;
  x := ls.chan_seb(md, tb);
  if x is not null then
    return x;
  end if;
  if tb is not null then
    insert into ls.thi_sinh (ma_dot, mssv, ngoai_ds, vao_tb) values (md, m, true, tb)
    on conflict (ma_dot, mssv) do update set vao_tb = excluded.vao_tb;
  end if;

  select * into c from ls.ca where ma_dot = md and so = ts.ca;
  if not found then
    if not exists (select 1 from ls.ca where ma_dot = md and mo) then
      return jsonb_build_object('ok', true, 'ca', null);
    end if;
    perform ls.khoa_dot(md);  -- gán ca: khóa cả đợt, chỉ khi phải gán
    select * into c from ls.ca where ma_dot = md and so = (select ca from ls.thi_sinh where ma_dot = md and mssv = m);
    if not found then
      select * into c from ls.ca where ma_dot = md and mo order by so limit 1;
      if not found then
        return jsonb_build_object('ok', true, 'ca', null);
      end if;
      insert into ls.thi_sinh (ma_dot, mssv, ca, ngoai_ds) values (md, m, c.so, true)
      on conflict (ma_dot, mssv) do update set ca = excluded.ca;
    end if;
  end if;

  select u.v into tiep
    from unnest(array['TN', '1', '2']) with ordinality u (v, i)
   where not exists (select 1 from ls.bai_nop b where b.ma_dot = md and b.mssv = m and b.th = u.v)
   order by u.i limit 1;
  if tiep is null then
    return jsonb_build_object('ok', true, 'xong_het', true);
  end if;
  select p.* into r from ls.hien_hanh h join ls.phien p on p.phien = h.phien where h.ma_dot = md and h.mssv = m and h.th = tiep;
  if found and r.da_nhan is null then
    return jsonb_build_object('ok', true, 'dang_lam', true, 'tiep', tiep);
  end if;
  if tiep <> 'TN' and not c.da_mo_th then
    perform ls.khoa_dot(md);  -- đã có thí sinh nhận đề tình huống: từ đây không sửa đề của ca được nữa
    update ls.ca set da_mo_th = true where ma_dot = md and so = c.so returning * into c;
  end if;
  v_de := case tiep when 'TN' then 'TN' when '1' then c.de1 else c.de2 end;
  -- [Mới] ma là vé (ls.ve) của phần kế tiếp, gắn thiết bị; không phải mã thật của đợt
  return jsonb_build_object('ok', true, 'ca', jsonb_build_object('so', c.so, 'de', jsonb_build_object('1', c.de1, '2', c.de2)), 'tiep', tiep,
                            'ma', ls.cap_ve(md, m, tiep, case when tiep = 'TN' then 'TN' else 'A' end, v_de, tb));
exception when others then
  return ls.loi_may_chu(md, 'ls_vao', sqlerrm);
end $$;

-- ===== POST /api/mo_de {de, phan, ma, mssv?, thiet_bi} =====
create or replace function public.ls_mo_de(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  tb text := ls.tb(d);
  v_de text := coalesce(d ->> 'de', '');
  v_phan text := coalesce(d ->> 'phan', '');
  v_ma text := coalesce(d ->> 'ma', '');
  v ls.ve;
  dung boolean := false;
  m text;
  v_ids text[];
  v_dp text;
  v_cau jsonb;
  v_anh jsonb;
  n int;
  nd jsonb;
  dp jsonb := '{}';
  b jsonb;
  v_de2 text;
  x jsonb;
begin
  x := coalesce(ls.loi_ai(md, true), ls.loi_dot(md, true));
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if v_phan = 'TN' and t.doi_tuong = 'Y3' then
    v_de := 'TN';
  elsif v_phan not in ('A', 'B') or not exists (select 1 from ls.de where ma_dot = md and de = v_de and phan = v_phan) then
    return jsonb_build_object('ok', false);
  end if;
  x := ls.chan_seb(md, tb);
  if x is not null then
    return x;
  end if;
  -- 1. vé đúng đề, phần, thiết bị
  if v_ma ~ '^[0-9a-f]{24}$' then
    select * into v from ls.ve where ve = v_ma and ma_dot = md;
    dung := found and v.phan = v_phan and v.de = v_de and v.thiet_bi = coalesce(tb, '');
    m := v.mssv;
  end if;
  -- 2. mã thật của đợt (Y6 gõ mã A trên phiếu; giám thị gõ mã khi cần)
  if not dung then
    if ls.qua_sai(tb) then
      return ls.loi_sai();
    end if;
    dung := exists (select 1 from ls.ma_de where ma_dot = md and de = v_de and phan = v_phan and ma_bam = ls.bam(t.muoi, v_ma));
    m := d ->> 'mssv';
    if v_phan = 'TN' and coalesce(m, '') !~ '^\d{4,15}$' then
      dung := false;
    end if;
    if not dung then
      perform ls.ghi_sai(tb);
      perform ls.nk(md, case when v_phan = 'TN' then 'Sai mã hoặc MSSV khi mở trắc nghiệm (' || ls.ip() || ')'
                             else 'Sai mã mở Phần ' || v_phan || ' đề ' || v_de || ' (' || ls.ip() || ')' end);
      return jsonb_build_object('ok', false);
    end if;
    perform ls.cap_ve(md, case when v_phan = 'TN' then m else '' end, case when v_phan = 'TN' then 'TN' else '' end, v_phan, v_de, tb);
  end if;
  -- [16/12] Y6: MSSV đã nộp tình huống này thì không mở lại Phần A (thi thử 16/12: 7 lượt nộp lại cùng tình huống trong một đợt).
  -- App gửi mssv, th khi mở Phần A; xét sau khi mã đúng để người ngoài không dò được ai đã nộp.
  if t.doi_tuong = 'Y6' and v_phan = 'A' and coalesce(d ->> 'mssv', '') ~ '^\d{4,15}$'
     and exists (select 1 from ls.bai_nop where ma_dot = md and mssv = d ->> 'mssv' and th = coalesce(d ->> 'th', '')) then
    return jsonb_build_object('ok', false, 'da_nop', true,
      'loi', 'MSSV ' || (d ->> 'mssv') || ' đã nộp Tình huống ' || (d ->> 'th') || ' rồi. Mỗi tình huống chỉ làm một lần; cần làm lại thì báo giám thị.');
  end if;

  if v_phan = 'TN' then
    perform ls.khoa_ts(md, m);
    select ids into v_ids from ls.tn_chon where ma_dot = md and mssv = m;
    if not found then  -- MSSV ngoài danh sách: bộ dự phòng chưa dùng đầu tiên, ghi lại cho MSSV đó
      perform ls.khoa_dot(md);
      select mssv, ids into v_dp, v_ids from ls.tn_chon where ma_dot = md and mssv like '\_du\_phong\_%' and dung_cho is null order by mssv limit 1;
      if not found then
        return jsonb_build_object('ok', false, 'loi', 'Hết bộ câu trắc nghiệm dự phòng cho MSSV ngoài danh sách. Báo giám thị.');
      end if;
      update ls.tn_chon set dung_cho = m where ma_dot = md and mssv = v_dp;
      insert into ls.tn_chon (ma_dot, mssv, ids) values (md, m, v_ids);
    end if;
    select coalesce(jsonb_agg(q.cau order by u.i), '[]'), count(q.id) into v_cau, n
      from unnest(v_ids) with ordinality u (k, i) left join ls.tn_cau q on q.ma_dot = md and q.id = u.k;
    if n <> cardinality(v_ids) then
      raise exception 'thiếu câu trắc nghiệm trên máy chủ';
    end if;
    select coalesce(jsonb_object_agg(a.ten, a.du_lieu), '{}'), count(*) into v_anh, n
      from ls.tn_anh a where a.ma_dot = md and a.ten in (select e ->> 'anh' from jsonb_array_elements(v_cau) e where ls.that(e -> 'anh'));
    if n <> (select count(distinct e ->> 'anh') from jsonb_array_elements(v_cau) e where ls.that(e -> 'anh')) then
      raise exception 'thiếu ảnh trắc nghiệm trên máy chủ';
    end if;
    perform ls.nk(md, m || ': mở trắc nghiệm (' || ls.ip() || ')');
    return jsonb_build_object('ok', true, 'noi_dung', jsonb_build_object('cau', v_cau, 'anh', v_anh));
  end if;

  perform ls.nk(md, 'Mở Phần ' || v_phan || ' đề ' || v_de || ' (' || ls.ip() || ')');
  select noi_dung into nd from ls.de where ma_dot = md and de = v_de and phan = v_phan;
  x := jsonb_build_object('ok', true, 'noi_dung', nd);
  if v_phan = 'A' then  -- [Mới, 4.9] dự phòng mất mạng: bản mã Phần B của đề này (+ Y3: Phần A của Tình huống 2)
    select jsonb_build_object('ma_hoa', ma_hoa, 'vo', vo) into b from ls.de where ma_dot = md and de = v_de and phan = 'B' and ma_hoa is not null;
    if found then
      dp := dp || jsonb_build_object('B', b);
    end if;
    if t.doi_tuong = 'Y3' and v.th = '1' then
      select q.de2 into v_de2 from ls.thi_sinh s join ls.ca q on q.ma_dot = s.ma_dot and q.so = s.ca where s.ma_dot = md and s.mssv = v.mssv;
      select jsonb_build_object('de', v_de2, 'ma_hoa', ma_hoa, 'vo', vo) into b from ls.de where ma_dot = md and de = v_de2 and phan = 'A' and ma_hoa is not null;
      if found then
        dp := dp || jsonb_build_object('A2', b);
      end if;
    end if;
    if dp <> '{}' then
      x := x || jsonb_build_object('du_phong', dp);
    end if;
  end if;
  return x;
exception when others then
  return ls.loi_may_chu(md, 'ls_mo_de', sqlerrm);
end $$;

-- ===== POST /api/luu {phien, mang, trang_thai, con_lai, thiet_bi} =====
create or replace function public.ls_luu(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text;
  t ls.dot;
  tb text := ls.tb(d);
  p text := coalesce(d ->> 'phien', '');
  s jsonb := case when jsonb_typeof(d -> 'trang_thai') = 'object' then d -> 'trang_thai' else '{}' end;
  m text := case when ls.that(s -> 'mssv') then ls.chu(s -> 'mssv') else '' end;
  v_th text := case when ls.that(s -> 'th') then ls.chu(s -> 'th') else '' end;
  y3 boolean;
  r ls.phien;  -- chỉ vài cột: đọc cả dòng là giải nén cả bài nháp (trang_thai) mỗi lần lưu
  hh ls.phien;
  v_hh text;
  ra jsonb := jsonb_build_object('ok', true);
  x jsonb;
begin
  select ma_dot into md from ls.phien where phien = p;
  if md is null then
    md := ls.chon_dot(d);
    x := ls.loi_dot(md, false);
  else
    x := ls.loi_khoa(md);
  end if;
  x := coalesce(ls.loi_ai(md, false), x);
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  y3 := t.doi_tuong = 'Y3';
  if p !~ '^[0-9a-f]{16}$' or m !~ '^\d{4,15}$' or not (v_th = any (case when y3 then array['TN', '1', '2'] else array['1', '2'] end)) then
    return jsonb_build_object('ok', false, 'loi', 'thiếu mã phiên, MSSV hoặc tình huống');
  end if;
  perform ls.khoa_ts(md, m);
  select phien, da_nhan, bi_thay, thiet_bi, mo_b_luc into r.phien, r.da_nhan, r.bi_thay, r.thiet_bi, r.mo_b_luc from ls.phien where phien = p;
  if found then
    if r.da_nhan is not null then
      return jsonb_build_object('ok', true);  -- gói lưu đi trước lúc nộp đến sau: bài đã nộp, không ghi đè trạng thái
    end if;
    if r.bi_thay then
      return jsonb_build_object('ok', false, 'chuyen_may', true);
    end if;
    if r.thiet_bi is not null and r.thiet_bi is distinct from tb then  -- [Mới] khóa thiết bị
      update ls.phien set canh_thiet_bi = canh_thiet_bi + 1, sua_luc = now() where phien = p;
      return jsonb_build_object('ok', false, 'thiet_bi_khac', true);
    end if;
  end if;
  select phien into v_hh from ls.hien_hanh where ma_dot = md and mssv = m and th = v_th;
  if v_hh is not null and v_hh <> p then
    select * into hh from ls.phien where phien = v_hh;
    if hh.thiet_bi is not null and hh.thiet_bi is distinct from tb then  -- [Mới] máy khác: không thay, báo giám thị
      update ls.phien set canh_thiet_bi = canh_thiet_bi + 1, sua_luc = now() where phien = v_hh;
      return jsonb_build_object('ok', false, 'thiet_bi_khac', true);
    end if;
    if ls.bd(s, y3) > ls.bd(hh.trang_thai, y3) then
      perform ls.nk(md, m || case when y3 then '' else ' TH' || v_th end || ': bắt đầu phiên mới trên máy ' || ls.chu(s -> 'may') || ', thay phiên cũ');
      update ls.hien_hanh set phien = p where ma_dot = md and mssv = m and th = v_th;
    else
      return jsonb_build_object('ok', false, 'chuyen_may', true);
    end if;
  elsif v_hh is null then
    if not ls.co_ve(md, m, s ->> 'de', tb) then  -- [Mới] bài mới chỉ từ thiết bị đã được mở đề
      return jsonb_build_object('ok', false, 'loi', 'Máy này chưa mở đề của bài này. Báo giám thị.');
    end if;
    insert into ls.hien_hanh (ma_dot, mssv, th, phien) values (md, m, v_th, p);
    perform ls.nk(md, m || ' ' || ls.chu(s -> 'ho_ten') || ': vào '
                      || case when not y3 then 'Tình huống ' || v_th when v_th = 'TN' then 'trắc nghiệm' else 'tình huống ' || v_th end
                      || ', máy ' || ls.chu(s -> 'may') || ', đề ' || ls.chu(s -> 'de') || ' (' || ls.ip() || ')');
  end if;
  insert into ls.phien as q (phien, ma_dot, mssv, th, thiet_bi, ho_ten, de, ca, may, giai_doan, con_lai, luc_con_lai, lan_cuoi,
                             mang, dem, ip, ua, seb, trang_thai, sua_luc)
  values (p, md, m, v_th, tb, s ->> 'ho_ten', s ->> 'de', s ->> 'ca', s ->> 'may', s ->> 'giai_doan', ls.so(d -> 'con_lai'), now(), now(),
          d ->> 'mang', case when jsonb_typeof(s -> 'dem') = 'object' then s -> 'dem' else '{}' end, ls.ip(), ls.ua(),
          ls.la_seb(t.cau_hinh ->> 'ua_seb'), s, now())
  on conflict (phien) do update set
    mssv = excluded.mssv, th = excluded.th, thiet_bi = coalesce(q.thiet_bi, excluded.thiet_bi), ho_ten = excluded.ho_ten, de = excluded.de,
    ca = excluded.ca, may = excluded.may, giai_doan = excluded.giai_doan, con_lai = excluded.con_lai, luc_con_lai = excluded.luc_con_lai,
    lan_cuoi = excluded.lan_cuoi, mang = excluded.mang, dem = excluded.dem, ip = excluded.ip, ua = excluded.ua, seb = excluded.seb,
    trang_thai = excluded.trang_thai, sua_luc = excluded.sua_luc
  returning mo_b_luc into r.mo_b_luc;
  -- Nhả Phần B: máy báo đã nộp A (kèm hash_A), bật tự mở hoặc giám thị cho mở. [Mới] ma_B là vé.
  if s ->> 'giai_doan' = 'cho_B' and ls.that(s -> 't' -> 'nop_A') and ls.that(s -> 'hash_A')
     and exists (select 1 from ls.de where ma_dot = md and de = s ->> 'de' and phan = 'B') then
    if t.tu_dong_b or exists (select 1 from ls.cho_b where ma_dot = md and mssv = m and th = v_th) then
      ra := ra || jsonb_build_object('ma_B', ls.cap_ve(md, m, v_th, 'B', s ->> 'de', tb));
      if r.mo_b_luc is null then
        update ls.phien set mo_b_luc = now(), hash_a = s ->> 'hash_A' where phien = p;
        perform ls.nk(md, m || case when y3 then '' else ' TH' || v_th end || ': đã nộp Phần A, mở Phần B (đề ' || ls.chu(s -> 'de') || ')');
      end if;
    end if;
  end if;
  return ra;
exception when others then
  return ls.loi_may_chu(md, 'ls_luu', sqlerrm);
end $$;

-- ===== POST /api/nop {phien, may, tep, pdf, thiet_bi} =====
create or replace function public.ls_nop(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text;
  t ls.dot;
  tb text := ls.tb(d);
  y3 boolean;
  v_tep text := case when jsonb_typeof(d -> 'tep') = 'string' then d ->> 'tep' else '' end;
  v_pdf text := case when jsonb_typeof(d -> 'pdf') = 'string' then d ->> 'pdf' else '' end;
  p text := coalesce(d ->> 'phien', '');
  obj jsonb;
  nd jsonb;
  i int;
  j int;
  goc text;
  h text;
  v_ma text;
  tv boolean;
  m text;
  v_de text;
  v_th text;
  v_dot int;
  tm text;
  goc_ten text;
  v_ten text;
  lan int := 1;
  da_co boolean := false;
  v_sha text;
  r ls.phien;
  co_r boolean;
  x jsonb;
begin
  select ma_dot into md from ls.phien where phien = p;
  if md is null then
    md := ls.chon_dot(d);
    x := ls.loi_dot(md, false);
  else
    x := ls.loi_khoa(md);
  end if;
  x := coalesce(ls.loi_ai(md, true), x);
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  y3 := t.doi_tuong = 'Y3';
  begin
    obj := v_tep::jsonb;
    nd := obj -> 'noi_dung';
    if jsonb_typeof(nd) is distinct from 'object' then
      raise exception 'không có noi_dung';
    end if;
  exception when others then
    return jsonb_build_object('ok', false, 'loi', 'tệp bài làm hỏng');
  end;
  -- Đoạn được băm: từ ngay sau "noi_dung": (lần đầu) tới trước dấu } cuối, như Python
  i := strpos(v_tep, '"noi_dung":');
  if i = 0 then
    return jsonb_build_object('ok', false, 'loi', 'tệp bài làm hỏng');
  end if;
  j := length(v_tep) - strpos(reverse(v_tep), '}') + 1;
  goc := substr(v_tep, i + 11, greatest(0, j - i - 11));
  h := encode(sha256(convert_to(goc, 'UTF8')), 'hex');
  v_ma := upper(substr(h, 1, 4) || '-' || substr(h, 5, 4) || '-' || substr(h, 9, 4));
  tv := jsonb_typeof(obj -> 'sha256') = 'string' and obj ->> 'sha256' = h
        and jsonb_typeof(obj -> 'ma_xac_thuc') = 'string' and obj ->> 'ma_xac_thuc' = v_ma;
  tv := coalesce(tv, false);
  m := case when ls.that(nd -> 'mssv') then ls.chu(nd -> 'mssv') else '' end;
  v_de := case when ls.that(nd -> 'de') then ls.chu(nd -> 'de') else '' end;
  v_th := case when ls.that(nd -> 'tinh_huong') then ls.chu(nd -> 'tinh_huong') else '' end;
  m := case when m ~ '^\d{4,15}$' then m else 'khong_ro' end;
  v_de := case when v_de ~ '^\d{2}$' then v_de else 'xx' end;
  -- Y6 như Python; Y3 Python giữ nguyên th, ở đây th lạ cũng đổi thành 'x' để tên tệp kéo về không có ký tự lạ
  v_th := case when v_th = any (case when y3 then array['TN', '1', '2'] else array['1', '2'] end) then v_th else 'x' end;
  select dot_so into v_dot from ls.thi_sinh where ma_dot = md and mssv = m and not ngoai_ds;
  tm := case when coalesce(v_dot, 0) <> 0 then 'Dot' || v_dot else 'Khac' end;

  perform ls.khoa_ts(md, m);
  select * into r from ls.phien where phien = p and ma_dot = md;
  co_r := found;
  if co_r and r.thiet_bi is not null and r.thiet_bi is distinct from tb then  -- [Mới] khóa thiết bị
    update ls.phien set canh_thiet_bi = canh_thiet_bi + 1, sua_luc = now() where phien = p;
    return jsonb_build_object('ok', false, 'thiet_bi_khac', true);
  end if;
  if not co_r and not ls.co_ve(md, m, case when v_th = 'TN' then 'TN' else v_de end, tb) then  -- [Mới] như ls_luu
    return jsonb_build_object('ok', false, 'loi', 'Máy này chưa mở đề của bài này. Báo giám thị.');
  end if;
  goc_ten := case when y3 and v_th = 'TN' then 'BaiLam_' || m || '_TN' else 'BaiLam_' || m || '_TH' || v_th || '_De' || v_de end;
  v_ten := goc_ten;
  loop
    select sha256 into v_sha from ls.bai_nop where ma_dot = md and thu_muc = tm and ten = v_ten;
    exit when not found;
    if v_sha is not distinct from (obj ->> 'sha256') then
      da_co := true;  -- máy gửi lại cùng một bài vì chưa nghe trả lời: không ghi lại, báo đã nhận
      exit;
    end if;
    lan := lan + 1;
    v_ten := goc_ten || '_lan' || lan;
  end loop;
  if not da_co then
    insert into ls.bai_nop (ma_dot, mssv, th, de, thu_muc, ten, tep, sha256, ma, toan_ven, phien)
    values (md, m, v_th, v_de, tm, v_ten, v_tep, obj ->> 'sha256', v_ma, tv, nullif(p, ''));
  end if;
  -- Bài đã lưu chắc chắn; biên nhận có lỗi vẫn phải báo đã nhận.
  begin
    if v_pdf <> '' and length(decode(v_pdf, 'base64')) > 0 then
      update ls.bai_nop set pdf = v_pdf where ma_dot = md and thu_muc = tm and ten = v_ten and pdf is null;
    end if;
  exception when others then
    perform ls.nk(md, m || case when y3 then '' else ' TH' || v_th end || ': không lưu được biên nhận: ' || sqlerrm);
  end;
  if not co_r and y3 and p ~ '^[0-9a-f]{16}$' and m <> 'khong_ro' and v_th in ('TN', '1', '2') then
    -- Nộp nhanh trước gói lưu đầu tiên: vẫn phải có dòng trên bảng giám thị (chỉ Y3, như Python)
    insert into ls.phien (phien, ma_dot, mssv, th, thiet_bi, ho_ten, de, ca, may, trang_thai, ip, ua, seb)
    values (p, md, m, v_th, tb, nd ->> 'ho_ten', nd ->> 'de', nd ->> 'ca', d ->> 'may', '{}', ls.ip(), ls.ua(), ls.la_seb(t.cau_hinh ->> 'ua_seb'))
    returning * into r;
    insert into ls.hien_hanh (ma_dot, mssv, th, phien) values (md, m, v_th, p)
    on conflict (ma_dot, mssv, th) do update set phien = excluded.phien;
    co_r := true;
  end if;
  if co_r and r.da_nhan is null then
    update ls.phien set giai_doan = 'da_nop', da_nhan = v_ma, nhan_luc = now(), toan_ven = tv, lan_cuoi = now(),
                        tep = tm || '\' || v_ten || '.json', trang_thai = trang_thai - 'tl' - 'nhap', sua_luc = now()
     where phien = p;
  end if;
  if da_co then
    perform ls.nk(md, m || case when y3 then '' else ' TH' || v_th end || ': máy gửi lại bài đã nhận (' || ls.ip() || '), báo đã nhận');
  else
    perform ls.nk(md, m || ' ' || ls.chu(nd -> 'ho_ten') || ': '
                      || case when not y3 then 'NỘP BÀI Tình huống ' || v_th || ', đề ' || v_de
                              when v_th = 'TN' then 'NỘP TRẮC NGHIỆM' else 'NỘP TÌNH HUỐNG ' || v_th || ', đề ' || v_de end
                      || ', mã xác thực ' || v_ma || case when tv then '' else ' – CẢNH BÁO: mã không khớp nội dung' end
                      || ' → ' || tm || '\' || v_ten || '.json');
  end if;
  return jsonb_build_object('ok', true, 'ma', v_ma, 'toan_ven', tv);
exception when others then
  return ls.loi_may_chu(md, 'ls_nop', sqlerrm);
end $$;

-- ===== POST /api/kiem_nop {mssv, sha256, th (Y6)} =====
create or replace function public.ls_kiem_nop(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  y3 boolean;
  m text := coalesce(d ->> 'mssv', '');
  v_sha text := coalesce(d ->> 'sha256', '');
  v_th text := case when ls.that(d -> 'th') then ls.chu(d -> 'th') else '' end;
  v_dot int;
  x jsonb;
begin
  x := ls.loi_dot(md, false);
  if x is not null and not ls.that(x -> 'da_khoa') then  -- chỉ đọc: đợt đã khóa vẫn trả lời bài đã nhận chưa
    return x;
  end if;
  y3 := (select doi_tuong = 'Y3' from ls.dot where ma_dot = md);
  if m !~ '^\d{4,15}$' or v_sha !~ '^[0-9a-f]{64}$' or (not y3 and v_th not in ('1', '2')) then
    return jsonb_build_object('ok', false);
  end if;
  select dot_so into v_dot from ls.thi_sinh where ma_dot = md and mssv = m and not ngoai_ds;
  return jsonb_build_object('ok', true, 'da_nhan', exists (
    select 1 from ls.bai_nop where ma_dot = md and mssv = m and thu_muc = case when coalesce(v_dot, 0) <> 0 then 'Dot' || v_dot else 'Khac' end
       and (y3 or th = v_th) and sha256 = v_sha));
exception when others then
  return ls.loi_may_chu(md, 'ls_kiem_nop', sqlerrm);
end $$;

-- ===== POST /api/tiep_tuc {phien, thiet_bi}: tải lại trang giữa chừng → vé của phần đang làm =====
create or replace function public.ls_tiep_tuc(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  r ls.phien;
  tb text := ls.tb(d);
begin
  select * into r from ls.phien where phien = coalesce(d ->> 'phien', '');
  if not found or r.bi_thay then
    return jsonb_build_object('ok', false);
  end if;
  if ls.loi_khoa(r.ma_dot) is not null then
    return ls.loi_khoa(r.ma_dot);
  end if;
  if ls.loi_ai(r.ma_dot, false) is not null then
    return ls.loi_ai(r.ma_dot, false);
  end if;
  if r.thiet_bi is not null and r.thiet_bi is distinct from tb then  -- [Mới] chỉ đúng thiết bị của phiên
    return jsonb_build_object('ok', false, 'thiet_bi_khac', true);
  end if;
  if r.giai_doan = 'TN' then
    return jsonb_build_object('ok', true, 'ma', ls.cap_ve(r.ma_dot, r.mssv, 'TN', 'TN', 'TN', tb));
  end if;
  if r.giai_doan in ('A', 'B') and exists (select 1 from ls.de where ma_dot = r.ma_dot and de = r.de and phan = r.giai_doan)
     -- Phần B chỉ khi máy chủ đã nhả B, hoặc máy đã báo nộp A (Python tin giai_doan do máy gửi)
     and (r.giai_doan = 'A' or r.mo_b_luc is not null or (ls.that(r.trang_thai -> 't' -> 'nop_A') and ls.that(r.trang_thai -> 'hash_A'))) then
    return jsonb_build_object('ok', true, 'ma', ls.cap_ve(r.ma_dot, r.mssv, r.th, r.giai_doan, r.de, tb));
  end if;
  return jsonb_build_object('ok', false);
exception when others then
  return ls.loi_may_chu(r.ma_dot, 'ls_tiep_tuc', sqlerrm);
end $$;

-- ===== POST /api/khoi_phuc {mssv, ma_gt, thiet_bi}: giám thị chuyển bài sang máy mới =====
create or replace function public.ls_khoi_phuc(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  tb text := ls.tb(d);
  m text := btrim(coalesce(d ->> 'mssv', ''));
  cu ls.phien;
  moi text := ls.hex(8);
  x jsonb;
begin
  x := coalesce(ls.loi_ai(md, true), ls.loi_dot(md, false));
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if ls.qua_sai(tb) then
    return ls.loi_sai();
  end if;
  if t.ma_gt_bam is null or ls.bam(t.muoi, d ->> 'ma_gt') <> t.ma_gt_bam then
    perform ls.ghi_sai(tb);
    return jsonb_build_object('ok', false, 'loi', 'Mã giám thị không đúng.');
  end if;
  perform ls.khoa_ts(md, m);
  if not exists (select 1 from ls.hien_hanh h join ls.phien p on p.phien = h.phien where h.ma_dot = md and h.mssv = m) then
    return jsonb_build_object('ok', false, 'loi', 'Máy chủ chưa có bài đang làm của MSSV này.');
  end if;
  select p.* into cu from ls.hien_hanh h join ls.phien p on p.phien = h.phien
   where h.ma_dot = md and h.mssv = m and p.da_nhan is null
   order by coalesce(p.lan_cuoi, 'epoch') desc limit 1;
  if not found then
    return jsonb_build_object('ok', false, 'loi', case when t.doi_tuong = 'Y3' then 'Thí sinh này đã nộp bài.' else 'Thí sinh này đã nộp bài các tình huống đã làm.' end);
  end if;
  insert into ls.phien (phien, ma_dot, mssv, th, thiet_bi, ho_ten, de, ca, may, giai_doan, con_lai, luc_con_lai, lan_cuoi, mang, dem, ip, ua, seb,
                        trang_thai, mo_b_luc, hash_a, da_nhan, nhan_luc, toan_ven, tep, bi_thay, khoi_phuc_tu, canh_thiet_bi, sua_luc)
  select moi, ma_dot, mssv, th, tb, ho_ten, de, ca, may, giai_doan, con_lai, luc_con_lai, now(), mang, dem, ls.ip(), ls.ua(), ls.la_seb(t.cau_hinh ->> 'ua_seb'),
         trang_thai, mo_b_luc, hash_a, da_nhan, nhan_luc, toan_ven, tep, false, cu.phien, 0, now()
    from ls.phien where phien = cu.phien;
  update ls.phien set bi_thay = true, sua_luc = now() where phien = cu.phien;
  update ls.hien_hanh set phien = moi where ma_dot = md and mssv = m and th = cu.th;
  perform ls.nk(md, m || case when t.doi_tuong = 'Y3' then '' else ' TH' || cu.th end || ': giám thị chuyển bài từ máy ' || coalesce(cu.may, 'None')
                    || ' sang máy mới (' || ls.ip() || ')');
  return jsonb_build_object('ok', true, 'trang_thai', cu.trang_thai, 'phien_moi', moi);
exception when others then
  return ls.loi_may_chu(md, 'ls_khoi_phuc', sqlerrm);
end $$;

-- ===== POST /api/kiem_gt {ma, thiet_bi}: mọi ngoại lệ của giám thị trên máy thí sinh =====
create or replace function public.ls_kiem_gt(d jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  md text := ls.chon_dot(d);
  t ls.dot;
  tb text := ls.tb(d);
  dung boolean;
  x jsonb;
begin
  x := coalesce(ls.loi_ai(md, true), ls.loi_dot(md, false));
  if x is not null then
    return x;
  end if;
  select * into t from ls.dot where ma_dot = md;
  if ls.qua_sai(tb) then
    return ls.loi_sai();
  end if;
  dung := t.ma_gt_bam is not null and ls.bam(t.muoi, d ->> 'ma') = t.ma_gt_bam;
  if not dung then
    perform ls.ghi_sai(tb);
  elsif tb is not null then  -- [Mới] thiết bị giám thị đã cho phép (vào khi chưa SEB ở chế độ bat_buoc)
    insert into ls.ngoai_le (ma_dot, thiet_bi) values (md, tb) on conflict do nothing;
  end if;
  return jsonb_build_object('ok', dung);
exception when others then
  return ls.loi_may_chu(md, 'ls_kiem_gt', sqlerrm);
end $$;

revoke execute on all functions in schema ls from public, anon, authenticated;
revoke execute on function public.ls_chao(jsonb), public.ls_vao(jsonb), public.ls_mo_de(jsonb), public.ls_luu(jsonb), public.ls_nop(jsonb),
  public.ls_kiem_nop(jsonb), public.ls_tiep_tuc(jsonb), public.ls_khoi_phuc(jsonb), public.ls_kiem_gt(jsonb) from public, anon, authenticated;
grant execute on function public.ls_chao(jsonb), public.ls_vao(jsonb), public.ls_mo_de(jsonb), public.ls_luu(jsonb), public.ls_nop(jsonb),
  public.ls_kiem_nop(jsonb), public.ls_tiep_tuc(jsonb), public.ls_khoi_phuc(jsonb), public.ls_kiem_gt(jsonb) to anon, authenticated, service_role;
