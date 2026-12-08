# UEFA Matchday

Matchday research board for the UEFA Champions League, Europa League and Conference League.

For every fixture it puts three things side by side:

- **Team form**, split by venue (total / home / away) and by opponent level
  (all / high / mid / low / similar to today's opponent).
- **Market prices** from Kalshi and Polymarket, with bid, ask and volume.
- **Analyst notes** written by LLMs that read the tables, plus an injuries report with sources.

It does not recommend bets. It shows numbers and analysis; the reader decides.

## Status

v0.1 in progress. See [ROADMAP.md](ROADMAP.md).

## How opponent level works

Each past opponent gets a rating on the date of the match, on one European scale, so a league
game and a European night can be compared. Opponents are grouped in three bands, and a fourth
row shows matches against opponents rated close to the upcoming one. Every cell shows how many
matches it contains; small samples are flagged.

## How to run

```bash
uv sync
uv run pytest
uv run python app.py
```

## Data sources

ESPN public JSON, the Kalshi public API and the Polymarket Gamma API. None of them needs a key.
The analysts use the Claude API (`ANTHROPIC_API_KEY` in the environment).

## License

Apache 2.0
