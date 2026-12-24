# Site and email review (2026-12-20)

An honest look at bidro.ca and the welcome email, plus outside research on what makes a small service look real, not AI-made.

> Update 2026-12-23: the false claims in point 1 are fixed. Correction to point 2: the Bid help page does say who runs Bidro (Mohammed, Toronto). The gap is that the home page doesn't.

## Verdict

The design does not look like typical AI output. There's no purple gradient, no glass effects and no stock photos, the type is bold and the colours are red and black, and it reads like a trade brand. The weak spots are the **claims** and the **missing human**:

1. **Two claims on the home page are false or broken.** This matters more than how anything looks.
   - "We watch federal and Quebec public tenders today": SEAO (Quebec) is switched off in sources.yaml. The same claim is in the FAQ.
   - "Pick a trade and a province to see published results": there is nothing to pick. The section is text only.
   - The sample card says "5 bidders". Federal award data has no bidder count, so a real alert can never show that.
2. **There's no person behind it.** No name, face, city or "why I built this". For a free service asking for an email, that is the biggest trust gap the research points to.
3. **A few tells from the "AI slop" lists:** the 01/02/03 numbered three-column steps, every heading in capitals, a small red label above the headline, and a hero made of a headline, one button and a sample card. None is bad alone; together they look like a template.
4. **No proof yet.** No real numbers on the home page, even though we have them: 102 open jobs now, 31,321 past awards. The /government-jobs page uses them, but the home page doesn't.
5. **"Book a free 15-minute call"** promises something with no booking link behind it.

## Email

- **Delivered** to kaunan786@gmail.com at 8:59 p.m. (Resend log). It's probably in Spam or Promotions, which is normal for a brand-new domain.
- The layout is good. The tender cards, the "past results" price bar and the short check line are the strongest part of the product, and the site should show them more.
- Resend's check flagged one issue: **links don't match the sending domain.** The buttons point to canadabuys.canada.ca. A fix is to send them through bidro.ca (for example bidro.ca/go/TOKEN), which also lets us count clicks without a tracking pixel.
- Resend suggests a subdomain for sending, such as alerts.bidro.ca, so marketing mail can never hurt alert mail. That's a low priority while volume is tiny.
- The best way out of spam is people who want the mail: they open it, reply, and move it to the inbox. **Ask the first users to reply to the welcome email.** Replies are the strongest signal Gmail has.

## Research: what makes it look real

- Use specific numbers you can check, not vague claims. ("102 open government jobs this week, 25 in general contracting" beats "find more opportunities".)
- Show real people, not stock photos. For a solo founder that's one photo, a first name and one honest line about why Bidro exists.
- Contact details should be easy to find on every page. The address and email are in the footer already; a phone number would add more.
- Keep trust signals to about three near the sign-up button: free / no card, the number of live jobs, and who runs it.
- Write copy that couldn't go on a competitor's site. Talk about the contractor's week, not about "opportunities".
- A privacy policy and terms are on the list too. They are live now.

## Competitors (worth knowing)

- **CanadaBuys:** free federal email alerts, keyword-only, federal only.
- **MERX:** paid, covers all levels of government, keyword matching.
- **BidNet Direct:** paid, mostly US with some Canada.
- **Jorpex:** $49 to $149/month, AI matching, many sources. Its comparison page is written by Jorpex itself.
- Bidro's angle: **free, plain-English check lines, and what similar jobs sold for.** None of the others leads with past prices. That should be the headline, not a side section.

## Tools and repos worth using

- **Emails:** React Email (github.com/resend/react-email) or MJML (github.com/mjmlio/mjml). Both make emails that hold up in Outlook. Our hand-written tables work now; switch only if the design grows.
- **Email checks:** Gmail Postmaster Tools (free, shows spam rate for bidro.ca once volume grows) and mail-tester.com (one test send gives a score out of 10).
- **Site analytics:** Cloudflare Web Analytics is on and fine for now. Plausible or Umami (open source) only if we need goals and funnels later.
- **Design check:** the "60 signs of AI slop" list (supercharge.design) as a checklist before each new page.

## Fix plan, in order

1. **Fix the false claims** (an hour): remove "and Quebec" or switch SEAO on; remove "5 bidders" from the sample; build the trade and province picker or change the text.
2. **Add a person:** a short "Who runs Bidro" line with first name, city and why, plus a photo if Mohammed is OK with that.
3. **Lead with the real edge:** the headline about what similar jobs sold for, with live numbers on the home page.
4. **Tone down the template tells:** fewer capitals, no 01/02/03, one sample taken from a real tender.
5. **Email:** links through bidro.ca, a "reply and tell us your trade" line in the welcome, and a mail-tester score.
6. **Then the ads.**

Sources: [Resend: avoid Gmail spam](https://resend.com/docs/knowledge-base/how-do-i-avoid-gmails-spam-folder), [Resend: new domain going to spam](https://resend.com/guides/email/new-domain-emails-going-to-spam), [60 signs of AI slop in UI design](https://supercharge.design/blog/60-signs-of-ai-slop-in-ui-design), [925studios: AI slop web design guide](https://www.925studios.co/blog/ai-slop-web-design-guide), [Inc: everyone sees the AI slop on your website](https://www.inc.com/joe-procopio/everyone-sees-the-ai-slop-on-your-website/91439980), [HubSpot: more trustworthy website](https://blog.hubspot.com/marketing/more-trustworthy-website), [Hook Agency: about pages for trades](https://hookagency.com/blog/about-us-website-pages/), [Jorpex: Canadian tender alert services compared](https://jorpex.com/compare/best-tender-alert-services-canada/), [React Email vs MJML vs Maizzle](https://www.pkgpulse.com/guides/react-email-vs-mjml-vs-maizzle-email-template-2026).
