/**
 * Quantum Crypto Readiness — Read-Only MCP Server & REST API (Cloudflare Worker)
 *
 * Zero dependencies, 100% read-only, zero wallets or money movement.
 * Serves live primary-sourced post-quantum readiness data from GitHub Pages JSON.
 *
 * Routes:
 *   POST /mcp          Streamable HTTP MCP JSON-RPC 2.0 endpoint (5 read-only tools)
 *   GET  /api/chains   Summary list of all 30 networks
 *   GET  /api/chains/:id Full cited dossier for a single network
 *   GET  /api/compare?a=bitcoin&b=qrl Head-to-head comparison
 *   GET  /api/news     Latest crypto quantum news & reality checks
 *   GET  /openapi.json OpenAPI 3.1 schema
 *   GET  /health       Health check
 *   GET  /             Redirects to main Quantum Crypto Readiness website
 */

const SITE_BASE = "https://quantumcryptoready.github.io/quantum-crypto-readiness";
const SERVER_NAME = "quantum-crypto-readiness";
const SERVER_VERSION = "1.0.0";
const CACHE_TTL_MS = 5 * 60 * 1000;

const STAGE_MAP = {
  none: 1,
  unverified: 1,
  planned: 2,
  testing: 3,
  live_optin: 4,
  live_default: 5,
};

let memCache = { chains: null, chainsAt: 0, news: null, newsAt: 0 };

async function fetchCached(kind) {
  const now = Date.now();
  if (kind === "chains" && memCache.chains && now - memCache.chainsAt < CACHE_TTL_MS) {
    return memCache.chains;
  }
  if (kind === "news" && memCache.news && now - memCache.newsAt < CACHE_TTL_MS) {
    return memCache.news;
  }
  const url = `${SITE_BASE}/api/v1/${kind}.json`;
  const res = await fetch(url, { cf: { cacheTtl: 300, cacheEverything: true } });
  if (!res.ok) throw new Error(`Upstream ${kind}.json returned ${res.status}`);
  const data = await res.json();
  if (kind === "chains") {
    memCache.chains = data;
    memCache.chainsAt = now;
  } else {
    memCache.news = data;
    memCache.newsAt = now;
  }
  return data;
}

function findChain(networks, query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return null;
  return (
    networks.find((c) => c.id === q) ||
    networks.find((c) => c.symbol.toLowerCase() === q) ||
    networks.find((c) => c.name.toLowerCase() === q) ||
    networks.find((c) => c.name.toLowerCase().includes(q) || c.id.includes(q))
  );
}

