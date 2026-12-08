# UEFA Matchday

## Goal
Matchday research board for the UEFA Champions League, Europa League and Conference League.
For every fixture it shows each team's form split by venue and by opponent level, the
head-to-head record, squad availability, live prices from Kalshi and Polymarket, and notes
written by LLM analysts. It shows numbers and analysis; the user decides what to bet.

## Non-goals
- No edge, EV or stake recommendations. Analysts describe what the numbers say and flag risks.
- No Hard Rock Bet or other sportsbook odds in v0.1.
- No scheduler. Every refresh and every analysis run is started by the user from the UI.

## Stack
- Python 3.11+, uv (deps), ruff via pre-commit
- pandas + pyarrow for the stats tables
- Gradio app, deployed as a **private** Hugging Face Space (free CPU)
- Private Hugging Face dataset as storage (the Space disk is wiped on sleep)
- Claude API for the analysts (`ANTHROPIC_API_KEY` as a Space secret, read with `os.getenv`)

## Data sources
- ESPN public JSON (no key): fixtures, results across all competitions, match stats, lineups, rosters.
  League slugs: `uefa.champions`, `uefa.europa`, `uefa.europa.conf`; `all` for a team's full schedule.
- Kalshi public API: series `KXUCL*`, `KXUEL*`, `KXUECL*` (game, total, spread, BTTS).
- Polymarket Gamma API: series 10204 (UCL), 10209 (UEL), 10437 (UECL). Needs gzip for `limit` > 50.
- Opponent rating: computed here from ESPN results (joint Bradley-Terry fit, `ratings.py`). ClubElo's
  API did not answer on 2026-12-08. Why this method: `docs/experiments/2026-12-08-opponent-rating.md`.
- ESPN gaps: no domestic league for several small countries, Romania and Switzerland stop in
  September 2025. Those teams are rated on European matches only and show few rows.
- Injuries are NOT in ESPN. They come from the injuries analyst (LLM + web search, sources cited).

## Data rules (do not break these)
1. Numbers are computed in code. An LLM never produces a statistic; it reads tables it is given.
2. Opponent level uses the opponent's rating **on the match date**, never today's rating.
3. Opponent bands: high / mid / low on one European scale, plus "similar to today's opponent"
   (rating within a configurable window of the upcoming opponent).
4. Every cell shows its match count. Fewer than 4 matches is flagged as a small sample.
5. Friendlies are excluded. Scores are 90-minute scores; extra time and shootouts are kept apart.
6. Opponents without a rating go to an explicit "unrated" row. Nothing is dropped silently.
7. Market tables show bid, ask and volume. No midpoints on thin books.

## Current milestone
v0.1 — data tables validated on real teams, market snapshot, analysts on 3 test matches, Space live.

## Local rules
- Conventional Commits (feat:, fix:, docs:, refactor:, chore:, test:)
- No `Co-Authored-By` in commits — sole author is Daniel
- Use `uv` not pip; `uv add <pkg>` to add deps
- Pre-commit hooks (ruff) run on every commit
- README/docs in English; conversation can be Spanish
- Secrets never in the repo or the chat. `.env` locally, Space secrets in production.
- No notebooks planned. If one is added, strip outputs before committing.
- iCloud breaks venvs here: the venv lives in `.venv.nosync/` with `.venv` as a symlink.

## How to run
```bash
uv sync
uv run pytest
uv run python -m uefa_matchday.build   # download ESPN data, fit ratings (about 2 min cold)
uv run python app.py                   # local Gradio app (not built yet)
```

## Where things live
- Source: `src/uefa_matchday/`
- Tests: `tests/`
- Experiments: `docs/experiments/`
- Roadmap: `ROADMAP.md`
- Local data cache (gitignored): `data/`
