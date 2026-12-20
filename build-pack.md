# Bidro build pack for Claude Code

Dec 13, 2026 · @Mohammed

This is the one document you hand Claude Code when the build starts. It pulls together what we settled in the Business plan, the Build plan and the Bidro website design brief, and turns it into a spec Claude Code can build from one step at a time. Where this pack and the older docs differ, this pack wins.

## How to use this pack

1. Make a folder on your home PC called `bidro`, and open Claude Code in it.
2. Save the section "CLAUDE.md for the project" below as a file called `CLAUDE.md` in that folder. Claude Code reads it at the start of every session.
3. Save this whole pack as `docs/build-pack.md`, and the design brief as `docs/design-brief.md`, in the same folder.
4. Build one phase at a time from "Build order". Start each phase with: "Read docs/build-pack.md. Build phase N. Stop when its done-when checks pass and show me."
5. Don't start the next phase until you've seen the current one working yourself.

## What Bidro is, in one paragraph

Bidro sends small Canadian contractors the public tenders that fit them, every weekday at 6 a.m. when there is something new, for free. Each match shows what similar jobs sold for before, from published bid results. When a business wants help, it books a free 15-minute bid-or-skip call, and Mohammed quotes a fixed price to prepare the whole bid (about $100 an hour of his time). The customer always sets their own price and submits the bid themselves.

## Decided tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Website | Astro, hosted on Cloudflare Pages (free plan) | Fast, simple pages, built-in English and French routes |
| Domain | bidro.ca at Porkbun, pointed to Cloudflare | Cheapest .ca to keep |
| Database and accounts | Supabase (Postgres), free plan | Signups and "My account" work while the home PC is off |
| Sign-in for customers | Supabase email magic link, no passwords | Nothing for customers to forget |
| Emails | Resend, sending from alerts@bidro.ca | Free up to 3,000 a month |
| Payments | Stripe invoices, sent by hand from the Stripe dashboard at first | No payment code to build until bid help sells |
| Collector and matcher | Python 3 on the home PC, run nightly by Windows Task Scheduler | Free, and the PC already runs Claude Code |
| Writing match notes | Claude API, smallest model that writes good notes | Keeps the monthly cost low |
| Business email | Google Workspace on bidro.ca | Your own inbox for customers and buyers |

## CLAUDE.md for the project

```markdown
# Bidro

Bidro emails small Canadian contractors matching public tenders every weekday at 6 a.m. (only when there is something new), free, with past bid results for similar jobs. Paid work is bid help, quoted per project. Read docs/build-pack.md before any work.

## Rules
- Build only the phase you were asked for. Stop when its done-when checks pass and show the result.
- Never send email to anyone but mohammed's test address until the phase says live sending is on.
- Never collect from a source marked "blocked" in sources.yaml. bids&tenders stays blocked until written permission arrives.
- Respect each source's robots.txt and terms. One request every few seconds per site, with a clear user agent naming Bidro and a contact address.
- Every customer-facing page and email exists in English and French.
- Every email carries an unsubscribe link that works in one click, and the mailing address, as Canada's anti-spam law (CASL) requires.
- Store the consent record for every signup: time, page, wording shown, and IP.
- Secrets live only in .env, never in code or git.
- No Cycom data, clients, pricing or files anywhere in this project.
- Plain, human copy. No AI-sounding phrases, no em-dashes in customer copy.

## Layout
- site/        Astro website (Cloudflare Pages)
- collector/   Python nightly jobs (home PC)
- db/          Supabase SQL migrations
- emails/      Email templates (EN/FR)
- docs/        build-pack.md, design-brief.md
```

## Data the system stores

All tables live in Supabase so the website and the home PC see the same data.

