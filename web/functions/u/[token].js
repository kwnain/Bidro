import { sb, UUID, redirect } from "../_supabase.js";

// GET shows a one-button confirm page (mail scanners open links). POST unsubscribes.
// Mail apps' one-click unsubscribe (List-Unsubscribe-Post) also POSTs here.
export async function onRequestGet({ params }) {
  if (!UUID.test(params.token)) return new Response("Not found", { status: 404 });
  const html = `<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Unsubscribe | Bidro</title><body style="font:17px Arial,sans-serif;max-width:520px;margin:48px auto;padding:0 20px;color:#111">
<div style="border-top:6px solid #111;padding-top:12px;font:800 26px Arial">BIDRO<span style="color:#c8102e">.</span></div>
<form method="post" style="margin-top:28px"><button style="font:700 16px Arial;padding:12px 18px;background:#111;color:#fff;border:0">
Unsubscribe / Se désabonner</button></form></body></html>`;
  return new Response(html, { headers: { "Content-Type": "text/html; charset=utf-8", "X-Robots-Tag": "noindex" } });
}

export async function onRequestPost({ params, request, env }) {
  if (!UUID.test(params.token)) return new Response("Not found", { status: 404 });
  const oneClick = request.headers.get("Content-Type")?.includes("form") &&
    (await request.clone().text()).includes("List-Unsubscribe=One-Click");
  await sb(env, "rpc/unsubscribe", { method: "POST", body: JSON.stringify({ p_token: params.token, p_how: oneClick ? "one_click" : "email_link" }) });
  if (oneClick) return new Response("OK");
  const biz = await sb(env, `businesses?unsubscribe_token=eq.${params.token}&select=language`);
  return redirect(biz?.[0]?.language === "fr" ? "/fr/desabonne" : "/unsubscribed", request.url);
}
