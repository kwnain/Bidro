import { sb, UUID, redirect } from "../../_supabase.js";

// Email buttons: /a/<token>/help and /a/<token>/not-for-me
// GET only shows a confirm page, so link scanners in mail apps can't press the button for them.
export async function onRequestGet({ params, request }) {
  const { token, action } = params;
  if (!UUID.test(token) || !["help", "not-for-me"].includes(action)) return new Response("Not found", { status: 404 });
  const fr = new URL(request.url).searchParams.get("lang") === "fr";
  const label = action === "help" ? (fr ? "Je veux de l'aide pour cette soumission" : "Yes, I want bid help with this one")
                                  : (fr ? "Pas pour moi" : "Not for me");
  const reasons = fr ? [["wrong_trade", "Pas mon métier"], ["too_big", "Trop gros"], ["too_far", "Trop loin"], ["other", "Autre"]]
                     : [["wrong_trade", "Not my trade"], ["too_big", "Too big"], ["too_far", "Too far"], ["other", "Other"]];
  const choices = action === "not-for-me"
    ? reasons.map(([v, l], i) => `<label style="display:block;margin:8px 0"><input type="radio" name="reason" value="${v}" ${i === 0 ? "checked" : ""}> ${l}</label>`).join("")
    : "";
  const html = `<!DOCTYPE html><html lang="${fr ? "fr" : "en"}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bidro</title><body style="font:17px Arial,sans-serif;max-width:520px;margin:48px auto;padding:0 20px;color:#111">
<div style="border-top:6px solid #111;padding-top:12px;font:800 26px Arial">BIDRO<span style="color:#c8102e">.</span></div>
<form method="post" style="margin-top:28px">${choices}
<button style="font:700 16px Arial;padding:12px 18px;background:#c8102e;color:#fff;border:0;margin-top:12px">${label}</button></form></body></html>`;
  return new Response(html, { headers: { "Content-Type": "text/html; charset=utf-8", "X-Robots-Tag": "noindex" } });
}

export async function onRequestPost({ params, request, env }) {
  const { token, action } = params;
  if (!UUID.test(token) || !["help", "not-for-me"].includes(action)) return new Response("Not found", { status: 404 });
  const form = await request.formData();
  const reason = ["wrong_trade", "too_big", "too_far", "other"].includes(form.get("reason")) ? form.get("reason") : null;
  const rows = await sb(env, `matches?action_token=eq.${token}&select=id,business_id,tender_id`, {
    method: "PATCH",
    body: JSON.stringify({
      response: action === "help" ? "wants_help" : "not_for_me",
      not_for_me_reason: action === "help" ? null : reason,
      responded_at: new Date().toISOString(),
    }),
  });
  if (!rows || !rows.length) return new Response("This link has expired.", { status: 404 });
  const m = rows[0];
  if (action === "help") {
    await sb(env, "requests", { method: "POST", body: JSON.stringify({ business_id: m.business_id, tender_id: m.tender_id, match_id: m.id }) });
  }
  const biz = await sb(env, `businesses?id=eq.${m.business_id}&select=language`);
  const fr = biz?.[0]?.language === "fr";
  return redirect(`${fr ? "/fr/note" : "/noted"}?a=${action}`, request.url);
}
