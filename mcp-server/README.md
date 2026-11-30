# Quantum Crypto Readiness — Read-Only MCP Server (Cloudflare Worker)

A zero-dependency, 100% read-only Cloudflare Worker exposing 5 MCP tools and a REST API backed live by `https://quantumcryptoready.github.io/quantum-crypto-readiness/api/v1/`.

- **Zero money movement, zero private keys, zero API keys required.**
- **Free tier friendly:** Caches upstream JSON in memory and at Cloudflare's edge (5 min TTL) with zero KV writes.

## Tools Exposed
1. `get_chain_readiness` — Full status, signature schemes, cited facts, and source URLs for any of the 30 tracked networks.
2. `compare_chains` — Head-to-head comparison of any 2 networks.
3. `list_chains` — Filter all 30 networks by readiness status or post-quantum scheme presence.
4. `get_quantum_news` — Latest crypto quantum news and social-media reality checks.
5. `explain_address_format` — Offline protocol explanation of address-format public-key exposure (`bc1q`, `bc1p`, `0x`, `solana`, `near`, `qrl`).

## Deploy to Your Free Cloudflare Account (2 Minutes)
1. Install Wrangler or use the Wrangler already on your PC:
   ```powershell
   cd mcp-server
   npx wrangler login
   npx wrangler deploy
   ```
2. Copy the deployed URL (e.g. `https://quantum-readiness-mcp.YOUR-SUBDOMAIN.workers.dev/mcp`).
3. Paste it into `"mcp_url"` in `config.json` and into `mcp-server/server.json`.
4. Optional: publish to the official MCP Registry with `mcp-publisher.exe publish` (just like Swap Ripper!).
