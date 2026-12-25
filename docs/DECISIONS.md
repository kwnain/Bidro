# Bidro decision log

Every decision about Bidro, newest at the bottom, with the reason. Add a line whenever
something is decided, in a chat or in a Claude Code session. Never delete a line: if a
decision changes, add a new one that says what replaced it and why.

| Date | Decision | Why |
|---|---|---|
| 2026-12-12 | Cover all of Canada, English and French | Public tenders are national; French is needed for Quebec and federal notices |
| 2026-12-13 | Name: Bidro (bidro.ca) | Tendro, TenderNorth and others were taken. Mohammed likes short made-up names. bidro.com is taken, bidro.ca was free |
| 2026-12-13 | Tender alerts are free; money comes from bid help | Research found 7+ Canadian alert services (TenderBridge near-identical at $49.99) with little sign of paying customers; bid-writing help is where repeat clients show up |
| 2026-12-13 | Keep pricing simple: no tiers or packages | Too many options push buyers away |
| 2026-12-13 | Bid help is quoted per project, about $100/hr, one fixed price before work starts, quote within one business day | Bids vary too much for a flat fee |
| 2026-12-13 | Bidro does not price jobs for customers; the customer sets their own price and submits | Not realistic across all trades and job sizes |
| 2026-12-13 | Edge: Mohammed personally runs the whole bid; past results (what similar jobs went for) are a free perk in every alert | Trade-neutral value nobody else gives; past prices help firms decide what to bid on |
| 2026-12-13 | Alerts every weekday, only when something new matches | Tenders often close within two to three weeks; empty emails get ignored |
| 2026-12-13 | Free 15-minute bid-or-skip call, booking link with lunch and evening slots, scaled to demand | Fits around the day job; turns alerts into bid help |
| 2026-12-13 | Look: "public works" (white, near-black, one red, real photos of public buildings) | Serious, Canadian, unlike competitors |
| 2026-12-13 | Stack: Astro site on Cloudflare Pages, Supabase, Resend, Stripe invoices by hand, Python collector on the home PC | Free or near-free at this size; the home PC is always on |
| 2026-12-13 | Data sources: federal CanadaBuys open data first (tenders and awards), Quebec SEAO next | Only these are clearly free to reuse commercially; 8 other sites need written permission (template on hold) |
| 2026-12-13 | Small-project PM / consulting idea parked | Wait until bid help has paying customers |
| 2026-12-13 | Build first, reach out to contractors after the site is live | Mohammed's call |
| 2026-12-13 | Cycom agreement check dropped | Mohammed confirmed side work is fine with his employer. Do not raise it again |
| 2026-12-18 | Alert email redesigned with a price-range bar per tender | Mohammed said the first version looked bad; wanted the scale from the first mock-up |
| 2026-12-18 | Past results built from federal award notices: same trade, similar title, province first; prices left blank unless one supplier, one amount, in CAD | Never show a guessed number |
| 2026-12-19 | No public page of won bids; past results stay inside alert emails | Only worth showing wins Bidro helped with |
| 2026-12-19 | Buy bidro.ca at Cloudflare, not Porkbun | Cloudflare now sells .ca at cost; one account and no nameserver change. (Porkbun was picked Dec 13 for the lowest renewal before this was known) |
| 2026-12-19 | Everything lives in a private GitHub repo "bidro" worked on with Claude Code | One project folder with lasting context, usable from any computer |
| 2026-12-19 | Repo is kwnain/Bidro, checked out at C:\bidro on the home PC with core.autocrlf=false | Keeps files byte-for-byte as committed (LF endings) so nothing churns between computers |
| 2026-12-19 | Dates in emails and notes built as month + day number instead of strftime "%-d" | "%-d" crashes on Windows, and the collector runs on the Windows home PC |
| 2026-12-19 | Collector waits at least 5 seconds between requests to the same site | CLAUDE.md rule; the awards step was making 5 requests back to back |
| 2026-12-19 | Bidro is now a Claude Code project at C:\bidro (repo kwnain/Bidro); the Duet thread is retired and launch steps continue from here | Mohammed waited for this before buying the domain; one place with lasting context |
| 2026-12-19 | Supabase project "bidro" in Canada (Central), separate from the older "kwnain's Project"; "Enable RLS on new tables automatically" ticked | Data stays in Canada; RLS on by default is a safety net on top of the migration's own policies |
| 2026-12-19 | Use Supabase's new secret key (sb_secret_...) in SUPABASE_SERVICE_KEY, not the legacy service_role key | Supabase retires legacy API keys in early 2027 |
| 2026-12-19 | Added migration 0002 granting table access to service_role only | The project was created with "Grant API access to new tables automatically" off, so the server key got "permission denied"; anon and authenticated stay locked down as in 0001 |
| 2026-12-19 | Resend sends from bidro.ca with click and open tracking off and receiving off | Tracking rewrites the one-click unsubscribe and button links; receiving would clash with Cloudflare forwarding for hello@bidro.ca |
| 2026-12-19 | DMARC record added at p=none | Monitoring only to start; tighten to quarantine once sending has run cleanly for a few weeks |
| 2026-12-19 | Cloudflare Pages builds with NODE_VERSION=22, not 20 | The first build warned that a dependency needs Node 22.19+; no lockfile, so later installs could break on 20 |
| 2026-12-19 | Past results show no bidder count and link to canadabuys.canada.ca instead of the notice | The federal award files have neither column; never guess a number |
| 2026-12-20 | Correction: the Dec 19 setup (install, clone to C:\bidro, .env, first real-data run) was on Mohammed's laptop, not the home PC. Rows above that say "home PC" for that setup mean the laptop | Mohammed was working from his laptop and phone. The nightly collector still belongs on the always-on home PC, which needs its own setup and .env |
| 2026-12-20 | Alerts go out Monday and Thursday by 6 a.m. instead of every weekday. Replaces the every-weekday rows | Less email for contractors; tenders stay open 2 to 6 weeks and every run reads all open tenders, so nothing is missed. Mon/Thu spaces runs 3 and 4 days apart, and Monday catches week planning |
| 2026-12-20 | Runs are started by hand the evening before (Sunday, Wednesday) with `nightly --date next`; Resend's scheduled_at delivers at 6 a.m. Eastern. No Task Scheduler, no always-on home PC | Mohammed works from the laptop and phone; few tenders are posted outside work hours, and scheduled emails can be cancelled in Resend before they go |
| 2026-12-20 | Run from one computer only (the laptop) until the run moves to GitHub Actions with its memory online, before real customers | The local database remembers what was emailed; a second computer would send duplicates |
| 2026-12-20 | Claude notes stay on Claude Haiku 5.5 (cheapest), with thinking turned off and the reply read by block type | About $0.0001 a note; thinking would use up the 200-token limit and the old reader quietly fell back to plain lines |
| 2026-12-20 | Tests never load the real .env | A test run had picked up the Supabase keys and wrote 2 SYNTHETIC tenders and 4 run-log rows to the live database (no emails, no matches) |
| 2026-12-20 | Notes: 20 words a line in the prompt; past 24 words ask once more, then use the plain lines. Code removes dashes, capitalises, and turns French "ce" before a vowel into "cet" | The first test ran 25 to 35 words a line and had one "ce appel"; emails with several tenders need short notes, and customer copy has no dashes |
| 2026-12-20 | The run moves to GitHub Actions: hourly welcome check, alerts Monday and Thursday from 4 a.m. Eastern, sent at once. Replaces the by-hand evening runs (still possible with --online-db) | No computer has to be on, a phone can start a run, and it is free for a private repo at this size |
| 2026-12-20 | The run's memory (the SQLite file) lives in a private Supabase Storage bucket, fetched before and saved after every run; GitHub runs one at a time | One memory wherever it runs, so no duplicate emails; Storage is free and the file is about 15 MB |
| 2026-12-20 | Settings reach GitHub as one secret, BIDRO_ENV, holding the whole .env | One paste instead of a dozen secrets; values never pass through chat or git |
| 2026-12-20 | The welcome email is the first alert: sent within the hour of signup with the tenders open right now that fit, then 'new ones every Monday and Thursday'. A signup that can't be emailed yet waits and gets it later | Contractors care about opportunities, not a hello |
| 2026-12-20 | Footer address is Mohammed's building address without the unit number, for now | His choice until a PO box; mail without a unit may not reach him, so a box is still better before strangers sign up |
| 2026-12-20 | First customers: small Ottawa general contractors and electricians doing commercial work but not yet bidding on government jobs, reached by phone first. List and scripts in docs/outreach.md | Most open federal tenders are in general contracting and electrical; firms that don't bid yet gain most from the alerts; calling avoids anti-spam risk |
| 2026-12-20 | Replaces the cold-call plan from earlier today: customers come from ads and referrals, not calls or cold email. docs/outreach.md stays as a reference only | Mohammed's choice; inbound sign-ups also make consent simple. Everything gets measured so ads and pages can be tested and improved |
| 2026-12-20 | Track where sign-ups come from with a 30-day local-storage note (ad tags, gclid/fbclid, referral code, referring site), saved with the signup by create_signup_v2 | Needed to see which ads work; local storage instead of a cookie keeps it simple and is disclosed on the privacy page |
| 2026-12-20 | Visits counted with Cloudflare Web Analytics (automatic setup, no cookies); no ad pixels or advertising cookies for now | Free, no cookie banner needed; ad platforms' own click counts plus our sign-up source cover the rest |
| 2026-12-20 | Every email carries the customer's own referral link (bidro.ca/?ref=CODE); referred sign-ups are counted, no reward yet | Referrals are one of the two chosen channels; a reward can be added once we see whether people share |
| 2026-12-20 | Ad landing page /government-jobs (FR /fr/contrats-publics) shows live open-job counts per trade from site_stats; ?trade=code picks the headline | Ads can send each trade to a page with its own number |
| 2026-12-20 | Real privacy policy and terms (EN/FR) replace the placeholder; to be reviewed by a lawyer before spending much on ads | Strangers from ads need them; written in plain words by Claude, not legal advice |
| 2026-12-20 | 'Change what I get' in emails opens an email to hello@bidro.ca until a settings page exists | The old link pointed to a /preferences page that was never built |
| 2026-12-23 | Used the ideas in github.com/zubair-trabzada/geo-seo-claude (checklists for search and AI search) without installing it: robots.txt, sitemap, canonical tags, structured data, share images, llms.txt, real 404 page | The repo is instructions plus Python scripts; the useful parts are plain website files, so nothing had to be added to the computer |
| 2026-12-23 | Search engines and AI assistants may all read the public pages; email-button paths are off limits to crawlers | Being quoted by AI search is free reach; button links must not be pressed by robots |
| 2026-12-23 | Site says federal tenders only, until SEAO is switched on; bidder counts, the trade/province picker and My account are no longer mentioned | They weren't true or didn't exist, and search and AI tools repeat what the site says |
| 2026-12-23 | The building address stays out of the structured data; it appears only in the footers and privacy page where the law needs it | It is a home address |
| 2026-12-23 | New home page leads with a price lookup by trade; each trade gets its own past-prices page (EN/FR). On branch new-home until Mohammed approves it | Past prices are what competitors don't show; free tools and data pages can bring search visitors |
| 2026-12-23 | Public prices use a strict filter (collector/prices.py): the title must name the trade, one published price, $5,000 or more, no standing offers or amendments. Winners shown only when they are clearly a business | The email matcher put explosives under demolition and drug testing under signs |
| 2026-12-23 | No province breakdown of past prices | Many notices carry the buyer's head office instead of the job's province |
| 2026-12-23 | Animations use the browser's own features, never hide text, and switch off for people who ask for less motion. No animation library | Faster pages; usability research shows people skip text that fades in |
| 2026-12-23 | Emails use the strict price filter from the website, up to 20 similar contracts, always worded "across Canada" | Replaces the loose matching: small repairs and standing offers were setting the range, and 8 contracts gave jumpy ranges |
| 2026-12-23 | Contracts with no category code count only for hands-on trades with a clear title, never for goods | Many older notices have no code; without the limit, AI computers landed under furniture |
| 2026-12-23 | New home page and the redesigned pages go live on bidro.ca; sample email is a real tender (Chambly Canal roof) with its real range | Mohammed approved it ("make it my real home page and make my other pages better too"); replaces the made-up sample |
| 2026-12-23 | Emails to real sign-ups are on, set by BIDRO_PHASE5 in the GitHub workflow file. Laptop .env stays "false" | Mohammed said "Turn on emails". One switch, no keys to re-paste, and a run on the laptop can't email customers. Replaces the two-week trial with a named list |
| 2026-12-25 | Sign-up page redesigned: trade and province first, a live panel with open jobs and past prices for that trade, contact details last. Form version is now 2026-12-b; the consent wording and unticked box are unchanged | Mohammed didn't like the old page. It asked for details before showing any value and was four screens long on a phone |
| 2026-12-25 | Toronto needs no permission request. Replaces the 2026-12-13 finding: its open bids are on open.toronto.ca, updated daily, under the Open Government Licence - Toronto | Found while preparing the emails: 863 rows, 46 with a closing date still ahead. So 7 requests, not 8 |
