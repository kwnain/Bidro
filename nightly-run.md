# Nightly run on the home PC (Windows Task Scheduler)

Runs at 5:30 a.m. on weekdays, so alert emails land around 6 a.m. It collects new tenders,
loads the latest award results, pulls new signups from Supabase, matches, sends, and logs the run.

1. Open Task Scheduler, then Create Task.
2. General: name it "Bidro nightly", tick "Run whether user is logged on or not".
3. Triggers: Weekly, 5:30 AM, tick Monday to Friday.
4. Actions: Start a program.
   - Program: the full path to python.exe in the project's .venv, for example
     C:\bidro\.venv\Scripts\python.exe
   - Arguments: -m collector nightly
   - Start in: C:\bidro
5. Settings: tick "Run task as soon as possible after a scheduled start is missed".
6. Conditions: untick "Start the task only if the computer is on AC power" for a laptop,
   and tick "Wake the computer to run this task".

To run it by hand and see what happens:

    python -m collector nightly

If one step fails (say the government site is down), the others still run and the
problem is listed at the end. A failed run returns an error so Task Scheduler shows it.

Sending stays off until SENDING_ENABLED=true in .env, and before phase 5 it only
ever reaches TEST_EMAIL, whatever else is set.