| Table | What it holds | Key fields |
| --- | --- | --- |
| businesses | One row per signup | name, contact name, email, language (en/fr), province, created\_at, status (active, paused, unsubscribed) |
| consent | Proof of opt-in for CASL | business\_id, time, page, wording shown, IP |
| preferences | What each business wants | business\_id, trades, regions served, keywords to include, keywords to skip, max contract size |
| sources | Each tender site | name, URL, how it's read (feed, page, by hand), status (on, blocked, by hand), notes on terms |
| tenders | Every tender found | source\_id, buyer, title, reference number, posting URL, closing date, site meeting date, category, region, summary, addenda count, first\_seen |
| results | Published bid results | buyer, tender reference, title, category, region, award date, winner, winning price, number of bidders, all prices if published, source URL |
| matches | A tender matched to a business | business\_id, tender\_id, score, reason, note, sent\_at, response (not for me, wants help, none) |
| sends | Each morning email | business\_id, sent\_at, match count, opened, clicked |
| requests | Bid help requests | business\_id, tender\_id, status (new, call booked, quoted, won quote, lost quote, submitted, result in), hours estimate, quote amount, invoice paid, bid result |

### Database setup

This is the exact first version of the database. Claude Code saves it as `supabase/migrations/0001_init.sql` and runs it on the free Supabase project in phase 2. Where it differs from the table above, follow this.

What changed from the table above, in plain words:

- **Two small tables added:** `admins` (who can open the admin pages, just you at first) and `collector_runs` (one row per night, so the morning summary and any failures are on record).
- **Money is stored in cents** as whole numbers, so $1,250.00 is 125000. No rounding errors.
- **Emails are stored in lowercase** so the same person can't sign up twice with different capitals.
- **Every email button has its own token.** "Not for me", "I want bid help" and "Unsubscribe" work in one click without signing in, and nobody can guess another customer's link.
- **Only one alert per business per day.** The database itself refuses a second one, so a bug can't spam a customer.
- **No full tender documents are stored.** Only the notice details and a short summary, with a link to the official posting. This keeps us inside the sites' terms.

Who can see and change what:

| Who | Can read | Can change |
| --- | --- | --- |
| Anyone on the website | Past results, the list of sources | Nothing |
| A signed-in customer | Their own business, settings, matches and bid help requests; tender details | Their name, language, trades, areas, keywords, max job size; their answer on a match; a new bid help request |
| The website server and the home PC | Everything | Everything, using the private service key |
| You on the admin pages | Everything | Everything, through the server, after it checks you're in `admins` |

The private service key lives only in the home PC's `.env` file and in Cloudflare's encrypted settings. It never goes in browser code or in git.

```sql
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

-- Published bid results (the free past results perk)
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
grant select on results to anon, authenticated;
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
create policy "public reads results" on results for select to anon, authenticated using (true);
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
```

### How the server uses it

- **Signup form:** the server calls `create_signup` with the exact checkbox wording and the page's address, then sends the welcome email.
- **First sign-in:** after the magic link, the website calls `link_owner` once so the login sees its own business.
- **Email buttons:** "Not for me" and "I want bid help" open a server page with the match's `action_token`. "Unsubscribe" calls `unsubscribe` with the business's token. None of them needs a password.
- **Pause and unsubscribe from My account:** go through the server too, so the consent record stays right.
- **Admin pages:** the server checks that the signed-in user is in `admins`, then uses the private key.
- **A customer asks to be deleted:** you delete their row in `businesses` and everything tied to it goes with it. Note the date in a private log first.

### Done when

1. The file runs without errors on a fresh free Supabase project.
2. With the public key and no sign-in, past results and the source list load, and every other table returns nothing or refuses.
3. With two test customers, A sees only A's business, settings and matches. A can't read B's rows, can't change A's own email or status, and can change trades and answer a match.
4. `create_signup` and `unsubscribe` refuse calls made with the public key.
5. Running the collector twice in a row adds no duplicate tenders, results or matches, and a second alert to the same business that day is refused.

## The nightly collector and matcher

Runs on the home PC every night at 1 a.m. Toronto time. Steps:

