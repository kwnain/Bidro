import data from "../../data/prices.json";
export const GET = () => new Response(JSON.stringify(data.trades), { headers: { "Content-Type": "application/json" } });
