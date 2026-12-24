import { ROUTES } from "../i18n.js";

// Every public page in both languages. Thank-you style pages are left out on purpose.
const SITE = "https://bidro.ca";
const PAGES = ["home", "jobs", "how", "help", "faq", "signup", "privacy", "terms"];

export function GET() {
  const urls = PAGES.flatMap((p) => ["en", "fr"].map((l) => `  <url>
    <loc>${SITE}${ROUTES[p][l]}</loc>
    <xhtml:link rel="alternate" hreflang="en-CA" href="${SITE}${ROUTES[p].en}"/>
    <xhtml:link rel="alternate" hreflang="fr-CA" href="${SITE}${ROUTES[p].fr}"/>
  </url>`));
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
${urls.join("\n")}
</urlset>
`;
  return new Response(xml, { headers: { "Content-Type": "application/xml; charset=utf-8" } });
}
