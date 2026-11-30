# Quantum Readiness Tracker

A website that rates which blockchains can resist future quantum computers, using public, cited sources. It is designed to keep itself up to date, with a person approving only important changes.

## How it works

```
Weekly AI research run  ->  opens a pull request with updated data/chains/*.json
        |
        v
Check workflow (automatic)
  - every claim has a source, evidence meets the rating rules, no banned wording
  - date/link refreshes only        -> merged and published automatically
  - rating change or new wording    -> labeled "needs-approval", you get an email, you press Merge
        |
        v
Deploy workflow -> builds the site and publishes it on GitHub Pages
```

| Path | What it is |
|---|---|
| `data/chains/*.json` | One file per network: status, facts, sources, change log |
| `content/` | Methodology, Disclaimer, Terms, Privacy, Corrections pages |
| `config.json` | Site name, contact, legal details (fill in the `[PLACEHOLDERS]`) |
| `scripts/validate.py` | The rule checker |
| `scripts/build.py` | Builds the website into `dist/` |
| `AGENT-PROMPT.md` | Instructions for the weekly AI research run |
| `.github/workflows/` | Automatic checking, approval routing, and publishing |
| `LEGAL-CHECKLIST.md` | What's covered, and what you still need to do |

## Costs
- GitHub repository, Actions and Pages: free for a public repository.
- Domain name: optional, about $12/year.
- Weekly AI research run: runs on your Claude plan as a scheduled routine.

## Setup (about 30 minutes)

### 1. Fill in `config.json`
Replace every `[PLACEHOLDER]`. The site **refuses to publish** until you do.
- `site_name`: check it isn't someone else's trademark at https://tmsearch.uspto.gov
- `contact_email`: use a dedicated address, not your personal one
- `holdings_disclosure`: be honest about whether you own any listed coins
- `corrections_url`: `https://github.com/YOUR-USERNAME/YOUR-REPO/issues/new?template=correction.yml`
- `site_url`: `https://YOUR-USERNAME.github.io/YOUR-REPO` (or your domain)
- `governing_law_state`, `effective_date` (today), `operator_name` (your name or your LLC)

### 2. Put it on GitHub
Create a free account at github.com, then create a new **public** repository (empty, no README). In this folder run:

```powershell
git init -b main
```
```powershell
git add .
```
```powershell
git commit -m "Initial tracker"
```
```powershell
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO.git
```
```powershell
git push -u origin main
```

### 3. Repository settings on GitHub
- **Settings > Pages**: under Source, choose **GitHub Actions**.
- **Settings > Actions > General > Workflow permissions**: choose **Read and write permissions** and tick **Allow GitHub Actions to create and approve pull requests**.
- **Settings > General > Features**: make sure **Issues** is on (used for corrections).
- Install the **GitHub mobile app** and turn on notifications, so approval requests reach your phone.

### 4. Publish the first time
**Actions > Deploy > Run workflow.** Your site appears at the `site_url` above within a minute or two.

### 5. Turn on the weekly research run
Create a weekly scheduled Claude Code routine connected to this repository, using the text in `AGENT-PROMPT.md` as its instructions. Ask Claude to "schedule the weekly research run for my quantum tracker repo", and it can set this up for you once the repository exists.

### 6. Approving changes (about 5 minutes a week)
When a pull request is labeled **needs-approval**, open it, read the comment that lists what changed, open the changed chain files and click two or three of the new sources, then press **Merge** to publish or **Close** to reject.

While `REVIEW_ALL_WORDING` is `"true"` in `.github/workflows/check.yml`, every new or edited fact waits for you, and only date and link refreshes publish on their own. After a few months of accurate updates, you can set it to `"false"` so that only rating changes need you.

## Working locally
```powershell
python scripts/validate.py
```
```powershell
python scripts/build.py
```
```powershell
python -m http.server 8765 --directory dist
```
Then open http://localhost:8765. Use `python scripts/build.py --release` to check the publishing build.

## Adding a network
Copy `data/chains/cardano.json` to a new file named after the network (lowercase, hyphens), change `id`, `name` and `symbol`, and leave the status `unverified`. The next research run fills it in.
