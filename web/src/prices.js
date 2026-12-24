// Past contract prices (data/prices.json, made by `python -m collector prices-export`).
// Used at build time and in the browser, so both always agree.
export const BINS = 36;
const LO = Math.log10(5000), HI = Math.log10(100000000);
export const MAX_DOTS = 150;
export const at = (p) => Math.min(Math.max((Math.log10(p) - LO) / (HI - LO), 0), 1);
export const TICKS = [10000, 100000, 1000000, 10000000];

const sig = (v) => { const m = 10 ** Math.max(Math.floor(Math.log10(v)) - 2, 0); return Math.round(v / m) * m; };
export const dollars = (v, lang) => lang === "fr" ? v.toLocaleString("fr-CA") + "\u00a0$" : "$" + v.toLocaleString("en-CA");
export const about = (v, lang) => dollars(sig(v), lang);
export const month = (ym, lang) => new Date(ym + "-15T12:00:00Z").toLocaleDateString(lang === "fr" ? "fr-CA" : "en-CA", { year: "numeric", month: "short", timeZone: "UTC" });

const pct = (a, p) => { const i = (a.length - 1) * p, l = Math.floor(i), h = Math.min(l + 1, a.length - 1); return a[l] + (a[h] - a[l]) * (i - l); };

// jobs: [dollars, month, title, winner], newest first
export function summary(jobs) {
  const s = jobs.map((j) => j[0]).sort((a, b) => a - b);
  const lo = pct(s, 0.25), hi = pct(s, 0.75);
  const shown = jobs.slice(0, MAX_DOTS), stack = {};
  // Cheapest first, so the red middle half stays together inside each column.
  const dots = shown.map((j, i) => [j, i]).sort((a, b) => a[0][0] - b[0][0]).map(([j, i]) => {
    const b = Math.min(Math.floor(at(j[0]) * BINS), BINS - 1);
    const k = (stack[b] = (stack[b] || 0) + 1) - 1;
    return { i, b, k, mid: j[0] >= lo && j[0] <= hi };
  });
  return { n: jobs.length, lo, hi, median: pct(s, 0.5), dots, peak: Math.max(...Object.values(stack)), shown: shown.length };
}

export const SLUGS = {
  roofing: ["roofing", "toiture"], electrical: ["electrical", "electricite"], plumbing_hvac: ["plumbing-hvac", "plomberie-cvc"],
  painting: ["painting", "peinture"], landscaping: ["landscaping", "amenagement-paysager"], snow_removal: ["snow-removal", "deneigement"],
  paving_concrete: ["paving-concrete", "pavage-beton"], demolition_abatement: ["demolition-abatement", "demolition-desamiantage"],
  janitorial: ["janitorial", "entretien-menager"], general_contracting: ["general-contracting", "entreprise-generale"],
  furniture: ["furniture", "mobilier"], engineering_consulting: ["engineering-consulting", "genie-conseil"],
};
export const tradePath = (code, lang) => lang === "fr" ? `/fr/prix-passes/${SLUGS[code][1]}` : `/past-prices/${SLUGS[code][0]}`;
