# Legal protection checklist

I'm not a lawyer, and this isn't legal advice. It's what has been built in to reduce risk, plus what only you can do. The biggest remaining step is a short review by a real lawyer.

## Already built in

| Risk | What protects you |
|---|---|
| **Being treated as giving investment advice** | Site covers one technical topic only. Every page footer, the Disclaimer and the Terms say "educational, not advice". No buy, sell or hold language, no price talk, nothing personalized. The checker blocks advice wording automatically. |
| **Defamation (false or damaging claims about a project)** | Facts only, never judgments. The checker blocks words like "scam", "fraud" and "safe investment". Every claim must cite a public source, and claims from projects are attributed to them. Unclear evidence becomes "Not yet checked", never a guess. |
| **Wrong information published by the AI** | Rating changes and new wording need your approval (`REVIEW_ALL_WORDING`). Stronger ratings require more and better sources. "Last checked" dates on every page. Public change log. Corrections process with a form. AI-assisted research disclosed. |
| **Prompt injection** (a web page trying to trick the agent) | Agent instructions treat web content as data, not commands. The agent can only edit `data/chains/`; anything else always needs your approval. |
| **Liability for losses** | Terms of Use: no warranty, no reliance, limitation of liability (capped at $100), indemnity, governing law. |
| **Trademark** | No logos. Names used only to identify networks. "Not affiliated" notice on every page. |
| **Conflicts of interest** | No paid listings, no affiliate links, a public pledge never to change ratings for payment, and a required holdings disclosure. |
| **Copyright** | Facts summarized in our own words. Agent instructed not to copy text. Sources linked, not reproduced. |
| **Privacy** | No accounts, ads or tracking cookies. Privacy Policy included. |
| **Publishing by accident** | The release build refuses to run while any `[PLACEHOLDER]` is unfilled. |

## What you should do

### Before launch
- [ ] **Have a lawyer review** `content/terms.html`, `content/disclaimer.html` and `content/privacy.html`. Many offer a flat-fee review, often a few hundred dollars (my estimate). Ask specifically about financial-information publishing and defamation.
- [ ] **Search the site name** in the USPTO trademark database (tmsearch.uspto.gov) before buying a domain.
- [ ] **Write an honest holdings disclosure** in `config.json`.
- [ ] **Use a dedicated email address** for contact and corrections.

### Ongoing
- [ ] **Never trade the coins around rating changes.** Buying or selling right before publishing a change you approved could look like market manipulation. Simplest is not to hold the listed coins at all, or to disclose and never trade near updates.
- [ ] **Never accept payment, tokens, airdrops or favors** from projects. Not even "consulting".
- [ ] **Answer correction requests within about a week**, especially from project teams. Fast, documented corrections are your best defense against defamation complaints.
- [ ] **Actually read before you press Merge.** Click a couple of the new sources. Your approval is the safety net.
- [ ] If a project's lawyer contacts you, mark the network "Not yet checked" while you review, and talk to your lawyer before replying in detail.

### Before making money from it
- [ ] **Form an LLC** (state fees roughly $50–500) and run the site under it, so personal assets are separate.
- [ ] **Talk to a lawyer before charging subscribers** for alerts or premium data. US law generally exempts general, impersonal publications from investment-adviser rules, but paid, personalized, or trading-oriented features can change that.
- [ ] **Look into media liability or errors-and-omissions insurance** once there's revenue.
- [ ] **Adding an email newsletter?** Update the Privacy Policy, use a reputable email service, and include an unsubscribe link and mailing address (CAN-SPAM).
- [ ] **Licensing ratings to businesses?** Use a written contract with its own disclaimers and liability limits.