function explainAddressFormat(input) {
  const raw = String(input || "").trim();
  const low = raw.toLowerCase();
  if (low.startsWith("bc1p") || low.includes("taproot") || low.includes("p2tr")) {
    return {
      format: "Bitcoin Taproot (P2TR / bc1p...)",
      signature_scheme: "Schnorr (secp256k1)",
      quantum_vulnerable: true,
      exposure_model: "long_exposure",
      explanation: "Taproot outputs encode a 32-byte tweaked public key directly on-chain rather than a hash. Draft BIP-360 proposes removing the key-spend path, but is not activated.",
      reference_url: `${SITE_BASE}/chains/bitcoin.html`,
    };
  }
  if (low.startsWith("bc1q") || low.startsWith("1") || low.startsWith("3") || low.includes("segwit") || low.includes("p2pkh") || low.includes("p2wpkh")) {
    return {
      format: "Bitcoin Hashed Output (P2PKH / P2SH / SegWit bc1q...)",
      signature_scheme: "ECDSA (secp256k1)",
      quantum_vulnerable: true,
      exposure_model: "short_exposure_if_unused",
      explanation: "Unused hashed Bitcoin outputs keep the raw public key off-chain until first spend. Reusing the address after spending leaves the raw public key permanently visible on-chain (long-exposure).",
      reference_url: `${SITE_BASE}/chains/bitcoin.html`,
    };
  }
  if (low.startsWith("0x") || low.includes("ethereum") || low.includes("evm") || low.includes("eoa")) {
    return {
      format: "Ethereum / EVM Account (0x...)",
      signature_scheme: "ECDSA (secp256k1)",
      quantum_vulnerable: true,
      exposure_model: "exposed_after_first_outgoing_tx",
      explanation: "An EVM address is a Keccak-256 hash of the public key. Receiving funds does not reveal the key, but sending any outgoing transaction publishes an ECDSA signature from which the raw public key is recoverable.",
      reference_url: `${SITE_BASE}/chains/ethereum.html`,
    };
  }
  if ((raw.startsWith("Q") && raw.length >= 40) || low.includes("qrl") || low.includes("xmss")) {
    return {
      format: "Quantum Resistant Ledger (QRL / XMSS)",
      signature_scheme: "XMSS (hash-based, RFC 8391)",
      quantum_vulnerable: false,
      exposure_model: "post_quantum_by_default",
      explanation: "QRL uses hash-based XMSS post-quantum signatures by default for all ordinary mainnet transactions since June 2018.",
      reference_url: `${SITE_BASE}/chains/qrl.html`,
    };
  }
  if (low.includes("solana") || low.includes("ed25519")) {
    return {
      format: "Solana Standard Account (Ed25519)",
      signature_scheme: "Ed25519",
      quantum_vulnerable: true,
      exposure_model: "long_exposure",
      explanation: "Standard Solana addresses are directly the 32-byte Ed25519 public key rather than a hash of it. Solana has also tested an opt-in Winternitz hash-based vault.",
      reference_url: `${SITE_BASE}/chains/solana.html`,
    };
  }
  if (low.includes("near") || low.includes("ml-dsa")) {
    return {
      format: "NEAR Protocol Account (Ed25519 / opt-in ML-DSA-65)",
      signature_scheme: "Ed25519 / secp256k1 (default), ML-DSA-65 FIPS 204 (opt-in)",
      quantum_vulnerable: false,
      exposure_model: "opt_in_post_quantum",
      explanation: "NEAR activated opt-in ML-DSA-65 (FIPS 204) account keys on mainnet in July 2026 (nearcore 2.13.0). Standard accounts remain classical unless opted in.",
      reference_url: `${SITE_BASE}/chains/near.html`,
    };
  }
  return {
    format: raw || "Unknown format",
    quantum_vulnerable: null,
    explanation: "Pass a known format keyword or public address prefix such as 'bc1q', 'bc1p', '1...', '0x...', 'solana', 'near', or 'qrl'. This tool is 100% offline and never inspects private keys or live balances.",
    reference_url: `${SITE_BASE}/guide.html`,
  };
}

const READ_ONLY_ANNOTATIONS = {
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
};

const MCP_TOOLS = [
  {
    name: "get_chain_readiness",
    description: "Get the primary-sourced post-quantum transaction signature readiness status, signature schemes, key facts, and source URLs for one of the top 30 tracked blockchains (e.g. 'bitcoin', 'ETH', 'solana', 'qrl', 'near').",
    inputSchema: {
      type: "object",
      properties: {
        chain: { type: "string", description: "Network ID, name, or ticker symbol (e.g. 'bitcoin', 'ETH', 'QRL', 'algorand')." },
      },
      required: ["chain"],
    },
    annotations: READ_ONLY_ANNOTATIONS,
  },
  {
    name: "compare_chains",
    description: "Compare post-quantum signature readiness side by side between any two tracked blockchains, including migration stage (1 to 5), signature schemes, and source counts.",
    inputSchema: {
      type: "object",
      properties: {
        chain_a: { type: "string", description: "First blockchain name, ID, or ticker (e.g. 'bitcoin')." },
        chain_b: { type: "string", description: "Second blockchain name, ID, or ticker (e.g. 'qrl')." },
      },
      required: ["chain_a", "chain_b"],
    },
    annotations: READ_ONLY_ANNOTATIONS,
  },
  {
    name: "list_chains",
    description: "List all 30 tracked blockchains ordered by 30-day trading volume, optionally filtered by readiness status or whether a post-quantum signature scheme is live/testing.",
    inputSchema: {
      type: "object",
      properties: {
        status: {
          type: "string",
          enum: ["live_default", "live_optin", "testing", "planned", "none"],
          description: "Optional filter by readiness status tier.",
        },
        has_post_quantum_scheme: {
          type: "boolean",
          description: "Optional filter: true returns networks with an active or testnet post-quantum signature scheme.",
        },
      },
    },
    annotations: READ_ONLY_ANNOTATIONS,
  },
  {
    name: "get_quantum_news",
    description: "Get primary-sourced crypto quantum news updates and calm reality checks addressing viral social-media fears (e.g. Google Willow chip vs Bitcoin, exposed supply estimates, SHA-256 vs ECDSA).",
    inputSchema: {
      type: "object",
      properties: {
        category: {
          type: "string",
          enum: ["reality_check", "protocol", "standards"],
          description: "Optional category filter.",
        },
        query: {
          type: "string",
          description: "Optional keyword search (e.g. 'willow', 'bitcoin', 'nist', 'algorand').",
        },
      },
    },
    annotations: READ_ONLY_ANNOTATIONS,
  },
  {
    name: "explain_address_format",
    description: "Offline educational lookup explaining how a blockchain address format exposes or hashes its public key under quantum threat models (e.g. 'bc1q', 'bc1p', '0x', 'solana', 'qrl'). Never accesses private keys or live balances.",
    inputSchema: {
      type: "object",
      properties: {
        format_or_prefix: {
          type: "string",
          description: "Address format name or public prefix (e.g. 'bc1q', 'bc1p', 'taproot', '0x', 'solana', 'qrl').",
        },
      },
      required: ["format_or_prefix"],
    },
    annotations: READ_ONLY_ANNOTATIONS,
  },
];

