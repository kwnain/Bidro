# Where Bidro stands

Update this file at the end of every work session: what's done, what's next, what's blocked.

Last updated: 2026-12-19

## Built and tested (17 tests pass)
- Tender collector for federal CanadaBuys open data (collector/canadabuys.py)
- Matching against 20 trades (collector/matcher.py, trades.yaml)
- Past results from federal award notices (collector/awards.py)
- Morning alert email in English and French, with price-range bar (collector/emailer.py)
- Website in English and French, 9 pages each, signup and email-button endpoints (web/)
- Database setup for Supabase (supabase/migrations/0001_init.sql)
- Link to Supabase for signups and button answers (collector/supa.py), untested against a real project
- One-command weekday run: python -m collector nightly (docs/nightly-run.md)

## First real-data run (laptop, 2026-12-19)
- `columns`: every tender column Bidro reads is present.
- `run --full`: 956 open tenders collected into data/bidro.sqlite.
- `awards`: 5 years of federal award notices, 31,321 results; 13,873 with a usable price, 12,284 matched to a trade.
- `award-columns`: winner, amount, dates and buyer all found. The award files have no notice link and no bidder-count column at all, so those stay blank (link falls back to canadabuys.canada.ca). Not a mapping bug.
- Collector now waits 5 seconds between requests to the same site (it used to fire the 5 award downloads back to back).
- User agent still says "contact via bidro.ca"; switch it to hello@bidro.ca once that inbox exists (Part 1 step 3).

## Laptop setup (2026-12-19; this was the laptop, not the home PC)
- Git 2.56 and Python 3.12.10 installed (winget, per-user). GitHub sign-in saved via Git Credential Manager.
- Repo cloned to C:\bidro, folder structure restored from the flat web upload (commit "Restore folder structure"), .gitignore added.
- .venv created, requirements installed, 17 tests pass on Windows (fixed "%-d" date format, which Windows does not support).
- Stray top-level file "download" (same lines as .gitignore) left in the repo until Mohammed decides.

## Next steps (in order, details in docs/launch-steps.md)
1. ~~Buy bidro.ca at Cloudflare~~ Bought 2026-12-19 (registration finishing at Cloudflare)
2. ~~Connect GitHub, create private repo, push this code~~ Done: kwnain/Bidro
3. hello@bidro.ca forwarding: set up 2026-12-19 (rule Active, forwards to Mohammed's Gmail, catch-all off). bidro.ca live in DNS; test email to hello@bidro.ca arrived, confirmed working
4. Supabase: project "bidro" (ref vuybyidsthlhlkzrvamz) created 2026-12-19 in Canada (Central), Free plan; 0001_init.sql and 0002_service_role_grants.sql run, 11 tables with RLS on. SUPABASE_URL and SUPABASE_SERVICE_KEY (new sb_secret_ key) in .env; read test from the laptop returns 200. Anon key not used by the code
5. Resend: account (kaunainmohammed0, free plan), bidro.ca added 2026-12-19, region North Virginia (no Canada option), click/open tracking off, receiving off. DKIM, send/rsend CNAMEs and DMARC (p=none) added to Cloudflare DNS and resolving; bidro.ca Verified in Resend. Sending-only API key "home-pc" in .env (RESEND_API_KEY). Not yet tested with a real send (step 13)
6. Cloudflare Pages: project "bidro" from kwnain/Bidro (GitHub app limited to that repo), root web, npm run build, output dist. Live at bidro-cqj.pages.dev 2026-12-19, EN and FR pages load. Vars: NODE_VERSION=22, SUPABASE_URL, SUPABASE_SERVICE_KEY (encrypted secret). PUBLIC_MAILING_ADDRESS and PUBLIC_BOOKING_URL not set yet. Custom domains bidro.ca and www.bidro.ca added; both serve the site (200). Signup function live (empty POST redirects with error=1). Real signup tested 2026-12-20 from Mohammed's phone: business, preferences and consent rows (time, page, wording, IP) all saved in Supabase
7. Optional Claude API key, capped at $10/month
8. Mailing address for email footers (PO box suggested)
9. TEST_EMAIL is kaunan786@gmail.com (set in the laptop .env; set the same on the home PC). Home PC: not started. Everything so far ran on the laptop. On the home PC: install Git + Python 3.12, clone to C:\bidro with core.autocrlf=false, venv + requirements, new .env (fill from password manager; .env is never in git), tests, first email to TEST_EMAIL, Task Scheduler 5:30 a.m. weekdays. Laptop has its own working .env and data/bidro.sqlite for testing
10. Two weeks of alerts to own inbox, labelling test, then go live (BIDRO_PHASE5=true)

## Not built yet
- Bid help page booking link and quote tracker (phase 7)
- Privacy and terms wording (needs real legal text)
- Quebec French proofread
- Permission requests to the 8 sites that need them (on hold)
