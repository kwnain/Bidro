import { sb, redirect } from "../_supabase.js";

const TRADES = new Set(["roofing","general_contracting","electrical","plumbing_hvac","painting","flooring","doors_windows",
  "landscaping","snow_removal","paving_concrete","fencing","demolition_abatement","janitorial","security_systems","av_it",
  "furniture","signage","moving_storage","printing","engineering_consulting"]);
const PROVINCES = new Set(["ON","QC","BC","AB","MB","SK","NS","NB","NL","PE","YT","NT","NU"]);
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export async function onRequestPost({ request, env }) {
  const f = await request.formData();
  const lang = f.get("page_lang") === "fr" ? "fr" : "en";
  const back = lang === "fr" ? "/fr/inscription" : "/sign-up";
  if (f.get("website")) return redirect(lang === "fr" ? "/fr/bienvenue" : "/welcome", request.url); // bot trap
  const email = String(f.get("email") || "").trim().toLowerCase();
  const trades = f.getAll("trades").filter((t) => TRADES.has(t));
  const provinces = f.getAll("provinces").filter((p) => PROVINCES.has(p));
  const biz = String(f.get("business_name") || "").trim().slice(0, 120);
  const name = String(f.get("contact_name") || "").trim().slice(0, 80);
  if (!EMAIL.test(email) || !biz || !name || !trades.length || !provinces.length || f.get("consent") !== "yes") {
    return redirect(back + "?error=1", request.url);
  }
  const max = parseInt(String(f.get("max_dollars") || ""), 10);
  let attr = {};
  try {
    const a = JSON.parse(String(f.get("attr") || "{}"));
    for (const k of ["source", "medium", "campaign", "ref", "landing", "referrer"]) {
      if (typeof a[k] === "string" && a[k]) attr[k] = a[k].slice(0, 300);
    }
  } catch (e) { attr = {}; }
  try {
    await sb(env, "rpc/create_signup_v2", {
      method: "POST",
      body: JSON.stringify({
        p_business_name: biz, p_contact_name: name, p_email: email,
        p_language: f.get("language") === "fr" ? "fr" : "en",
        p_trades: trades, p_provinces: provinces, p_max_cents: Number.isFinite(max) ? max * 100 : null,
        p_wording: String(f.get("consent_wording") || "").slice(0, 600),
        p_form_version: String(f.get("form_version") || ""), p_page_url: request.headers.get("Referer") || "",
        p_ip: request.headers.get("CF-Connecting-IP") || null, p_user_agent: request.headers.get("User-Agent") || "",
        p_attr: attr,
      }),
    });
  } catch (e) {
    // A repeat signup with the same email lands here too; send them to the same thank-you page.
    if (!String(e).includes("duplicate key")) return redirect(back + "?error=2", request.url);
  }
  return redirect(lang === "fr" ? "/fr/bienvenue" : "/welcome", request.url);
}
