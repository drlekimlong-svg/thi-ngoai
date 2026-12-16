-- ls_1900: CHỈ CHẠY TRÊN DỰ ÁN THỬ. Dọn lược đồ ls sau phép kiểm (không đụng xq, th của XQ). Chỉ service_role.
-- {tien_to: 'KIEM_L1_'}: chỉ xóa các đợt có mã bắt đầu bằng tiền tố đó (các gói kiểm song song trên cùng dự án);
-- không gửi tiền tố: xóa mọi đợt, đếm sai, nhật ký; kiem_may chỉ xóa dòng MSSV giả 9999… (từ 10/12 là bản ghi thật của sinh viên).
create or replace function public.ls_kiem_xoa_het(d jsonb default '{}') returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  tt text := nullif(d ->> 'tien_to', '');
  n int;
begin
  -- [16/12] thi thật có thể chạy trên dự án thử: theo tiền tố chỉ xóa đợt ẩn của phép kiểm; xóa hết thì đòi mã quản trị
  if tt is not null then
    delete from ls.dot where starts_with(ma_dot, tt) and an;  -- mọi bảng của đợt xóa theo (on delete cascade)
    get diagnostics n = row_count;
    return jsonb_build_object('ok', true, 'so_dot', n);
  end if;
  if not ls.la_quan_tri(d ->> 'ma_quan_tri') then
    return jsonb_build_object('ok', false, 'can_quan_tri', true, 'loi', 'Xóa hết lược đồ ls cần mã quản trị.');
  end if;
  select count(*) into n from ls.dot;
  delete from ls.dot where true;
  delete from ls.dem_sai where true;
  delete from ls.kiem_may where mssv like '9999%';
  delete from ls.nhat_ky where true;
  return jsonb_build_object('ok', true, 'so_dot', n);
end $$;

revoke execute on function public.ls_kiem_xoa_het(jsonb) from public, anon, authenticated;
grant execute on function public.ls_kiem_xoa_het(jsonb) to service_role;
