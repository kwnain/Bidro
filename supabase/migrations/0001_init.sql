-- Bidro database, first version (0001_init.sql)

create extension if not exists pgcrypto;

-- Who can use the admin pages (you). The server checks this table.
create table admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

-- One row per signup
create table businesses (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid unique references auth.users(id) on delete set null, -- linked on first sign-in
  business_name text not null,
  contact_name text not null,
  email text not null unique check (email = lower(email)),
  language text not null default 'en' check (language in ('en','fr')),
  status text not null default 'active' check (status in ('active','paused','unsubscribed')),
  paused_until date,
  unsubscribe_token uuid not null unique default gen_random_uuid(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Proof of consent for Canada's anti-spam law (CASL)
create table consents (
  id bigint generated always as identity primary key,
  business_id uuid not null references businesses(id) on delete cascade,
  email text not null,
  consent_type text not null default 'express' check (consent_type in ('express')),
  wording text not null,        -- the exact checkbox text shown
  language text not null check (language in ('en','fr')),
  form_version text not null,   -- e.g. signup-v1
  page_url text not null,
  ip_address inet,
  user_agent text,
  given_at timestamptz not null default now(),
  withdrawn_at timestamptz,
  withdrawn_how text check (withdrawn_how in ('email_link','account_page','reply','admin'))
);

-- What each business wants
create table preferences (
  business_id uuid primary key references businesses(id) on delete cascade,
  trades text[] not null default '{}',                -- codes from trades.yaml
  provinces text[] not null default '{}',             -- ON, QC, ...
  cities text[] not null default '{}',                -- optional narrowing
  include_keywords text[] not null default '{}',
  skip_keywords text[] not null default '{}',         -- typed by the customer
  learned_skip_keywords text[] not null default '{}', -- added after 3 'wrong trade' answers
  max_contract_value_cents bigint check (max_contract_value_cents > 0),
  updated_at timestamptz not null default now()
);

-- Each tender site (the collector keeps this in step with sources.yaml)
create table sources (
  id text primary key,          -- same id as sources.yaml, e.g. canadabuys
  name text not null,
  url text not null,
  method text not null check (method in ('open_data','alert_inbox','by_hand','blocked')),
  status text not null default 'off' check (status in ('on','off','blocked')),
  credit_line text,             -- licence credit shown beside its data
  terms_note text,
  last_success_at timestamptz,
  last_error text
);

-- Every tender found
create table tenders (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references sources(id),
  source_ref text not null,     -- the reference number on the notice
  buyer text not null,
  title text not null,
  description text,             -- short, from the notice; never full documents
  posting_url text not null,
  province text,
  city text,
  unspsc_codes text[] not null default '{}',
  category text check (category in ('goods','services','construction')),
  language text check (language in ('en','fr','both')),
  published_at timestamptz,
  closes_at timestamptz,
  site_meeting_at timestamptz,
  site_meeting_mandatory boolean,
  estimated_value_cents bigint,
  addenda_count int not null default 0,
  content_hash text,            -- changes when the notice changes
  status text not null default 'open' check (status in ('open','closed','cancelled','awarded')),
  first_seen_at timestamptz not null default now(),
  last_changed_at timestamptz not null default now(),
  unique (source_id, source_ref)
);
create index tenders_closes_at_idx on tenders (closes_at);
create index tenders_codes_idx on tenders using gin (unspsc_codes);

-- Published bid results, used for the price ranges in alert emails (not shown publicly)
create table results (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references sources(id),
  source_ref text not null,
  tender_id uuid references tenders(id) on delete set null,
  buyer text not null,
  title text not null,
  province text,
  city text,
  unspsc_codes text[] not null default '{}',
  trade text,                   -- trade code, set by the matcher
  awarded_at date,
  winner text,
  winning_price_cents bigint,
  bidder_count int,
  all_prices_cents bigint[],    -- only when the buyer published them
  source_url text not null,
  first_seen_at timestamptz not null default now(),
  unique (source_id, source_ref)
);
create index results_lookup_idx on results (trade, province, awarded_at desc);

-- Each email sent
create table sends (
  id bigint generated always as identity primary key,
  business_id uuid not null references businesses(id) on delete cascade,
  kind text not null check (kind in ('alert','welcome','quote','unsubscribed','other')),
  send_date date not null default current_date, -- Toronto date of the send
  subject text not null,
  match_count int not null default 0,
  resend_id text,
  status text not null default 'queued' check (status in ('queued','sent','bounced','complained','failed')),
  sent_at timestamptz,
  opened_at timestamptz,
  clicked_at timestamptz,
  created_at timestamptz not null default now()
);
-- Never two alerts to one business on the same day
create unique index one_alert_per_day on sends (business_id, send_date) where kind = 'alert';

-- A tender matched to a business
create table matches (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references businesses(id) on delete cascade,
  tender_id uuid not null references tenders(id) on delete cascade,
  score int not null check (score between 0 and 100),
  reasons text[] not null default '{}', -- e.g. code match, title keyword
  note text,                            -- the short note in the email
  past_results_line text,
  section text check (section in ('closing_soon','updated','new')),
  send_id bigint references sends(id) on delete set null,
  action_token uuid not null unique default gen_random_uuid(), -- for the email buttons
  response text not null default 'none' check (response in ('none','not_for_me','wants_help')),
  not_for_me_reason text check (not_for_me_reason in ('wrong_trade','too_big','too_far','other')),
  responded_at timestamptz,
  created_at timestamptz not null default now(),
  unique (business_id, tender_id)
);

-- Bid help requests and quotes
create table requests (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references businesses(id) on delete cascade,
  tender_id uuid references tenders(id) on delete set null,
  match_id uuid references matches(id) on delete set null,
  status text not null default 'new' check (status in
    ('new','call_booked','call_done','quoted','accepted','declined','in_progress','submitted','result_in','closed')),
  customer_notes text,
  call_at timestamptz,
  hours_estimate numeric(5,1),
  hourly_rate_cents int not null default 10000, -- about $100/hr
  quote_cents bigint,          -- fixed price sent to the customer, before tax
  quote_due_at timestamptz,    -- one business day after the call
  quote_sent_at timestamptz,
  invoice_url text,            -- Stripe invoice link
  invoice_paid_at timestamptz,
  hours_actual numeric(5,1),
  bid_submitted_at timestamptz,
  outcome text check (outcome in ('won','lost','cancelled','unknown')),
  debrief_notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- One row per nightly run
create table collector_runs (
  id bigint generated always as identity primary key,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  status text not null default 'running' check (status in ('running','ok','partial','failed')),
  tenders_new int not null default 0,
  tenders_updated int not null default 0,
  results_new int not null default 0,
  emails_sent int not null default 0,
  errors text[] not null default '{}'
);

-- Keep updated_at current
create or replace function touch_updated_at() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
create trigger businesses_touch before update on businesses for each row execute function touch_updated_at();
create trigger preferences_touch before update on preferences for each row execute function touch_updated_at();
create trigger requests_touch before update on requests for each row execute function touch_updated_at();

-- Signup: business, settings and consent saved together, or not at all.
-- Called only by the website server with the private key.
create or replace function create_signup(
  p_business_name text, p_contact_name text, p_email text, p_language text,
  p_trades text[], p_provinces text[], p_max_cents bigint,
  p_wording text, p_form_version text, p_page_url text, p_ip inet, p_user_agent text
) returns uuid language plpgsql security definer set search_path = public as $$
declare v_id uuid; v_email text := lower(trim(p_email));
begin
  insert into businesses (business_name, contact_name, email, language)
    values (p_business_name, p_contact_name, v_email, p_language) returning id into v_id;
  insert into preferences (business_id, trades, provinces, max_contract_value_cents)
    values (v_id, p_trades, p_provinces, p_max_cents);
  insert into consents (business_id, email, wording, language, form_version, page_url, ip_address, user_agent)
    values (v_id, v_email, p_wording, p_language, p_form_version, p_page_url, p_ip, p_user_agent);
  return v_id;
end $$;

-- Unsubscribe from the one-click email link. Takes effect at once.
create or replace function unsubscribe(p_token uuid, p_how text) returns boolean
language plpgsql security definer set search_path = public as $$
declare v_id uuid;
begin
  select id into v_id from businesses where unsubscribe_token = p_token;
  if v_id is null then return false; end if;
  update businesses set status = 'unsubscribed' where id = v_id;
  update consents set withdrawn_at = now(), withdrawn_how = p_how
    where business_id = v_id and withdrawn_at is null;
  return true;
end $$;

-- On first magic-link sign-in, connect the login to the business with that email
create or replace function link_owner() returns uuid
language plpgsql security definer set search_path = public as $$
declare v_id uuid;
begin
  update businesses set owner_id = auth.uid()
    where email = lower(auth.jwt() ->> 'email') and owner_id is null
    returning id into v_id;
  return v_id;
end $$;

-- Access: start from nothing, then allow only what's listed
revoke all on all tables in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;
revoke execute on function create_signup, unsubscribe, link_owner from public, anon, authenticated;

grant select (id, name, method, status, credit_line) on sources to anon, authenticated;
-- results stay private: they appear only inside alert emails, never on a public page
grant select on tenders to authenticated;
grant select on businesses, preferences, matches, requests to authenticated;
grant update (business_name, contact_name, language) on businesses to authenticated;
grant update (trades, provinces, cities, include_keywords, skip_keywords, max_contract_value_cents)
  on preferences to authenticated;
grant update (response, not_for_me_reason, responded_at) on matches to authenticated;
grant insert (business_id, tender_id, match_id, customer_notes) on requests to authenticated;
grant execute on function link_owner to authenticated;

alter table admins enable row level security;
alter table businesses enable row level security;
alter table consents enable row level security;
alter table preferences enable row level security;
alter table sources enable row level security;
alter table tenders enable row level security;
alter table results enable row level security;
alter table sends enable row level security;
alter table matches enable row level security;
alter table requests enable row level security;
alter table collector_runs enable row level security;
-- admins, consents, sends and collector_runs get no policies: only the private key reaches them.

create policy "public reads sources" on sources for select to anon, authenticated using (true);
-- no public policy on results (service key only)
create policy "customers read tenders" on tenders for select to authenticated using (true);

create policy "read own business" on businesses for select to authenticated
  using (owner_id = auth.uid());
create policy "update own business" on businesses for update to authenticated
  using (owner_id = auth.uid()) with check (owner_id = auth.uid());

create policy "read own preferences" on preferences for select to authenticated
  using (business_id in (select id from businesses where owner_id = auth.uid()));
create policy "update own preferences" on preferences for update to authenticated
  using (business_id in (select id from businesses where owner_id = auth.uid()))
  with check (business_id in (select id from businesses where owner_id = auth.uid()));

create policy "read own matches" on matches for select to authenticated
  using (business_id in (select id from businesses where owner_id = auth.uid()));
create policy "answer own matches" on matches for update to authenticated
  using (business_id in (select id from businesses where owner_id = auth.uid()))
  with check (business_id in (select id from businesses where owner_id = auth.uid()));

create policy "read own requests" on requests for select to authenticated
  using (business_id in (select id from businesses where owner_id = auth.uid()));
create policy "ask for bid help" on requests for insert to authenticated
  with check (business_id in (select id from businesses where owner_id = auth.uid()));
