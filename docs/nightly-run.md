# Running Bidro (Monday and Thursday alerts)

Alerts go out Monday and Thursday. Mohammed starts each run by hand the evening before
(Sunday and Wednesday), usually by asking Claude Code to "run Bidro" on the laptop. The run
collects every open tender, loads the latest award results, pulls new signups and answers
from Supabase, matches, builds the emails, and hands them to Resend to deliver at 6 a.m.
Eastern the next morning. Then it logs the run.

The command, from C:\bidro:

    .venv\Scripts\python.exe -m collector nightly --date next

"next" means the next Monday or Thursday. The emails are built for that day (subject,
"closes in N days") and scheduled for 6 a.m. Eastern. Until then they sit in Resend,
where a scheduled email can still be cancelled from the Resend dashboard (Emails).

Missed the evening? Run it the same morning with today's date and the emails go out
right away:

    .venv\Scripts\python.exe -m collector nightly --date 2026-12-21

Run it from one computer only. Bidro's memory (tenders seen, matches already emailed)
lives in data\bidro.sqlite on that computer; another computer would email duplicates.
That is the laptop for now. Before real customers, the run moves to GitHub Actions (free,
on a schedule, with a "Run workflow" button that works from a phone) and its memory moves
online, so no computer has to be on.

If one step fails (say the government site is down), the others still run and the
problem is listed at the end. A second run for the same day sends nothing new.

Sending stays off until SENDING_ENABLED=true in .env, and before phase 5 it only
ever reaches TEST_EMAIL, whatever else is set.
