# Growth plan (December 23, 2026)

How people find Bidro, in the order to do it. Mohammed's rule still holds: ads and referrals, no cold calls or cold email.

## What the research said

- Free tools bring small companies visitors. One founder of a business tool calls their 26 free calculators and lookups their best source of customers. It's one person's report from a web search summary (original post not checked), not proof.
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

## Fixed: past prices in the emails (2026-12-23)

The emails used to match past contracts loosely (a $1,332 thermostat job and a standing offer counted as "similar" to an HVAC upgrade). They now use the same strict filter as the website, collector/prices.py, with up to 20 similar contracts. Audio-visual/IT emails show no past prices, because no title rule was reliable enough.