1. **Collect.** For each source marked "on" in `collector/sources.yaml`, read new and changed tenders since the last run. Use the official data file or feed where a source has one (the federal CanadaBuys open data file first). Only read pages where the source's terms allow it.
2. **Clean.** Turn each tender into the tenders table shape. Spot repeats of the same tender on two sites by buyer plus reference number, and keep one.
3. **Collect results.** Read award notices and bid results from buyers that publish them, into the results table.
4. **Match.** For each active business, score every new tender by trade, region, keywords and contract size. Keep tenders above the match line, and always keep tenders with a new addendum that the business was already matched to.
5. **Write notes.** For each match, the Claude API writes a two-line plain summary and a one-line bid-or-skip note, using only the tender text and the results table. It never guesses at prices it wasn't given.
6. **Queue emails.** Build each business's email for 6 a.m. in their province's time. Skip a business entirely when it has nothing new.
7. **Send** at 6 a.m. through Resend, record each send, then email Mohammed a short morning summary: tenders found, emails sent, sources that failed, and anything to check by hand.

If the PC is off or a step fails, nothing is sent that morning, and the morning summary explains what failed once it runs again.

`collector/sources.yaml` lists every source with how it is read and whether it is on. The next section is its starting content.

## Tender sources: how each one is read

The biggest finding: only the federal open data files are clearly free to reuse for a business. Most other sites either forbid commercial reuse without permission or have terms we haven't read yet. So Bidro launches on federal tenders plus whatever each site's terms allow, and asks for permission early from the sites that matter most for Ontario.

### Four ways in

- **Open data:** files the government publishes under the Open Government Licence - Canada, which allows commercial use with a credit line. Fully automated.
- **Alert inbox:** free supplier accounts send their email alerts to tenders@bidro.ca, and the collector reads that inbox each night. A source goes on only after its terms have been read and allow it. The collector uses only what the alert email holds, plus the public page where the terms allow.
- **By hand:** you check the site each weekday from a checklist in the morning summary, and add what fits through a short "Add a tender" form on the admin page (posting link, buyer, title, closing date, region, trade, two-line summary).
- **Blocked:** not collected at all until written permission arrives.

One rule for every source: Bidro shows its own short summary in its own words and links to the official posting. It never copies tender documents or the full notice text.

### Source list at launch

| Source | Who it covers | Way in | Status | Phase |
| --- | --- | --- | --- | --- |
| CanadaBuys tender notices | Federal departments | Open data, every 2 hours | On | 1 |
| CanadaBuys award notices and contract history | Federal awards and contract amounts | Open data, daily | On, for past results | 6 |
| CanadaBuys website alerts | Provincial notices posted there (NL, PEI, NS, BC, AB, Nunavut Housing) | Alert inbox | After terms are read | 5 |
| Ontario Tenders Portal | Ontario ministries, some hospitals, schools, agencies | Alert inbox | After terms are read. Ontario's related procurement terms forbid commercial reuse without written permission, so expect to ask | 5 |
| MERX | Ottawa, Winnipeg, Manitoba, NL, many agencies | Alert inbox, one free profile | After terms are read | 5 |
| Biddingo | Ontario school boards and hospitals | Alert inbox | After terms are read (not found online yet) | 5 |
| Alberta Purchasing Connection | Alberta government, municipalities, schools, health | Alert inbox | After terms are read | 8 |
| Nova Scotia Public Tenders | NS departments, municipalities, schools, health | Alert inbox | After terms are read | 8 |
| New Brunswick (NBON) | NB province, some municipalities | Alert inbox | After terms are read | 8 |
| SEAO (Quebec) | All Quebec public bodies | Open data under CC BY 4.0 (weekly), plus the daily notice page by hand | Terms to read | 8 |
| SaskTenders | Saskatchewan ministries | By hand | Terms to read | 8 |
| Nunavut | Territory | By hand | Current site to confirm | 8 |
| Toronto, Calgary, Vancouver portals | Those cities | By hand | Terms to read | 8 |
| Euna Procurement (Bonfire) | Universities, some agencies | By hand, buyer by buyer | Set by each buyer | 8 |
| PEI, Manitoba, Newfoundland and Labrador | Those provinces | Covered through CanadaBuys and MERX | Covered | 5 |
| BC Bid | BC ministries and public sector | None | Blocked: personal licence only. Ask the province | Later |
| Northwest Territories | Territory | None | Blocked: no commercial reproduction without consent. Ask | Later |
| bids&tenders (incl. Yukon) | Most Ontario cities, school boards, hospitals | None | Blocked: request drafted, waits for the Bidro email | Later |

