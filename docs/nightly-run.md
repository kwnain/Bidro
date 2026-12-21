# Running Bidro

Updated 2026-12-20. Bidro runs on GitHub's computers, so no computer has to be on
(.github/workflows/bidro.yml, free for a private repo at this size).

## What runs when

- **Every hour:** welcome emails. A new signup gets, within the hour, the tenders open right
  now that fit them. When nobody new is waiting, the run stops in seconds.
- **Monday and Thursday, from 4 a.m. Eastern:** the alert run, once a day. It collects every
  open tender, loads the latest award results, pulls signups and button answers from Supabase,
  matches, and emails each business what's new for them, so it's in by 6 a.m.
- **Run it now:** github.com/kwnain/Bidro, Actions, "Bidro run", "Run workflow". Works in the
  GitHub phone app too. Task "auto" does whatever is due, "welcome" only welcomes,
  "alerts" runs the alerts right away.

## Memory

What Bidro has seen and sent (the SQLite file) lives online in a private Supabase Storage
bucket ("collector"). Each run fetches it first and saves it after, so there are no duplicate
emails wherever it runs. Runs never overlap: GitHub runs one at a time.

## Settings

One repository secret, BIDRO_ENV, holds the whole .env file (Settings, Secrets and variables,
Actions). Change a setting by editing .env on the laptop and pasting it into BIDRO_ENV again.
Until BIDRO_ENV is set, every run skips quietly.

## By hand from the laptop (rarely needed)

Always with --online-db, so the laptop uses the same memory:

    .venv\Scripts\python.exe -m collector nightly --online-db --date next
    .venv\Scripts\python.exe -m collector welcome --online-db

"--date next" builds the alerts for the next Monday or Thursday and Resend delivers them at
6 a.m. Eastern; today's date sends at once. Never run without --online-db once GitHub is on:
a run on old memory would email duplicates.

    .venv\Scripts\python.exe -m collector db-push   upload the laptop's memory (first setup only)
    .venv\Scripts\python.exe -m collector db-pull   download the online memory to look at it

## Safety

If one step fails (say the government site is down), the others still run and the problem is
listed in the run log (Supabase, collector_runs). A failed alert run is tried again the next
hour that day. A second alert run the same day sends nothing new.

Sending stays off until SENDING_ENABLED=true, and before phase 5 it only ever reaches
TEST_EMAIL, whatever else is set.

## Numbers

    .venv\Scripts\python.exe -m collector numbers       sign-ups by week and source, referrals, emails, answers
    .venv\Scripts\python.exe -m collector stats-push    refresh the open-job counts on the landing page (the Monday/Thursday run does this too)
