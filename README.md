# Quantum Crypto Readiness

**Independent, primary-source tracker of post-quantum transaction signature readiness across the top 30 blockchains.**

👉 **Live Tracker:** https://quantumcryptoready.github.io/quantum-crypto-readiness/  
🔀 **Compare Networks Side by Side:** https://quantumcryptoready.github.io/quantum-crypto-readiness/compare.html  
📘 **Quantum Exposure Guide:** https://quantumcryptoready.github.io/quantum-crypto-readiness/guide.html  
📡 **RSS Feed:** https://quantumcryptoready.github.io/quantum-crypto-readiness/feed.xml  
🧾 **Public JSON Summary:** https://quantumcryptoready.github.io/quantum-crypto-readiness/api/v1/summary.json  

---

## Current Snapshot (30 Networks · 80 Cited Sources · 37 Primary)

**29 of the top 30 blockchains by trading volume still rely on quantum-vulnerable elliptic-curve signatures by default.**

| Status | Count | Networks |
|---|---:|---|
| **Live by default** | 1 | Quantum Resistant Ledger (QRL — XMSS) |
| **Live, opt-in** | 3 | NEAR Protocol (ML-DSA-65), Algorand (Falcon-1024), Starknet (Falcon-512) |
| **Testing** | 6 | Solana, XRP Ledger, Dogecoin, TRON, Bitcoin Cash, Tezos (ML-DSA-44) |
| **Planned** | 12 | Bitcoin (draft BIP-360/361), Ethereum, Zcash, BNB Chain, Sui, Cardano, Avalanche, Monero, Stellar, Polkadot, Hedera, Aptos |
| **No public plan found** | 8 | Litecoin, TON, Polygon PoS, Internet Computer, Cosmos Hub, Ethereum Classic, Kaspa, IOTA |

*Educational technical information about transaction signatures only. Not financial, investment, legal, or security advice. No project pays to be listed, rated, or ranked.*

---

## Editorial Rules & Verification

Every network file in [`data/chains/`](data/chains/) is checked automatically by [`scripts/validate.py`](scripts/validate.py) before anything can publish:

- **No source, no claim:** Every technical fact and signature scheme must cite a public HTTPS source.
- **Primary sources first:** Official documentation, code repositories, BIPs/EIPs, and release notes are required for `Live by default` and `Live, opt-in` ratings.
- **Facts only, zero hype:** Automated checks block investment advice, price speculation, and subjective labels.
- **Human-in-the-loop rating changes:** Routine date/link refreshes are validated automatically; any rating change waits for human review and approval via GitHub pull request before deploying.

## Report a Correction or Primary Source

Protocol engineers, researchers, and readers can submit corrections or newly published primary documentation via [GitHub Issues](https://github.com/QuantumCryptoReady/quantum-crypto-readiness/issues/new?template=correction.yml) or by opening a pull request updating `data/chains/<network>.json`.

---

## Repository Structure

| Path | Purpose |
|---|---|
| `data/chains/*.json` | Structured source-of-truth records for all 30 networks |
| `data/volume.json` | CoinGecko 30-day average daily volume ordering |
| `content/` | Guide, Newsletter, Methodology, Sponsor, Legal & Corrections pages |
| `scripts/validate.py` | Automated evidence & factual-language rule checker |
| `scripts/build.py` | Zero-dependency static site, RSS, JSON, and sitemap generator |
| `scripts/build_pro_bundle.py` | Compiles offline HTML/PDF briefing, CSV spreadsheet, and full JSON archive |
| `.github/workflows/` | Automated PR validation (`check.yml`) and GitHub Pages deployment (`deploy.yml`) |

## Running Locally

Requires Python 3.10+ (zero third-party dependencies):

```powershell
python scripts/validate.py
python scripts/build.py --release
python -m http.server 8787 --directory dist
```

Then open `http://localhost:8787`.

To add a new network, copy `data/chains/cardano.json` to `data/chains/<network-id>.json`, update `id`, `name`, and `symbol`, and set `status` to `"unverified"` until primary sources are added.
