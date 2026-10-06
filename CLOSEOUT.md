# Close-out checklist

These are the exact steps to secure this project and end it. Do them in order.

- Steps 1-4 are **required**.
- Steps 5-7 are **optional**. Skip them and the project still ends cleanly.

Current state:
- All code, docs and decisions are pushed to GitHub on branch `claude/relaxed-goldberg-6ssu8k`. The repo has no other branch.
- Results, the holdout record and the report exist **only in the temporary cloud container**. They are lost when it is reclaimed.

---

## 1. Save the results before this session ends (REQUIRED, do first)

**Why it matters**
- `runs/` and `reports/` are gitignored and are not on GitHub.
- `runs/` holds the evidence that the holdout was evaluated exactly once (`runs/holdout_done.json`) and the full trial log behind the DSR (`runs/trials.jsonl`).
- If the container is reclaimed, both are gone. Re-running the pipeline would then be a second, unlogged look at the holdout.

**Do one of these:**

- [ ] **Option A (recommended): commit the derived outputs to the private repo.** Reply to Claude: *"commit the derived results"*. Claude will:
  - commit `runs/` minus the `*.log` files, plus `reports/report.html`;
  - log the change to the gitignore policy as a new decision (it supersedes part of D007).

  These files are strategy returns, weights and metrics, not raw vendor prices, so this is allowed for a private repo (D021). About 14 MB.
- [ ] **Option B: download them yourself.** In the Claude app, open `reports/report.html` and save it. Ask Claude to zip `runs/` and send it to you, then keep the zip somewhere safe.

**Done when:** `runs/holdout_done.json`, `runs/trials.jsonl` and `reports/report.html` exist outside this container.

`data/` (raw vendor prices, 14 MB) is deliberately **not** saved, because the licences forbid redistribution. It can be re-downloaded with `uv run python -m portopt.cli fetch`.

## 2. Give the repo a default branch (REQUIRED)

**Why it matters:** the only branch is `claude/relaxed-goldberg-6ssu8k`. Without a `main`, the repo looks empty to anyone who opens it.

- [ ] On GitHub, open `vj0246/Portfolio_Optimization`, then **Branches**.
- [ ] Choose **New branch**, name it `main`, with source `claude/relaxed-goldberg-6ssu8k`.
- [ ] Go to **Settings, General, Default branch**, switch it to `main`, and confirm.
- [ ] Optional: delete `claude/relaxed-goldberg-6ssu8k` afterwards. Do this only after step 1, Option A, has been pushed.

**Done when:** the repo home page shows the README on `main`.

## 3. Make the repo private (REQUIRED, D021)

**Why it matters:** the project is "private first, public once verified", and Yahoo/Tiingo terms are personal-use only.

- [ ] GitHub: **Settings, General, Danger Zone, Change visibility, Make private.**

**Done when:** the repo shows a "Private" badge.

## 4. Accept the open items or close them (REQUIRED: decide, then record it)

Three results are not fully verified (`docs/RESULTS.md` section 4). For each one, either accept it as-is or close it.

| Item | Accept as-is | Or close it |
|---|---|---|
| ETF prices checked against one vendor only (D022) | Leave it marked "pending" in the report | Do step 5 |
| Coinbase vs Coin Metrics misses the 1% tolerance (D024) | Leave it reported as FAIL with its explanation | Nothing further is possible with free data |
| Collar (CLL) model fits poorly (D026) | Leave collar results labelled low-confidence | Needs paid option data (step 7) |

- [ ] Tell Claude your choice, e.g. *"accept all open items, close the project"*. Claude records it in `decisions.md` and sets `context.md` to "Closed".

**Done when:** `context.md` says the project is closed and lists what was accepted.

---

## 5. Optional: close the ETF cross-vendor check

1. Create a free account at https://www.tiingo.com and copy your API token.
2. In the Claude app: session title bar, then the cloud environment menu, then **Edit**. Add an environment variable named `TIINGO_API_KEY` with your token. **Never paste it into chat.**
3. Start a new session (environment changes apply to new sessions) and ask: *"run fetch and validate, but do not rebuild the panel or rerun research"*.
   - Rebuilding the panel or re-running research would change the data behind the already-evaluated holdout.
4. When done, delete the `TIINGO_API_KEY` variable if you no longer need it.

## 6. Optional: go public later (D021)

Do this only after steps 1-4 are complete.

- [ ] Check the Cboe website terms (the PPUT/CLL index chart in the report) and Coin Metrics' CC BY-NC attribution, or ask Claude to remove those items.
- [ ] Make the repo public (the reverse of step 3).
- [ ] Hosting:
  - Report: enable GitHub Pages on a branch or folder containing `report.html`.
  - App (optional): Streamlit Community Cloud. Point it at `app/streamlit_app.py` with the committed `runs/` folder.

## 7. Optional: future upgrades (not needed to end)

- Real option chains, which would fix the collar fit: ORATS ($199/mo) or the Alpha Vantage options plan ($49.99/mo).
- Survivorship-free single stocks: Norgate Platinum ($630/yr).
- Extra methods already researched: CVaR, Schur, HERC, trend-following overlay (`plan.md` section 6).

---

## Nothing to cancel

- No paid services, scheduled jobs, PR watchers or API keys were created.
- The cloud container is cleaned up automatically after the session goes idle.
- Once steps 1-4 are done, the project is complete.
