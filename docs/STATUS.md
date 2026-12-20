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

## Never run on real data yet
The government site is blocked from the cloud, so the first real run happens on the home PC.
The winner and bidder-count award columns are matched by name: check with `python -m collector award-columns`.

## Home PC (2026-12-19)
- Git 2.56 and Python 3.12.10 installed (winget, per-user). GitHub sign-in saved via Git Credential Manager.
- Repo cloned to C:\bidro, folder structure restored from the flat web upload (commit "Restore folder structure"), .gitignore added.
- .venv created, requirements installed, 17 tests pass on Windows (fixed "%-d" date format, which Windows does not support).
- Stray top-level file "download" (same lines as .gitignore) left in the repo until Mohammed decides.

## Next steps (in order, details in docs/launch-steps.md)
1. Buy bidro.ca at Cloudflare (Mohammed) — Cloudflare account made 2026-12-19
2. ~~Connect GitHub, create private repo, push this code~~ Done: kwnain/Bidro
3. hello@bidro.ca forwarding (Cloudflare Email Routing)
4. Supabase project, run the migration
5. Resend account, verify bidro.ca
6. Cloudflare Pages from the GitHub repo, env vars, custom domain
7. Optional Claude API key, capped at $10/month
8. Mailing address for email footers (PO box suggested)
9. Home PC: install, .env, checks, first email to TEST_EMAIL, Task Scheduler 5:30 a.m. weekdays
10. Two weeks of alerts to own inbox, labelling test, then go live (BIDRO_PHASE5=true)

## Not built yet
- Bid help page booking link and quote tracker (phase 7)
- Privacy and terms wording (needs real legal text)
- Quebec French proofread
- Permission requests to the 8 sites that need them (on hold)
