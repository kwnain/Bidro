# Bidro launch steps

Dec 19, 2026 · @Mohammed

Two parts. Part 1 works from any computer or your phone and takes about an hour, plus up to a day for the domain to switch over. Part 2 needs your home PC and takes about 45 minutes. Nothing goes to customers until you change one setting at the very end.

Keep every password and key in your password manager. Never paste a key into a chat, an email or a document.

## Part 1: from any computer

### 1. Buy the domain at Cloudflare (10 minutes)

1. Make a free account at cloudflare.com and turn on two-step sign-in.
2. Open Domain Registration, then Register Domains, and search bidro.ca. Cloudflare sells it at cost with no markup; check the price at checkout before you pay.
3. Register as a Canadian individual and leave auto-renew on.

### 2. Domain setup (nothing to do)

Because the domain is bought at Cloudflare, it’s already set up there. There’s no nameserver change and no day of waiting, so you can go straight to step 3.

### 3. An inbox for hello@bidro.ca (5 minutes, free)

1. In Cloudflare, open bidro.ca, then Email, then Email Routing.
2. Create hello@bidro.ca and send it to your personal Gmail.

This is for receiving. Alert emails go out through Resend in step 5. If you later want to write to people from hello@bidro.ca, add Google Workspace then.

### 4. Supabase, the database (10 minutes, free)

1. Make a free account at supabase.com and create a project called bidro, region Canada (Central). Save the database password in your password manager.
2. Open SQL Editor, then New query. Paste the whole file supabase/migrations/0001\_init.sql from the code and press Run. It should say Success.
3. Open Project Settings, then API. Save the Project URL and the service\_role key in your password manager. The service\_role key unlocks everything, so it only ever goes in .env on your home PC and in Cloudflare’s settings.

### 5. Resend, for sending email (10 minutes, free up to 3,000 emails a month)

1. Make a free account at resend.com.
2. Open Domains, add bidro.ca, and let it add its records to Cloudflare (or copy them into Cloudflare’s DNS page by hand). Press Verify.
3. Open API Keys and create one called home-pc with sending access. Save it in your password manager.

### 6. Put the code on GitHub (5 minutes, free)

Done 2026-12-19: the code is in the private repo kwnain/Bidro, and the project is worked on in Claude Code at C:\bidro.

### 7. Put the website online (15 minutes, free)

1. In Cloudflare, open Workers & Pages, then Create, then Pages, then Connect to Git, and pick the bidro repo.
2. Build settings: framework Astro, root directory web, build command npm run build, output directory dist.
3. Environment variables (Production): SUPABASE\_URL, SUPABASE\_SERVICE\_KEY (press Encrypt), PUBLIC\_MAILING\_ADDRESS (your mailing address from step 9), NODE\_VERSION set to 22 (Astro's dependencies now want Node 22 or newer). Leave PUBLIC\_BOOKING\_URL empty for now.
4. Press Save and Deploy. When it finishes, open Custom domains and add bidro.ca.
5. Test it: open bidro.ca, sign up with your own email, then check Supabase, Table Editor, businesses. Your row should be there.

### 8. Claude API key for the advice line (5 minutes, optional)

1. At console.anthropic.com, set a monthly spend limit of US$10 under Billing, then create an API key.
2. Without a key, every tender gets the same general line instead of a tailored one. Everything else works.

### 9. Mailing address (decide once)

Canada’s anti-spam law requires a real mailing address in every email you send. It goes in the footer of every alert and on the website. I suggest a PO box or a virtual mailbox instead of your home address, since thousands of people may see it.

## Part 2: at your home PC

### 10. Install the tools (10 minutes)

1. Install Python 3.12 from python.org. On the first screen, tick Add python.exe to PATH.
2. Install Git from git-scm.com if you used GitHub in step 6.

### 11. Get the code and fill in the settings (10 minutes)

Open PowerShell and run:

```
cd C:\
git clone https://github.com/YOUR-NAME/bidro.git
cd C:\bidro
py -m venv .venv
.venv\Scripts\activate
pip install -r collector\requirements.txt
copy .env.example .env
notepad .env
```

(Without GitHub, unzip the bidro code zip to C:\\bidro and start from the cd C:\\bidro line.)

In .env, fill in from your password manager: TEST\_EMAIL (your own email), SUPABASE\_URL, SUPABASE\_SERVICE\_KEY, RESEND\_API\_KEY, ANTHROPIC\_API\_KEY, SITE\_URL=https://bidro.ca, MAILING\_ADDRESS, and LINK\_SIGNING\_SECRET (any long random string). Leave SENDING\_ENABLED=false and BIDRO\_PHASE5=false for now.

### 12. Check it works on real data (15 minutes)

```
python -m pytest collector/tests
python -m collector columns
python -m collector award-columns
python -m collector run --full
python -m collector awards
```

- The tests should say 17 passed.
- **columns and award-columns** print which column each piece of information comes from. If any line says (not found), send me that output and I’ll fix the mapping.
- **awards** downloads five years of federal results and takes a few minutes.

### 13. Your first real email (5 minutes)

1. In .env, change SENDING\_ENABLED to true. Keep BIDRO\_PHASE5=false, so email can only reach TEST\_EMAIL.
2. Make sure you signed up on bidro.ca with your TEST\_EMAIL address in step 7, choosing roofing or any trade you like.
3. Run python -m collector nightly --date next (the evening before a Monday or Thursday; Resend delivers it at 6 a.m. Eastern). To get it right away instead, use today's date, for example --date 2026-12-21.
4. Check your inbox and spam folder, on your computer and your phone. Press each button once to check it works.

### 14. Runs on GitHub (5 minutes, once)

Updated 2026-12-20: Bidro runs on GitHub's computers, every hour for welcome emails and Monday and Thursday from 4 a.m. Eastern for alerts. No computer has to be on. Setup: upload the memory once (python -m collector db-push), then paste the whole .env into the repository secret BIDRO_ENV. Details in docs/nightly-run.md.

### 15. Two weeks on your own inbox

Read your own Monday and Thursday alerts for two weeks. Mark anything wrong. Then run the labelling test in the README (label-me and score-labels) to check the matching.

### 16. Going live (your call)

When you’re happy, set BIDRO\_PHASE5=true in .env and put the first approved customer emails in ALLOWED\_RECIPIENTS (up to 10). Only those addresses get email until you widen it.

## Costs

| Item | Cost |
| --- | --- |
| bidro.ca at Cloudflare | renews yearly at cost |
| Cloudflare, Supabase, Resend, GitHub | free at this size |
| Claude API advice line | up to US$10 a month, capped |
| Mailing address | depends on the box you choose |
