"""Opponent rating on one European scale, computed from ESPN results.

ClubElo was the first choice but its API did not answer on 2026-12-08, so the rating is
computed here.

Method: a Bradley-Terry fit (the model behind Elo) solved jointly for every team with
Newton's method. A sequential Elo was tried first and rejected: league levels only move
through the few teams that play in Europe, so after four passes it still rated a mid-table
La Liga side level with a micro-state champion (the market had that game at 89%). The joint
fit propagates every cross-league result to every team in one solve.

Each snapshot uses only matches played before its date, weighted by recency, so a team's
pre-match rating never contains later results (data rule 2).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

SCALE = 400 / np.log(10)  # logit units -> Elo points


@dataclass(frozen=True)
class RatingConfig:
    half_life_days: float = 365.0  # weight of a match halves every 12 months
    max_age_days: float = 900.0
    ridge: float = 0.3  # weak pull towards the average team; matters only for tiny samples
    min_matches: int = 12  # fewer matches in the window means "unrated"
    margin_weight: bool = True
    snapshot_every_days: int = 14
    first_snapshot: str = "2024-10-01"


DEFAULT = RatingConfig()


def _margin_weight(goal_diff: np.ndarray) -> np.ndarray:
    d = np.abs(goal_diff)
    return np.where(d <= 1, 1.0, np.where(d == 2, 1.5, 1.75 + (d - 3) / 8))


def expected_score(rating: float, opp_rating: float, home_edge: float = 0.0) -> float:
    return 1.0 / (1.0 + 10 ** (-(rating + home_edge - opp_rating) / 400))


def _played(matches: pd.DataFrame) -> pd.DataFrame:
    p = matches[matches["finished"] & matches["home_goals"].notna()].copy()
    p["hg"] = p["home_goals_90"].fillna(p["home_goals"])
    p["ag"] = p["away_goals_90"].fillna(p["away_goals"])
    return p.sort_values(["date", "event_id"])


def fit(played: pd.DataFrame, as_of: pd.Timestamp, cfg: RatingConfig = DEFAULT):
    """Ratings from matches strictly before ``as_of``.

    Returns (DataFrame[team_id, elo, n_matches], home_advantage_in_elo_points).
    """
    age = (as_of - played["date"]).dt.total_seconds().to_numpy() / 86400
    keep = (age > 0) & (age <= cfg.max_age_days)
    p = played[keep]
    age = age[keep]
    team_ids, inverse = np.unique(
        np.concatenate([p["home_id"].to_numpy(), p["away_id"].to_numpy()]), return_inverse=True
    )
    n_teams, n = len(team_ids), len(p)
    h, a = inverse[:n], inverse[n:]
    diff = (p["hg"] - p["ag"]).to_numpy(float)
    actual = np.where(diff > 0, 1.0, np.where(diff == 0, 0.5, 0.0))
    weight = 0.5 ** (age / cfg.half_life_days)
    if cfg.margin_weight:
        weight = weight * _margin_weight(diff)
    at_home = (~p["neutral"].to_numpy(bool)).astype(float)

    theta = np.zeros(n_teams + 1)  # last entry is home advantage
    k = n_teams
    for _ in range(30):
        exp = 1 / (1 + np.exp(-(theta[h] - theta[a] + theta[k] * at_home)))
        resid = weight * (actual - exp)
        grad = np.zeros(n_teams + 1)
        np.add.at(grad, h, resid)
        np.add.at(grad, a, -resid)
        grad[k] = (resid * at_home).sum()
        grad[:k] -= cfg.ridge * theta[:k]

        w = weight * exp * (1 - exp)
        hess = np.zeros((n_teams + 1, n_teams + 1))
        np.add.at(hess, (h, h), w)
        np.add.at(hess, (a, a), w)
        np.add.at(hess, (h, a), -w)
        np.add.at(hess, (a, h), -w)
        wh = w * at_home
        np.add.at(hess, (h, np.full(n, k)), wh)
        np.add.at(hess, (np.full(n, k), h), wh)
        np.add.at(hess, (a, np.full(n, k)), -wh)
        np.add.at(hess, (np.full(n, k), a), -wh)
        hess[k, k] = wh.sum()
        hess[np.arange(k), np.arange(k)] += cfg.ridge
        step = np.linalg.solve(hess, grad)
        theta += step
        if np.abs(step).max() < 1e-7:
            break

    counts = np.bincount(np.concatenate([h, a]), minlength=n_teams)
    table = pd.DataFrame(
        {"team_id": team_ids, "elo": 1500 + theta[:k] * SCALE, "n_matches": counts}
    )
    return table, float(theta[k] * SCALE)


def snapshots(matches: pd.DataFrame, cfg: RatingConfig = DEFAULT) -> pd.DataFrame:
    """Ratings every ``snapshot_every_days`` days: as_of, team_id, elo, n_matches."""
    played = _played(matches)
    end = pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(days=1)
    start = pd.Timestamp(cfg.first_snapshot, tz="UTC")
    dates = pd.date_range(start, end, freq=f"{cfg.snapshot_every_days}D")
    frames = []
    for as_of in dates:
        table, home_adv = fit(played, as_of, cfg)
        frames.append(table.assign(as_of=as_of, home_advantage=home_adv))
    return pd.concat(frames, ignore_index=True)


def pre_match(matches: pd.DataFrame, snaps: pd.DataFrame) -> pd.DataFrame:
    """Both teams' rating from the latest snapshot dated on or before each match.

    Columns: event_id, home_elo, away_elo, home_n, away_n, home_advantage. Matches before the
    first snapshot, and teams absent from a snapshot, get NaN / 0 (treated as unrated).
    """
    m = matches[["event_id", "date", "home_id", "away_id"]].sort_values("date")
    snaps = snaps.sort_values("as_of")
    out = m[["event_id"]].copy()
    for side in ("home", "away"):
        joined = pd.merge_asof(
            m.rename(columns={f"{side}_id": "team_id"})[["event_id", "date", "team_id"]],
            snaps[["as_of", "team_id", "elo", "n_matches", "home_advantage"]],
            left_on="date",
            right_on="as_of",
            by="team_id",
            direction="backward",
            tolerance=pd.Timedelta(days=45),
        )
        out[f"{side}_elo"] = joined["elo"].to_numpy()
        out[f"{side}_n"] = joined["n_matches"].fillna(0).astype(int).to_numpy()
        if side == "home":
            out["home_advantage"] = joined["home_advantage"].to_numpy()
    return out


def current(matches: pd.DataFrame, cfg: RatingConfig = DEFAULT) -> pd.DataFrame:
    """Ratings as of now: team_id, team, elo, n_matches, rated. ``attrs['home_advantage']``."""
    played = _played(matches)
    table, home_adv = fit(played, pd.Timestamp.now(tz="UTC"), cfg)
    names = pd.concat(
        [
            played[["home_id", "home"]].set_axis(["team_id", "team"], axis=1),
            played[["away_id", "away"]].set_axis(["team_id", "team"], axis=1),
        ]
    ).drop_duplicates("team_id", keep="last")
    table = table.merge(names, on="team_id", how="left")
    table["rated"] = table["n_matches"] >= cfg.min_matches
    table = table.sort_values("elo", ascending=False).reset_index(drop=True)
    table.attrs["home_advantage"] = home_adv
    return table
