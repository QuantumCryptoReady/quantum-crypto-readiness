import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import worker from "./worker.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const distApi = path.resolve(__dirname, "..", "dist", "api", "v1");

globalThis.fetch = async (url) => {
  const u = String(url);
  if (u.endsWith("/chains.json")) {
    const body = fs.readFileSync(path.join(distApi, "chains.json"), "utf-8");
    return new Response(body, { status: 200, headers: { "content-type": "application/json" } });
  }
  if (u.endsWith("/news.json")) {
    const body = fs.readFileSync(path.join(distApi, "news.json"), "utf-8");
    return new Response(body, { status: 200, headers: { "content-type": "application/json" } });
  }
  return new Response("Not found", { status: 404 });
};

async function mcpCall(method, params = {}, id = 1) {
  const req = new Request("https://test.local/mcp", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id, method, params }),
  });
  const res = await worker.fetch(req);
  assert.equal(res.status, 200);
  return res.json();
}

const health = await (await worker.fetch(new Request("https://test.local/health"))).json();
assert.equal(health.ok, true);
assert.equal(health.read_only, true);

const init = await mcpCall("initialize");
assert.equal(init.result.serverInfo.name, "quantum-crypto-readiness");

const list = await mcpCall("tools/list");
assert.equal(list.result.tools.length, 5);
for (const t of list.result.tools) {
  assert.equal(t.annotations.readOnlyHint, true);
  assert.equal(t.annotations.destructiveHint, false);
  assert.equal(t.annotations.idempotentHint, true);
  assert.equal(t.annotations.openWorldHint, false);
}

const btc = await mcpCall("tools/call", { name: "get_chain_readiness", arguments: { chain: "BTC" } });
assert.equal(btc.result.structuredContent.id, "bitcoin");
assert.equal(btc.result.structuredContent.status, "planned");

const cmp = await mcpCall("tools/call", { name: "compare_chains", arguments: { chain_a: "bitcoin", chain_b: "qrl" } });
assert.equal(cmp.result.structuredContent.chain_a.migration_stage_out_of_5, 2);
assert.equal(cmp.result.structuredContent.chain_b.migration_stage_out_of_5, 5);

const pqList = await mcpCall("tools/call", { name: "list_chains", arguments: { has_post_quantum_scheme: true } });
assert.equal(pqList.result.structuredContent.count, 6);

const news = await mcpCall("tools/call", { name: "get_quantum_news", arguments: { category: "reality_check", query: "willow" } });
assert.equal(news.result.structuredContent.count, 1);

const fmt = await mcpCall("tools/call", { name: "explain_address_format", arguments: { format_or_prefix: "bc1p" } });
assert.equal(fmt.result.structuredContent.exposure_model, "long_exposure");

const restCmp = await (await worker.fetch(new Request("https://test.local/api/compare?a=ethereum&b=near"))).json();
assert.equal(restCmp.chain_a.id, "ethereum");
assert.equal(restCmp.chain_b.id, "near");

const openapi = await (await worker.fetch(new Request("https://test.local/openapi.json"))).json();
assert.equal(openapi.openapi, "3.1.0");

console.log("ALL MCP WORKER & REST API TESTS PASSED!");
