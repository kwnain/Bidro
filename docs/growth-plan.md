# Growth plan (December 23, 2026)

How people find Bidro, in the order to do it. Mohammed's rule still holds: ads and referrals, no cold calls or cold email.

## What the research said

- Free tools bring small companies visitors. One founder of a business tool calls their 26 free calculators and lookups their best source of customers. It's one person's report, not proof. ([Indie Hackers search, various founders](https://www.indiehackers.com/post/how-i-got-my-first-60-customers-from-reddit-without-spending-a-dime-on-ads-3d19b2c47c))
- Pages built from data work only when each page has something useful of its own. Thin copies of one template don't. (marketingskills repo, programmatic-seo guide)
- People skip text that fades in as they scroll, and may think the page has ended. So nothing on our pages hides text. ([Nielsen Norman Group](https://www.nngroup.com/articles/scroll-fading-101/))
- Browsers can now do scroll and page-change animations by themselves, so we need no animation library. ([Chrome](https://developer.chrome.com/articles/scroll-driven-animations), [WebKit](https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/))

## Repos read (nothing installed)

| Repo | Used for |
| --- | --- |
| github.com/coreyhaines31/marketingskills (MIT) | Free-tool, data-page and conversion checklists |
| github.com/oil-oil/oil-ui (MIT) | Motion rules: every movement needs a job |
| github.com/wilwaldon/Claude-Code-Frontend-Design-Toolkit | List of other design tools; none needed now |

## The plan

1. **Past-price pages.** One per trade, English and French, from real award notices. Aimed at searches like "government roofing contracts Canada". Refresh monthly with `python -m collector prices-export`.
2. **Google Search Console and Bing Webmaster Tools.** Submit the sitemap. Needs Mohammed's sign-in.
3. **Before any ad money:** clean the past prices in the emails (see below), turn on live sending, French proofread, one full test signup.
4. **A small Google Ads test,** one trade at a time, sent to that trade's price page. Budget is Mohammed's call. Compare sign-ups per trade with `python -m collector numbers`.
5. **Helpful posts, not adverts.** Share a real finding ("what 41 federal roofing contracts sold for") where contractors already talk, under Mohammed's own name, following each group's rules.
6. **Referrals.** Every email already carries a personal link. Ask for a share after someone presses "I want bid help".

## What to watch

Visits to price pages, sign-ups per trade, and how many people press "I want bid help". Give each test at least two weeks before judging it.

## Known problem: past prices in the emails

The emails match past contracts loosely. For one HVAC job the 8 "similar" contracts included a $1,332 thermostat job and a standing offer. The website uses a stricter filter (collector/prices.py). The emails should use it too, before strangers sign up.