### What this means for launch

- **Ontario is the gap.** Most Ontario municipal and school board work sits on bids&tenders, and the Ontario portal may need permission too. Ask bids&tenders, Ontario, BC Bid and the Northwest Territories as soon as the Bidro email exists, each on your yes.
- **Federal is the safe base.** CanadaBuys tenders and past awards are free to use with a credit line, so phase 1 and the first past results come from there.
- **Past results are federal first.** The federal award files are daily but hold federal work only. Municipal and school board results come later, buyer by buyer, where each publishes them and its terms allow.
- **Hand checks cost you time.** The checklist covers SEAO, SaskTenders, Nunavut, the three city portals and Euna buyers. Time a real week before promising coverage there.

### Terms check, Dec 13

I looked for each remaining site's own terms. Only Quebec has a clear open licence. Four sites show their terms only when you open the free account, and the rest publish nothing that clearly allows business reuse.

| Source | What I found | Result |
| --- | --- | --- |
| SEAO (Quebec) | Published on Données Québec under CC BY 4.0, which allows business use with credit. Weekly and monthly files, covering municipalities and signed contracts | Usable through open data, for catching tenders and for past results. The daily notice page still needs its own terms |
| Ontario Tenders Portal | Its own terms aren't public. Ontario's related procurement site forbids commercial reuse without written permission | Ask for permission |
| MERX | Terms appear only at sign-up | Read when the free account is opened, before turning on |
| Biddingo | No terms found online | Read when the free account is opened, before turning on |
| Alberta Purchasing Connection | No reuse terms on the province's page. Viewing needs no account, and award results with supplier names are posted there | Read at sign-up. Promising for Alberta past results |
| Calgary | Posts its bids and awards on SAP Ariba Discovery and Alberta Purchasing Connection, awards within 48 hours | Covered through Alberta Purchasing Connection, no separate source |
| Nova Scotia | The general government terms say nothing on reuse. The Crown copyright page wasn't read | Ask for permission |
| New Brunswick (NBON) | No terms found for the tender site | Ask for permission |
| SaskTenders | Saskatchewan's main site says its content is copyrighted and to contact the province to reproduce it. Not clear it covers SaskTenders | Ask for permission |
| Toronto | Current bids and awards are on the Toronto Bids Portal, with free weekly award updates. No procurement data found on the city's open data portal | Ask for permission |
| Vancouver | Publishes awarded bids with vendor names, amounts and award dates, in yearly and quarterly reports. No reuse terms stated | Good for past results once reuse is confirmed |

So permission requests now go to bids&tenders, Ontario, BC Bid, the Northwest Territories, Nova Scotia, New Brunswick, Saskatchewan and Toronto. One short template can serve all of them, each sent from the Bidro email on your yes.

### sources.yaml starting shape

```yaml
- id: canadabuys_tenders
  name: CanadaBuys tender notices
  way_in: open_data
  url: https://open.canada.ca/data/en/dataset/6abd20d4-7a1c-4b38-baa2-9525d0bb2fd2
  status: on
  licence: Open Government Licence - Canada
  credit: "Contains information licensed under the Open Government Licence - Canada."

- id: canadabuys_awards
  name: CanadaBuys award notices
  way_in: open_data
  url: https://open.canada.ca/data/en/dataset/a1acb126-9ce8-40a9-b889-5da2b1dd20cb
  status: on
  use: results

- id: merx
  name: MERX
  way_in: alert_inbox
  status: off
  reason: Terms not read yet

- id: bidsandtenders
  name: bids&tenders
  way_in: none
  status: blocked
  reason: Terms forbid commercial reuse without prior approval
```

## Matching: how a tender reaches a business

Matching is the product. A business that gets three wrong tenders in a week stops reading. So the rule is fewer, better matches.

### Trades a business can pick

Roofing; General contracting and renovation; Electrical; Plumbing and HVAC; Painting; Flooring; Doors, windows and glazing; Landscaping and grounds; Snow removal; Paving and concrete; Fencing; Demolition and abatement; Janitorial and cleaning; Security systems and access control; Audio-visual, IT and networking; Furniture and fixtures; Signage; Moving and storage; Printing; Engineering and consulting.

