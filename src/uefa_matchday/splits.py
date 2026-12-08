"""Team form split by venue and by opponent level (data rules 2-6 in CLAUDE.md)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

LEVELS = ["all", "high", "mid", "low", "similar", "unrated"]
VENUES = ["total", "home", "away"]


@dataclass(frozen=True)
class SplitConfig:
    high_from: float = 1750.0  # opponent rating at or above this is "high"
    low_below: float = 1550.0  # opponent rating below this is "low"
    similar_window: float = 75.0  # "similar" = within this many points of today's opponent
    min_opp_matches: int = 12  # opponents with fewer rated matches are "unrated"
    small_sample: int = 4


DEFAULT = SplitConfig()


def team_matches(
    matches: pd.DataFrame,
    pre: pd.DataFrame,
    team_id: str,
    since: pd.Timestamp | None = None,
    cfg: SplitConfig = DEFAULT,
) -> pd.DataFrame:
    """Finished matches of one team, from that team's point of view, newest first."""
    m = matches[matches["finished"]].merge(pre, on="event_id", how="left")
    m = m[(m["home_id"] == team_id) | (m["away_id"] == team_id)]
    if since is not None:
        m = m[m["date"] >= since]
    at_home = (m["home_id"] == team_id).to_numpy()
    out = pd.DataFrame(
        {
            "event_id": m["event_id"].to_numpy(),
            "date": m["date"].to_numpy(),
            "competition": m["league_name"].to_numpy(),
            "venue": np.where(m["neutral"], "neutral", np.where(at_home, "home", "away")),
            "opponent_id": np.where(at_home, m["away_id"], m["home_id"]),
            "opponent": np.where(at_home, m["away"], m["home"]),
            "opp_elo": np.where(at_home, m["away_elo"], m["home_elo"]),
            "opp_n": np.where(at_home, m["away_n"], m["home_n"]),
            "gf": np.where(at_home, m["home_goals_90"], m["away_goals_90"]),
            "ga": np.where(at_home, m["away_goals_90"], m["home_goals_90"]),
            "score_90_known": m["score_90_known"].to_numpy(),
            "extra_time": m["extra_time"].to_numpy(),
        }
    )
    rated = out["opp_n"] >= cfg.min_opp_matches
    out["opp_elo"] = out["opp_elo"].where(rated)
    out["band"] = np.select(
        [~rated, out["opp_elo"] >= cfg.high_from, out["opp_elo"] < cfg.low_below],
        ["unrated", "high", "low"],
        default="mid",
    )
    out["result"] = np.select([out["gf"] > out["ga"], out["gf"] == out["ga"]], ["W", "D"], "L")
    out.loc[~out["score_90_known"], "result"] = None
    return out.sort_values("date", ascending=False).reset_index(drop=True)


def _aggregate(g: pd.DataFrame, cfg: SplitConfig) -> dict:
    n = len(g)
    if n == 0:
        return {"n": 0}
    total = g["gf"] + g["ga"]
    return {
        "n": n,
        "W": int((g["result"] == "W").sum()),
        "D": int((g["result"] == "D").sum()),
        "L": int((g["result"] == "L").sum()),
        "pts_pg": round(((g["result"] == "W") * 3 + (g["result"] == "D")).mean(), 2),
        "gf_pg": round(g["gf"].mean(), 2),
        "ga_pg": round(g["ga"].mean(), 2),
        "btts_pct": round(((g["gf"] > 0) & (g["ga"] > 0)).mean() * 100),
        "over25_pct": round((total > 2.5).mean() * 100),
        "clean_sheets": int((g["ga"] == 0).sum()),
        "failed_to_score": int((g["gf"] == 0).sum()),
        "small_sample": n < cfg.small_sample,
    }


def split_table(
    tm: pd.DataFrame, upcoming_opp_elo: float | None = None, cfg: SplitConfig = DEFAULT
) -> pd.DataFrame:
    """Level x venue table. Matches without a known 90-minute score are left out and counted
    in ``attrs['excluded_unknown_90']``."""
    known = tm[tm["score_90_known"]]
    rows = []
    for level in LEVELS:
        if level == "all":
            sub = known
        elif level == "similar":
            if upcoming_opp_elo is None or np.isnan(upcoming_opp_elo):
                continue
            sub = known[(known["opp_elo"] - upcoming_opp_elo).abs() <= cfg.similar_window]
        else:
            sub = known[known["band"] == level]
        for venue in VENUES:
            g = sub if venue == "total" else sub[sub["venue"] == venue]
            rows.append({"level": level, "venue": venue, **_aggregate(g, cfg)})
    table = pd.DataFrame(rows)
    table.attrs["excluded_unknown_90"] = int((~tm["score_90_known"]).sum())
    return table