async function runTool(name, args = {}) {
  if (name === "explain_address_format") {
    return {
      disclaimer: "Educational protocol mechanics only. Not financial, investment, legal, or security advice.",
      ...explainAddressFormat(args.format_or_prefix),
    };
  }
  if (name === "get_quantum_news") {
    const news = await fetchCached("news");
    let items = news.items || [];
    if (args.category) items = items.filter((x) => x.category === args.category);
    if (args.query) {
      const q = String(args.query).toLowerCase();
      items = items.filter((x) => JSON.stringify(x).toLowerCase().includes(q));
    }
    return {
      source: `${SITE_BASE}/news.html`,
      generated_at: news.generated_at,
      count: items.length,
      items,
    };
  }
  const chainsData = await fetchCached("chains");
  const networks = chainsData.networks || [];

  if (name === "get_chain_readiness") {
    const found = findChain(networks, args.chain);
    if (!found) {
      return {
        error: `Network '${args.chain}' not found in the top 30 tracked chains.`,
        available_ids: networks.map((n) => n.id),
      };
    }
    return {
      disclaimer: chainsData.disclaimer,
      migration_stage_out_of_5: STAGE_MAP[found.status] || 1,
      ...found,
    };
  }

  if (name === "compare_chains") {
    const a = findChain(networks, args.chain_a);
    const b = findChain(networks, args.chain_b);
    if (!a || !b) {
      return {
        error: `Could not find both networks (${args.chain_a}, ${args.chain_b}).`,
        available_ids: networks.map((n) => n.id),
      };
    }
    const brief = (c) => ({
      id: c.id,
      name: c.name,
      symbol: c.symbol,
      volume_rank: c.volume_rank,
      status: c.status,
      status_label: c.status_label,
      migration_stage_out_of_5: STAGE_MAP[c.status] || 1,
      has_post_quantum_scheme: c.has_post_quantum_scheme,
      signature_schemes: c.signature_schemes.map((s) => ({
        name: s.name,
        quantum_vulnerable: s.quantum_vulnerable,
      })),
      status_summary: c.status_summary,
      source_count: c.sources.length,
      primary_source_count: c.sources.filter((s) => s.type === "primary").length,
      last_checked: c.last_checked,
      url: c.url,
    });
    return {
      disclaimer: chainsData.disclaimer,
      compare_url: `${SITE_BASE}/compare.html?chains=${a.id},${b.id}`,
      chain_a: brief(a),
      chain_b: brief(b),
    };
  }

  if (name === "list_chains") {
    let list = networks;
    if (args.status) list = list.filter((c) => c.status === args.status);
    if (typeof args.has_post_quantum_scheme === "boolean") {
      list = list.filter((c) => c.has_post_quantum_scheme === args.has_post_quantum_scheme);
    }
    return {
      generated_at: chainsData.generated_at,
      disclaimer: chainsData.disclaimer,
      tracker_url: `${SITE_BASE}/index.html`,
      count: list.length,
      networks: list.map((c) => ({
        volume_rank: c.volume_rank,
        id: c.id,
        name: c.name,
        symbol: c.symbol,
        status: c.status,
        status_label: c.status_label,
        has_post_quantum_scheme: c.has_post_quantum_scheme,
        status_summary: c.status_summary,
        last_checked: c.last_checked,
        url: c.url,
      })),
    };
  }

  throw new Error(`Unknown tool: ${name}`);
}

