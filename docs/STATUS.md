# Where Bidro stands

Update this file at the end of every work session: what's done, what's next, what's blocked.

Last updated: 2026-12-25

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
7. Claude API key: done 2026-12-20. Console: $5 prepaid credit, auto-reload off, $5 monthly spend limit, key "bidro-laptop" (expires 2027-01-19, make a new one for GitHub Actions) in laptop .env. Test on 20 real tenders: 20 worked (15 EN, 5 FR). Notes are useful (caught an amended deadline, a notice that is not a live bid, a closed arrangement, a fax-only submission) but often run past the 20-word limit, and one FR grammar slip ("Ce appel"). Fixed 2026-12-20 (not yet re-run): firmer 20-word prompt, one retry if a line passes 24 words then plain lines, dashes removed, first letter capitalised, French "ce" before a vowel becomes "cet"
8. ~~Mailing address~~ Done 2026-12-20: 65 Thorncliffe Park Drive, Toronto, ON M4H 1L2 (building, no unit). In .env (MAILING_ADDRESS) and Cloudflare Pages (PUBLIC_MAILING_ADDRESS). Footers add "Bidro," in front, so the setting leaves it out.
9. TEST_EMAIL is kaunan786@gmail.com (laptop .env). Schedule changed 2026-12-20: alerts Monday and Thursday by 6 a.m., run by hand from the laptop the evening before with `nightly --date next` (Resend delivers at 6 a.m. Eastern). Site and email wording updated EN/FR. No home PC or Task Scheduler. Still to do: SENDING_ENABLED=true and first real email (launch step 13)
10. Two weeks of Monday/Thursday alerts to own inbox, labelling test
11. Before real customers: move the run to GitHub Actions (free cron Mon/Thu, phone "Run workflow" button) and move the run's memory (local SQLite) online, so no computer has to be on and there are no duplicate sends
12. Go live (BIDRO_PHASE5=true)

## Cleanup waiting on Mohammed's OK
- 2 SYNTHETIC test tenders (SYN-0001, SYN-0003) and 4 test run-log rows (2026-12-21 00:20 UTC) in Supabase, written by a test run before tests were cut off from .env. No emails or matches were written.

## Road to the first real customers (agreed order, 2026-12-20)
1. ~~Mailing address~~ Done 2026-12-20 (see item 8 above).
2. ~~Welcome email~~ Built 2026-12-20: sent within the hour of signup with the open tenders that fit (EN/FR, same layout as alerts). Welcome page wording updated.
3. First real alert to TEST_EMAIL (launch step 13), then two weeks reading his own Monday/Thursday alerts, plus the labelling test (50 tenders, two trades) to check matching.
4. GitHub run live 2026-12-20: memory uploaded to Supabase Storage, BIDRO_ENV secret set by Mohammed, SENDING_ENABLED=true (BIDRO_PHASE5=false, so only TEST_EMAIL can be emailed). Run #1 worked but Resend refused the welcome (403, error 1010: its firewall blocks the default Python user agent); fixed by naming Bidro in the request. Run #2 started to send the welcome to kaunan786. Claude key expires 2027-01-19: make a new one and paste .env into BIDRO_ENV again.
5. Meanwhile, Mohammed lines up 5 to 10 friendly contractors he knows personally (not Cycom clients) who sign up themselves on bidro.ca, so consent is theirs. Their alerts stay held back until step 6.
6. ~~Turn on~~ Done 2026-12-23 for every sign-up (switch is in .github/workflows/bidro.yml, not in BIDRO_ENV). First real sign-up got its welcome email the same evening. Still to watch: correct alerts for two weeks with nothing in spam.
Also before strangers (not friends): real privacy/terms text and a Quebec French proofread.

## Finding customers: what the data says (2026-12-20)
- Open federal tenders per trade right now (956 open): furniture 33, general contracting 29, electrical 11, engineering 9, plumbing/HVAC 7, security systems 6, janitorial 5, AV/IT 4, roofing 2, landscaping 2. Federal-only alerts are thin for most single trades in one province; general contracting and electrical have the volume.
- Losing bidders can't be found from allowed sources: federal award files name only the winner (14,764 different winners in 31,321 awards), and the portals that list all bidders are blocked or unread.
- Started 2026-12-20: 16 Ottawa firms listed in docs/outreach.md (8 general contractors, 8 electricians) with a call script and EN/FR email. Don't invite sign-ups until the address, GitHub secret and live sending are done.
- Mohammed's idea: target small firms on Google in the same fields that don't bid yet. They need the alerts most and are the likeliest bid-help customers. Past winners still fit the free alerts.
- Biggest lever on volume: more sources. SEAO (Quebec, open data, CC BY) is allowed and off; turning it on is phase 8.