Each trade in `collector/trades.yaml` has:

- **Commodity codes:** CanadaBuys and SEAO both tag tenders with commodity codes (UNSPSC). Each trade lists the code families that belong to it. Confirm the exact field names in phase 1.
- **Keywords, English and French:** words that point to the trade, like "roof", "shingle", "membrane", "toiture", "couverture".
- **Skip words:** words that mean it isn't this trade even when a keyword appears, like "roof top unit" for roofing, which is HVAC.

### How a tender is scored for one business

1. **Hard filters first.** Drop the tender if it is outside the regions the business serves, closes in under 3 business days, is above the business's maximum contract size where the size is known, or contains one of its own skip words.
2. **Score what's left, out of 100:** commodity code in the business's trades 40, trade keyword in the title 30, trade keyword in the description 15, buyer the business has bid with or saved before 15.
3. **Send at 50 or above.** Below 50, keep it for the weekly look at near misses during the first month, so the line can be tuned.
4. **Cap at 10 a day.** Highest scores first, closing soonest breaks ties. Extra matches show as "and 6 more" with a link to My account.

### Learning from answers

- "Not for me" asks one optional question: wrong trade, wrong area, too big, too small, or other.
- After 3 "wrong trade" answers on tenders sharing a keyword, that keyword goes on the business's own skip list, and you see the change in the morning summary.
- "I want bid help" raises that buyer and trade for the business.

### Notes the Claude API writes

For each match the collector sends the tender text, the business's trades and region, and any matching rows from the results table. It asks for:

- **Summary:** two plain lines on what the buyer wants, where and by when, in the business's language.
- **Check first:** one line on anything that could rule them out, like a mandatory site meeting, a licence, a bond or insurance amount, when the tender text says so.
- **Bid or skip note:** one line based only on the tender and the past results given. It never guesses a price that isn't in the data, and says "No past results for similar work yet" when there are none.

Plain words, no hype, no em-dashes, and nothing the tender text doesn't support.

### Test before anyone gets an email

In phase 2 you mark 50 real federal tenders yes or no for the test roofing business. The matcher passes when it agrees with you on at least 8 of every 10 you said yes to, and sends no more than 1 in 10 you said no to. Do the same for a second trade before phase 5.

Audio-visual, IT and networking is on the trade list for alerts.

## The morning alert email

Matches the sample alert email layout, redone in the public works look:

- Subject: "3 new tenders for \[business name\]" (or the French version)
- Closing soon section first: closes within 5 business days, or has a new addendum
- Each tender: buyer, title, closing date, site meeting, two-line summary, a "You qualify" flag or what to check first, the bid-or-skip note, and the past results range for similar jobs when there is one
- Three buttons per tender: Open official posting, I want bid help, Not for me
- Footer: book a free 15-minute call, change what I get, unsubscribe in one click, mailing address

"Not for me" and "I want bid help" are links that record the answer without a sign-in, using a signed token in the link.

## Website pages

Built from the design brief in the public works look (white, black, one strong red, real photos of public buildings). Each page exists at `/en/...` and `/fr/...`.

| Page | What it must do |
| --- | --- |
| Home | Past results lookup as the main feature: pick a trade and region, see what similar public jobs sold for. Then how it works in three steps, bid help, and signup |
| Past results | Searchable results table, free, no sign-in needed for the first few searches |
| How it works | The 10-step customer workflow in plain words |
| Bid help | What Mohammed does on a bid, how quotes work, booking link |
| About | Who runs Bidro (the version with your name) |
| Questions | Why is it free, do you price the job for me (no), which sites you watch, French support |
| Sign up | One short form: business name, email, trades, regions, language, and the consent checkbox with its exact wording saved |
| My account | Magic-link sign-in, change trades and regions, pause, unsubscribe, past matches |
| Privacy and terms | Plain-language privacy policy and terms |

## The quote tracker

A simple private admin page on the website, only for Mohammed's email:

