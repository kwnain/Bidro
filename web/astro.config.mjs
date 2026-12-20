import { defineConfig } from "astro/config";

// Static pages. The three email-button links and the signup form are handled by
// Cloudflare Pages Functions in ../functions, which call Supabase with the private key.
export default defineConfig({
  site: "https://bidro.ca",
  output: "static",
  trailingSlash: "never",
  build: { format: "file" },
});
