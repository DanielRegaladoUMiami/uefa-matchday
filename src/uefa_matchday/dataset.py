"""Build the match table: every game of every team in the three UEFA competitions,
plus the full results of their domestic leagues (needed to rate opponents)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from . import espn

PROCESSED = Path("data/processed")
# Pre-season and exhibition competitions. Excluded everywhere (data rule 5).
FRIENDLY_SLUGS = {"club.friendly", "esp.joan_gamper", "jpn.world_challenge"}
FRIENDLY_PREFIXES = ("friendly.",)


def is_friendly(slugs: pd.Series) -> pd.Series:
    return slugs.isin(FRIENDLY_SLUGS) | slugs.fillna("").str.startswith(FRIENDLY_PREFIXES)


def current_season() -> int:
    data = espn.fetch_json(f"{espn.BASE}/uefa.champions/scoreboard", max_age_hours=6) or {}
    return int(data["leagues"][0]["season"]["year"])


def participants() -> pd.DataFrame:
    """Teams of the three competitions, one row per team and competition."""
    rows = []
    for slug, name in espn.COMPETITIONS.items():
        for team in espn.competition_teams(slug):
            rows.append({**team, "competition_slug": slug, "competition": name})
    return pd.DataFrame(rows)


def build_matches(refresh_hours: float = 6, seasons_back: int = 2) -> pd.DataFrame:
    """Download (or read from cache) and return one row per match, deduplicated."""
    season = current_season()
    this_year = datetime.now(UTC).year
    teams = participants()

    schedule_rows: list[dict] = []
    for team_id in teams["team_id"].unique():
        for s in range(season - seasons_back + 1, season + 1):
            max_age = refresh_hours if s == season else None
            schedule_rows += espn.team_schedule(team_id, s, max_age)
    schedules = pd.DataFrame(schedule_rows)

    is_league = schedules["is_tournament"].eq(False) & ~is_friendly(schedules["league_slug"])
    domestic = sorted(schedules.loc[is_league, "league_slug"].dropna().unique())
    leagues = domestic + list(espn.COMPETITIONS) + espn.QUALIFYING

    league_rows: list[dict] = []
    for league in leagues:
        for year in range(season - seasons_back, this_year + 1):
            max_age = refresh_hours if year == this_year else None
            league_rows += espn.league_year(league, year, max_age)
    league_df = pd.DataFrame(league_rows)

    # League rows carry the goal list (90-minute scores), so they win over schedule rows.
    matches = pd.concat([league_df, schedules], ignore_index=True)
    matches = matches.drop_duplicates("event_id", keep="first")
    matches = matches[~is_friendly(matches["league_slug"])].copy()
    matches["date"] = pd.to_datetime(matches["date"], utc=True)
    matches = matches.sort_values(["date", "event_id"]).reset_index(drop=True)
    matches["in_full_league_pull"] = matches["league_slug"].isin(leagues)
    return matches


def save(matches: pd.DataFrame, teams: pd.DataFrame) -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    matches.to_parquet(PROCESSED / "matches.parquet", index=False)
    teams.to_parquet(PROCESSED / "participants.parquet", index=False)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    return (
        pd.read_parquet(PROCESSED / "matches.parquet"),
        pd.read_parquet(PROCESSED / "participants.parquet"),
    )
