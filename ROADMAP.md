# Roadmap — UEFA Matchday

## Current milestone: v0.1
- [x] ESPN ingest: fixtures for the three competitions and each team's full match history
- [x] Opponent rating on match date (own joint fit; ClubElo was unreachable) and the high / mid / low bands
- [x] Split tables per team: all / high / mid / low / similar-to-today × total / home / away
- [x] Validate the tables and the band cut-offs with Daniel (1750 / 1550, similar = ±75; approved 2026-12-08)
- [ ] Market snapshot: Kalshi winner prices done (60 of 72 events matched by name); still missing the
      12 unmatched names, Kalshi totals / BTTS / spread, and Polymarket
- [ ] Analysts: form, head-to-head and context, injuries (web search), synthesis — 3 test matches first
- [ ] Gradio app and private Hugging Face Space, checked at 360 / 390 / 768 / 1024 / 1440 px

## Next up
- Player-level view: minutes, goals and shots share per player, tied to the injuries report
- History of analyses per match, so a later run can be compared with an earlier one

## Done
- Repo created