- New bid help requests land here, and you get an email for each one
- For each request: the tender, the business, a box for your hours estimate, and the price worked out at about $100 an hour, rounded to a clean number
- A button that drafts the quote email for you to edit and send
- A list of open bids sorted by closing date, with status, invoice paid, submitted, and result
- Stripe invoices are made by hand in Stripe at first, and the tracker just records "paid"

## Build order

Each phase ends with checks you can see for yourself. Only you send anything to real customers.

| Phase | What gets built | Done when |
| --- | --- | --- |
| 1. Collector, three sources | Python project, sources.yaml, the CanadaBuys tender data file only, saved to a local test database | A run lists tonight's new federal tenders, with no repeats and the credit line stored |
| 2. Supabase and matching | Database tables, matching for one test business (a roofing company in Ontario) | You see the test business's matches and agree they make sense |
| 3. Notes and email to you only | Claude API notes, the alert email in EN and FR, sent only to your test address | You get a real 6 a.m. email and the buttons record answers |
| 4. Website, first pages | Home, How it works, Sign up, Privacy, in EN and FR, on Cloudflare Pages at a test address | A signup lands in Supabase with its consent record, and pages look right on phone and desktop |
| 5. Go live with a few friendly businesses | bidro.ca connected, the alert inbox reader for sources whose terms allow it, the by-hand form, and live sending for up to 10 signups | They get correct emails for a full week with no failed mornings |
| 6. Past results | Results collection from buyers that publish them, results lookup on Home and Past results | The lookup shows real past prices with links to their sources |
| 7. Bid help and quote tracker | Booking link, request flow, tracker page | A test request goes from "I want bid help" to a drafted quote |
| 8. More sources and polish | The rest of the source list, My account, Questions, About | All sources in the list are on, blocked or by hand, each with a reason |

## Phase prompts for Claude Code

Paste these into Claude Code on your home PC, one phase at a time. Each one tells Claude Code what to read, what to build, what it must not do, and when to stop.

**How to run each phase:**

1. Start a fresh Claude Code session in the `bidro` folder.
2. Turn on plan mode (Shift+Tab until it says plan mode), then paste the phase prompt.
3. Read its plan. If anything looks off, say so before it builds.
4. Let it build. When it stops, do the "Done when" checks yourself.
5. Paste the review prompt at the end of this section, fix what it finds, then ask it to commit.

Don't start a phase until the one before it passes. Phases 1 to 4 need nothing bought. Phase 5 needs bidro.ca, the Bidro email and a mailing address.

**Folder layout the prompts expect:**

```text
bidro/
  CLAUDE.md            (from the CLAUDE.md section above)
  docs/build-pack.md   (this doc, exported as Markdown)
  docs/copy.md         (Bidro website and email copy)
  docs/design-brief.md (Bidro website design brief)
  collector/           (Python, runs on the home PC)
  web/                 (Astro site, on Cloudflare Pages)
  supabase/migrations/ (0001_init.sql from Database setup)
```

### Phase 0: set up the project

```text
Read CLAUDE.md and every file in docs/. Don't write any app code yet.

1. Create the folder layout in docs/build-pack.md: collector/ (Python 3.12 with a virtual environment), web/ (empty for now), supabase/migrations/.
2. Save the SQL from the "Database setup" section as supabase/migrations/0001_init.sql, exactly as written.
3. Set up git. The .gitignore must keep out .env, data/, .venv/, node_modules/ and any *.db file.
4. Create .env.example listing every key the build pack mentions, with no values, and a one-line comment for each.
5. List anything in the docs that is unclear or contradicts itself, with the section name. Don't guess answers.

Then stop and show me the list.
```

**Done when:** the folders exist, git has a first commit with no secrets in it, and you've answered its list of questions.

### Phase 1: collector, federal tenders

