# Bidro

Bidro emails small Canadian contractors matching public tenders every Monday and Thursday by 6 a.m. (only when there is something new), free, with past bid results for similar jobs. Paid work is bid help, quoted per project. Read docs/STATUS.md and docs/DECISIONS.md at the start of every session, and docs/build-pack.md before building.

## Keeping context
- When something is decided, add a row to docs/DECISIONS.md with the date and the reason. Never delete rows; add a new one that replaces the old.
- At the end of a session, update docs/STATUS.md: done, next, blocked.
- Commit and push these files with the code, so every computer and every new chat sees them.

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
- web/                  Astro website (Cloudflare Pages), including the email button endpoints
- collector/            Python nightly jobs (home PC): collect, match, notes, email
- supabase/migrations/  Supabase SQL migrations
- docs/                 STATUS.md, DECISIONS.md, build-pack.md, copy.md, design-brief.md, nightly-run.md
- data/                 local test database and exports (never committed)
