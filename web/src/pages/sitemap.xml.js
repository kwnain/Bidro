import { ROUTES } from "../i18n.js";
import { tradePath } from "../prices.js";
import data from "../data/prices.json";

// Every public page in both languages. Thank-you style pages are left out on purpose.
const SITE = "https://bidro.ca";
const PAGES = ["home", "jobs", "prices", "how", "help", "faq", "signup", "privacy", "terms"];

export function GET() {
  const pages = [...PAGES.map((p) => ROUTES[p]), ...Object.keys(data.trades).map((c) => ({ en: tradePath(c, "en"), fr: tradePath(c, "fr") }))];
  const urls = pages.flatMap((p) => ["en", "fr"].map((l) => `  <url>
    <loc>${SITE}${p[l]}</loc>
    <xhtml:link rel="alternate" hreflang="en-CA" href="${SITE}${p.en}"/>
    <xhtml:link rel="alternate" hreflang="fr-CA" href="${SITE}${p.fr}"/>
  </url>`));
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
${urls.join("\n")}
</urlset>
`;
  return new Response(xml, { headers: { "Content-Type": "application/xml; charset=utf-8" } });
}