```text
Read CLAUDE.md and these sections of docs/build-pack.md: "The nightly collector", "Tender sources: how each one is read" and "Database setup". Build phase 1 only.

Goal: a Python collector that reads the CanadaBuys tender notices open data file and saves new and changed tenders.

1. Download the CanadaBuys tender notices file once. Print its column names and 5 sample rows. Propose how each column maps to the tenders table in 0001_init.sql, including which column holds the commodity codes. Wait for my okay before writing the parser.
2. Save to a local SQLite file at data/test.db, using the same table and column names as 0001_init.sql (sources, tenders, collector_runs). We switch to Supabase in phase 2.
3. Insert or update on (source_id, source_ref). A changed notice updates content_hash, last_changed_at and addenda_count. A repeat run adds nothing.
4. Store the Open Government Licence credit line on the source row.
5. Download the file once per run, follow the site's terms, and send a plain User-Agent that names Bidro with no personal details.
6. Log each run in collector_runs.
7. Write tests for the parser using a small saved sample of the file.

Command: python -m collector run --dry-run prints new and changed tenders.
Don't add any other source. Don't send any email.
```

**Done when:** the first run lists federal tenders, a second run right after lists none, the credit line is stored, and the tests pass.

### Phase 2: Supabase and matching

```text
Read CLAUDE.md and the "Database setup" and "Matching: how a tender reaches a business" sections of docs/build-pack.md. Build phase 2 only.

1. Apply supabase/migrations/0001_init.sql to my Supabase project. Keys are in .env. The service key is used only by the collector, never in web/.
2. Switch the collector from SQLite to Supabase.
3. Write collector/trades.yaml for the 20 trades, with codes, English and French keywords and skip words, as the Matching section describes.
4. Write the matcher exactly as the Matching section says: hard filters first, then a score out of 100, keep 50 and up, at most 10 per business.
5. Create one test business with create_signup: a roofing company in Ontario, using TEST_EMAIL from .env.
6. Turn the five "Done when" checks under Database setup into a test script and run it. Show me the results.
7. Print the test business's matches with score and reasons.
8. Export 50 recent federal tenders to data/label-me.csv with an empty column "fits_roofer" for me to fill with yes or no. After I fill it, score the matcher against my answers.

No email in this phase.
```

**Done when:** the five database checks pass, the test roofer's matches make sense to you, and after you mark the 50 tenders the matcher catches at least 8 of every 10 you said yes to and sends no more than 1 of every 10 you said no to.

### Phase 3: notes and email, to you only

```text
Read CLAUDE.md, docs/copy.md (Emails section) and the "Notes the email gives" and "The morning alert email" sections of docs/build-pack.md. Build phase 3 only.

1. Add the short notes using the Claude API, following the notes rules. Use the model named in .env. Stop and log an error if a month's spend passes the cap in .env.
2. Build the morning alert email in English and French with the wording in docs/copy.md, sent through Resend.
3. Sending rule for this phase: the code may only email TEST_EMAIL from .env. Any other address is refused in code, with a test that proves it.
4. Create the web/ Astro project with only three server endpoints for the email buttons: Not for me, I want bid help, and Unsubscribe. They use the tokens in 0001_init.sql and call unsubscribe() for unsubscribing. Deploy to Cloudflare Pages at its free test address.
5. Write the two Windows Task Scheduler jobs: 1 a.m. collect and match, 6 a.m. send. Give me step-by-step setup instructions rather than changing Windows settings yourself.
6. After each night, email me a short summary from collector_runs.
```

**Done when:** you get a real 6 a.m. email in both languages at your test address, each button records your answer, and a second send the same day is refused.

### Phase 4: website, first pages

```text
Read CLAUDE.md, docs/design-brief.md and docs/copy.md. Build phase 4 only.

1. Before coding the look, make two different takes on the Home page in the public works style from the design brief. Show me screenshots of both at phone and desktop width and let me pick.
2. Build Home, How it works, Sign up and Privacy in English and French at /en/ and /fr/, with the exact wording in docs/copy.md. Privacy shows the outline from copy.md marked as a draft.
3. Sign up calls create_signup on the server with the exact consent checkbox wording, form_version signup-v1 and the page address. The checkbox starts unticked. Then send the welcome email, to TEST_EMAIL only.
4. Add magic-link sign-in. After the first sign-in, call link_owner().
5. Check every page with screenshots at 390 px and 1440 px wide, and fix what looks wrong.
6. Add a check that fails the build if any page text contains an em dash or the words unlock, seamless, leverage or empower.

The site stays at the Cloudflare test address. Don't connect a domain.
```

