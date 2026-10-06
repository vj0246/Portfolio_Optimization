# CLAUDE.md

Guidance for AI agents working in this repository.

## Read first

1. `context.md`: current phase and file map.
2. `plan.md`: milestones and verification checks.
3. `decisions.md`: decisions already made. Do not re-litigate an accepted decision. To change one, add a new entry that supersedes it.

## Rules

- **No code** until the owner has said "implement" for the current phase.
- Each milestone in `plan.md` must pass its verification check before the next one starts.
- Never fabricate numbers, APIs, library versions or citations. Label research claims [V] / [L] / [S].
- **Secrets:** never read or print `.env` files or secrets. Refer to variable names only (`TIINGO_API_KEY`, `FRED_API_KEY`).
- **Vendor data:** never commit it. `data/` and `runs/` are gitignored. Tests use synthetic fixtures only.
- **No lookahead:** signals use data through close t, and trades execute at close t+1. Any change that touches timing needs a no-lookahead test.
- **Logging:**
  - Log every new assumption or decision in `decisions.md`.
  - Put every manual owner action in `todo.md`.
  - Log every backtest configuration run in the trial log, because the DSR depends on a complete trial count.
- Flag any scope expansion as optional and get approval first.
- Minimal, typed (mypy strict), tested code. Match existing style.