## Ads, referrals and tracking (built 2026-12-20)
- Live: migration 0003 (run), sign-up source tracking, referral link in every email, /government-jobs landing page with live counts, privacy and terms (EN/FR), Cloudflare Web Analytics (bidro.ca, automatic setup).
- Numbers: `python -m collector numbers` (sign-ups by week and source, referrals, emails, button answers). Visits: Cloudflare, Web analytics.
- Ad links should look like: https://bidro.ca/government-jobs?trade=general_contracting&utm_source=google&utm_medium=cpc&utm_campaign=ottawa-gc
- First real welcome email sent 2026-12-20 by GitHub run #3 (run #2 sat queued; cancelled).
- Next: Mohammed checks the welcome email (inbox or spam). Lawyer look at privacy/terms before big ad spend. French proofread. Settings page for "Change what I get" (now opens an email). Then a small Google Search ad test (Mohammed sets the budget and card).

- Site and email review done 2026-12-20: docs/site-review.md. First fixes: false Quebec claim, empty trade/province picker, fake "5 bidders" in the sample, no person behind the site.

## Search and AI search basics (2026-12-23)
- Live: sitemap.xml, robots.txt, llms.txt, canonical and language tags, page descriptions, share images (og-en.png, og-fr.png), structured data, a real "not found" page. Landing page counts are now in the page itself (as of the last build) and refresh live.
- False claims from the site review are fixed (Quebec, bidder counts, picker, My account).
- Next: Mohammed adds bidro.ca to Google Search Console and Bing Webmaster Tools and submits the sitemap. Then articles answering what contractors search for.
- No Node on the laptop: test site changes by pushing a branch; Cloudflare builds it at BRANCH.bidro-cqj.pages.dev.

## Toronto and Quebec (built 2026-12-25, on branch quebec-toronto, waiting for Mohammed's OK)
- Reader: collector/opendata.py. Matching words: open_data in trades.yaml. Tests: test_opendata.py.
- Live test into a throwaway copy: Quebec 1,217 open, Toronto about 40. Open jobs matched to a trade: 518 with federal.
- Merging the branch to main is the switch: both sources go to customers at the next run, and the site wording changes with it.
- To switch one off again: status "off" in sources.yaml. Its jobs stop showing at once.
- Limits: Quebec has one file a week (Monday morning, after our Monday email), so new jobs come Thursday. Quebec gives title and category only. Toronto gives no closing time and no link per job, so the email gives the number to search for. Jobs only pre-qualified firms can bid on are left out.
- Past prices are still federal only.

## Not built yet
- Direct links for CanadaBuys' own notices: 520 of 952 open tenders have no link in the government file, so the email links to the CanadaBuys home page
- Bid help page booking link and quote tracker (phase 7)
- Privacy and terms wording (needs real legal text)
- Quebec French proofread
- Permission emails: on hold, not sent (Mohammed, 2026-12-25). Drafts in docs/permission-emails.md
- More jobs without asking anyone, measured 2026-12-25 (none built yet):
  - SEAO, Quebec: 1,225 open jobs from the last 6 weekly files (407 construction works), CC BY 4.0, direct links to postings, UNSPSC codes. New file about once a week, seen on Mondays, so it can miss short deadlines. Titles are in French. Weekly files are about 20 MB
  - Toronto: 46 open, Open Government Licence - Toronto, daily
  - Small towns with tender feeds or public tender pages on their own sites (Kelowna, Saanich, Saint John and others): check each site's terms and robots.txt first
  - Ruled out: Winnipeg's bid dataset (last updated October 2024)
  - Past prices: Toronto awards, Nova Scotia awards (OGL Nova Scotia) and SEAO contracts are open data

## New site live (2026-12-23)

- Sign-up page redesigned 2026-12-25 (web/src/components/Signup.astro): trade first, live panel, a message beside each missed question, and nothing typed is lost if saving fails.
- Live on bidro.ca: price lookup home page, past-prices pages for 11 trades, and every other page redesigned, EN/FR. The sign-up form now says what went wrong when a sign-up fails.
- Emails use the strict price filter (collector/prices.py).
- To test changes before they go live: push a branch, then open https://BRANCH.bidro-cqj.pages.dev.
- Next: Google Search Console and Bing Webmaster Tools (Mohammed signs in), submit https://bidro.ca/sitemap.xml. See docs/growth-plan.md.
- Emails to real sign-ups are ON since 2026-12-23. To stop them: set BIDRO_PHASE5 to "false" in .github/workflows and push.
- Closing dates show the year when it is not this year (2026-12-23).
- Before ads: a French proofread.
- Prices on the site are a snapshot (as_of in web/src/data/prices.json). Refresh with `python -m collector prices-export`, then commit.
- The sample tender closes January 14, 2027. Swap it afterwards (`mail1` in web/src/copy-home.js, bar width in home.css).