**Done when:** a test signup appears in Supabase with its consent record, the welcome email reaches only your test address, and the pages look right to you on your phone and computer.

### Phase 5: go live with a few friendly businesses

Before this phase: bidro.ca bought, the Bidro email set up and a mailing address picked.

```text
Read CLAUDE.md and the build pack. Build phase 5 only.

1. Tell me the exact DNS records to add at Porkbun to point bidro.ca at Cloudflare Pages and to let Resend send from alerts@bidro.ca (SPF, DKIM, DMARC). I add them myself.
2. Put the mailing address from .env in every email footer.
3. Build the alert inbox reader for tenders@bidro.ca, but every inbox source stays off until I turn it on in sources.yaml.
4. Build the admin "Add a tender" form. Admin pages check the admins table first, then use the service key on the server only.
5. Replace the TEST_EMAIL-only rule with an allow list of up to 10 businesses I approve on an admin page.
6. Add a switch, SENDING_ENABLED in .env, that stops all customer email when set to false.
```

**Done when:** your friendly businesses get correct emails every weekday for a full week, with no failed mornings and no emails in spam.

### Phase 6: past results

```text
Read CLAUDE.md and docs/copy.md (Past results). Build phase 6 only.

1. Collect award results from the CanadaBuys award notices and the Quebec SEAO open data. First print their columns and show me which ones hold the winner, the price and the number of bidders. If a file doesn't have a field, leave it empty. Never guess a value.
2. Set results.trade using the matcher.
3. Build the Past results page and the lookup box on Home, with the 3-searches-without-an-account limit, the licence credit lines under the table, and a source link on every row.
4. Add the past results line to the alert email for matches that have similar results.
```

**Done when:** the lookup shows real past prices, each with a working link to where the buyer published it, and missing data shows as "not published".

### Phase 7: bid help and quote tracker

```text
Read CLAUDE.md, docs/copy.md (Bid help and the quote email) and "The quote tracker" in the build pack. Build phase 7 only.

1. Build the Bid help page in English and French.
2. Add the booking link from .env to the Bid help page and the alert email. I set the time slots in the booking tool myself.
3. Connect the "I want bid help" button and My account to new requests rows.
4. Build the admin quote tracker: requests by status, hours estimate times hourly rate as a suggested price I can change, the quote due date one business day after the call (skip weekends and Ontario holidays), and overdue quotes in red.
5. A "Draft quote email" button fills the quote template from copy.md and shows it to me. It never sends by itself. I paste the Stripe invoice link by hand.
```

**Done when:** a test request goes from the email button to a drafted quote on your tracker.

### Phase 8: more sources and polish

```text
Read CLAUDE.md, docs/copy.md and the source tables in the build pack. Build phase 8 only.

1. Build My account: settings, pause, unsubscribe and past matches. Pause and unsubscribe go through the server so the consent record stays right.
2. Build Questions and About. Use the About version I tell you.
3. For each source in sources.yaml, set it to on, blocked or by hand, with the reason. Only turn a source on after I confirm in writing that its terms allow it.
4. Show the list of sources we watch on the Questions page.
```

**Done when:** every source in the list is on, blocked or by hand with a reason, and every page works in both languages.

### Review prompt, after every phase

```text
Review what you built in this phase against CLAUDE.md and this phase's "Done when" in docs/build-pack.md. List anything missing, anything that breaks a rule in CLAUDE.md, any secret that could end up in git or the browser, and anything that could email a real customer by mistake. Don't fix anything yet. Show me the list.
```

## Before the build starts

Things that need you, not Claude Code:

- Buy bidro.ca at Porkbun
- Make free accounts at Cloudflare, Supabase, Resend and Stripe, using the Bidro email once it exists
- Get a Claude API key with a monthly spending limit set
- Pick a mailing address for the email footer (a PO box or virtual address keeps your home address private)

## Still open

- About page: whether you appear by name and photo
- Photos: free stock to start, or your own
- Terms still to read: Ontario Tenders Portal, MERX, Biddingo, Alberta, Nova Scotia, New Brunswick, SEAO, SaskTenders and the three city portals
