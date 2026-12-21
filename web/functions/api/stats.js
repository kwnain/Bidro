import { sb } from "../_supabase.js";

// Open tender counts per trade for the landing page. Written by the collector (site_stats).
export async function onRequestGet({ env }) {
  try {
    const rows = await sb(env, "site_stats?key=eq.open_by_trade&select=value,updated_at");
    const body = rows && rows[0] ? { ...rows[0].value, updated_at: rows[0].updated_at } : {};
    return new Response(JSON.stringify(body), {
      headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=600" },
    });
  } catch (e) {
    return new Response("{}", { status: 503, headers: { "Content-Type": "application/json" } });
  }
}
