-- 2026-12-20: where each signup came from, referral links, and numbers for the public site.
-- Run once in the Supabase SQL editor after 0002.

-- Each business gets a short code for its referral link (bidro.ca/?ref=CODE).
-- source/medium/campaign come from the ad link (utm_ tags), or "referral", "google", "direct".
alter table businesses
  add column if not exists referral_code text unique default substr(md5(gen_random_uuid()::text), 1, 8),
  add column if not exists referred_by text,
  add column if not exists source text,
  add column if not exists medium text,
  add column if not exists campaign text,
  add column if not exists landing_page text,
  add column if not exists first_referrer text;
update businesses set referral_code = substr(md5(gen_random_uuid()::text), 1, 8) where referral_code is null;

-- Same as create_signup, plus where the person came from. Unknown referral codes are ignored.
create or replace function create_signup_v2(
  p_business_name text, p_contact_name text, p_email text, p_language text,
  p_trades text[], p_provinces text[], p_max_cents bigint,
  p_wording text, p_form_version text, p_page_url text, p_ip inet, p_user_agent text,
  p_attr jsonb default '{}'::jsonb
) returns uuid language plpgsql security definer set search_path = public as $$
declare v_id uuid; v_ref text := nullif(left(coalesce(p_attr->>'ref', ''), 16), '');
begin
  v_id := create_signup(p_business_name, p_contact_name, p_email, p_language, p_trades, p_provinces,
                        p_max_cents, p_wording, p_form_version, p_page_url, p_ip, p_user_agent);
  update businesses set
    source = nullif(left(coalesce(p_attr->>'source', ''), 80), ''),
    medium = nullif(left(coalesce(p_attr->>'medium', ''), 80), ''),
    campaign = nullif(left(coalesce(p_attr->>'campaign', ''), 120), ''),
    landing_page = nullif(left(coalesce(p_attr->>'landing', ''), 300), ''),
    first_referrer = nullif(left(coalesce(p_attr->>'referrer', ''), 300), ''),
    referred_by = (select b.referral_code from businesses b where b.referral_code = v_ref and b.id <> v_id)
  where id = v_id;
  return v_id;
end $$;
revoke execute on function create_signup_v2 from public, anon, authenticated;
grant execute on function create_signup_v2 to service_role;

-- Small numbers the website shows (open jobs per trade), written by the collector.
create table if not exists site_stats (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
alter table site_stats enable row level security; -- no policies: only the private key reads or writes it
grant all on site_stats to service_role;
