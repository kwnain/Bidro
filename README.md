# Bidro

Public tender matches for small Canadian trades firms. Read CLAUDE.md first.

## What's built (phases 0 to 4)

- `collector/` reads CanadaBuys tender notices, stores them in a local SQLite file
  (`data/bidro.sqlite`), matches them to businesses and writes the morning email.
- `web/` is the Astro website in English and French.
- `supabase/migrations/0001_init.sql` is the real database, run in phase 2 on Supabase.
- `docs/` holds the build pack, copy, design brief and nightly run steps.

## First run on the home PC

    python -m venv .venv
    .venv\Scripts\activate          (Windows)   or   source .venv/bin/activate
    pip install -r collector/requirements.txt
    copy .env.example .env          then fill in TEST_EMAIL
    python -m pytest collector/tests
    python -m collector columns     checks the real CanadaBuys file still has the columns we read
    python -m collector run --dry-run
    python -m collector run --full
    python -m collector award-columns    shows which award columns hold the winner, price and bidder count
    python -m collector awards           loads federal award results from the last five fiscal years
    python -m collector seed-test-business
    python -m collector match
    python -m collector email-preview     open data/previews/*.html in a browser

Past results: if award-columns shows "(not found)" for winner or bidders, the email still
shows the price range and leaves that part out. Send me the column list and I'll map it.
To check one tender: python -m collector past <reference number> --trade roofing

Bidro runs on GitHub every hour (welcomes) and Monday and Thursday mornings (alerts); see docs/nightly-run.md.
By hand from the laptop, always with the online memory:

    python -m collector nightly --online-db --date next

Then the labelling test from the build pack:

    python -m collector label-me          fill in the yes/no column in data/label-me.csv
    python -m collector score-labels data/label-me.csv

Website:

    cd web
    npm install
    npm run dev                       http://localhost:4321

The test data in `collector/tests/fixtures/` is made up and marked SYNTHETIC.
The parser was written from the CanadaBuys data dictionary because the real file
couldn't be downloaded while building, so run `columns` before anything else.