function jsonRes(obj, status = 200) {
  return new Response(JSON.stringify(obj, null, 2), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": "*",
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "content-type, mcp-session-id, accept",
    },
  });
}

async function handleMcp(request) {
  let body;
  try {
    body = await request.json();
  } catch {
    return jsonRes({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400);
  }
  const id = body.id ?? null;
  const method = body.method;

  if (method === "initialize") {
    return jsonRes({
      jsonrpc: "2.0",
      id,
      result: {
        protocolVersion: "2025-03-26",
        capabilities: { tools: {} },
        serverInfo: { name: SERVER_NAME, version: SERVER_VERSION },
      },
    });
  }
  if (method === "notifications/initialized" || method === "ping") {
    return jsonRes({ jsonrpc: "2.0", id, result: {} });
  }
  if (method === "tools/list") {
    return jsonRes({ jsonrpc: "2.0", id, result: { tools: MCP_TOOLS } });
  }
  if (method === "tools/call") {
    const { name, arguments: args } = body.params || {};
    try {
      const result = await runTool(name, args || {});
      return jsonRes({
        jsonrpc: "2.0",
        id,
        result: {
          content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
          structuredContent: result,
        },
      });
    } catch (err) {
      return jsonRes({
        jsonrpc: "2.0",
        id,
        result: {
          isError: true,
          content: [{ type: "text", text: String(err.message || err) }],
        },
      });
    }
  }
  return jsonRes({ jsonrpc: "2.0", id, error: { code: -32601, message: `Method not found: ${method}` } }, 404);
}

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") {
      return new Response(null, {
        status: 204,
        headers: {
          "access-control-allow-origin": "*",
          "access-control-allow-methods": "GET, POST, OPTIONS",
          "access-control-allow-headers": "content-type, mcp-session-id, accept",
        },
      });
    }

    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (path === "/mcp" && request.method === "POST") {
      return handleMcp(request);
    }
    if (path === "/mcp" && request.method === "GET") {
      return jsonRes({
        name: SERVER_NAME,
        version: SERVER_VERSION,
        transport: "streamable-http",
        read_only: true,
        tools: MCP_TOOLS.map((t) => t.name),
        docs: `${SITE_BASE}/developers.html`,
      });
    }
    if (path === "/health") {
      return jsonRes({ ok: true, name: SERVER_NAME, version: SERVER_VERSION, read_only: true });
    }
    if (path === "/api/chains") {
      const status = url.searchParams.get("status") || undefined;
      const pq = url.searchParams.get("pq");
      const hasPq = pq === "true" ? true : pq === "false" ? false : undefined;
      return jsonRes(await runTool("list_chains", { status, has_post_quantum_scheme: hasPq }));
    }
    if (path.startsWith("/api/chains/")) {
      const id = decodeURIComponent(path.slice("/api/chains/".length));
      return jsonRes(await runTool("get_chain_readiness", { chain: id }));
    }
    if (path === "/api/compare") {
      const a = url.searchParams.get("a") || "bitcoin";
      const b = url.searchParams.get("b") || "qrl";
      return jsonRes(await runTool("compare_chains", { chain_a: a, chain_b: b }));
    }
    if (path === "/api/news") {
      const category = url.searchParams.get("category") || undefined;
      const query = url.searchParams.get("q") || undefined;
      return jsonRes(await runTool("get_quantum_news", { category, query }));
    }
    if (path === "/openapi.json") {
      return jsonRes({
        openapi: "3.1.0",
        info: {
          title: "Quantum Crypto Readiness API",
          version: SERVER_VERSION,
          description: "Read-only primary-sourced post-quantum signature readiness data for the top 30 blockchains.",
        },
        servers: [{ url: url.origin }],
        paths: {
          "/api/chains": { get: { summary: "List all 30 tracked networks" } },
          "/api/chains/{id}": { get: { summary: "Get cited readiness dossier for one network" } },
          "/api/compare": { get: { summary: "Compare two networks side by side (?a=bitcoin&b=qrl)" } },
          "/api/news": { get: { summary: "Get quantum crypto news and social-media reality checks" } },
          "/mcp": { post: { summary: "Streamable HTTP MCP JSON-RPC 2.0 endpoint" } },
        },
      });
    }
    if (path === "/") {
      return Response.redirect(`${SITE_BASE}/developers.html`, 302);
    }
    return jsonRes({ error: "Not found", docs: `${SITE_BASE}/developers.html` }, 404);
  },
};
