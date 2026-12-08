import numpy as np
import pandas as pd

from uefa_matchday import ratings, splits
from uefa_matchday.espn import _regulation_goals
from uefa_matchday.names import similarity


def _goal(team, minute, shootout=False):
    return {
        "scoringPlay": True,
        "shootout": shootout,
        "team": {"id": team},
        "clock": {"displayValue": minute},
    }


def test_regulation_goals_drop_extra_time_and_shootout():
    details = [
        _goal("1", "23'"),
        _goal("2", "90'+4'"),
        _goal("2", "93'"),
        _goal("2", "120'+4'"),
        _goal("1", "120'", shootout=True),
    ]
    assert _regulation_goals(details, "1", "2") == (1, 1)
    assert _regulation_goals(None, "1", "2") is None


def test_name_matching():
    assert similarity("Viking", "Viking FK") >= 0.9
    assert similarity("IC Escaldes", "Inter D'Escaldes") >= 0.6
    assert similarity("Aston Villa", "Arsenal") < 0.6


def _matches(rows):
    df = pd.DataFrame(rows, columns=["event_id", "date", "home_id", "away_id", "hg", "ag"])
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["home"], df["away"] = "T" + df["home_id"], "T" + df["away_id"]
    df["home_goals"] = df["home_goals_90"] = df["hg"].astype(float)
    df["away_goals"] = df["away_goals_90"] = df["ag"].astype(float)
    df["finished"], df["neutral"], df["score_90_known"] = True, False, True
    df["extra_time"], df["league_name"] = False, "L"
    return df


def test_rating_orders_teams_and_ignores_later_matches():
    rng = np.random.default_rng(0)
    rows, day = [], pd.Timestamp("2025-01-01")
    for i in range(300):
        h, a = rng.choice(["A", "B", "C"], 2, replace=False)
        strength = {"A": 2.0, "B": 1.0, "C": 0.3}
        rows.append(
            (
                str(i),
                day + pd.Timedelta(days=i),
                h,
                a,
                rng.poisson(strength[h] * 1.2),
                rng.poisson(strength[a]),
            )
        )
    m = _matches(rows)
    played = ratings._played(m)
    table, home_adv = ratings.fit(played, pd.Timestamp("2026-01-01", tz="UTC"))
    elo = table.set_index("team_id")["elo"]
    assert elo["A"] > elo["B"] > elo["C"]
    assert home_adv > 0
    early, _ = ratings.fit(played, pd.Timestamp("2025-03-01", tz="UTC"))
    assert early["n_matches"].sum() == 2 * (m["date"] < "2025-03-01").sum()


def test_split_table_counts_and_small_sample_flag():
    tm = pd.DataFrame(
        {
            "venue": ["home", "away", "home", "away", "neutral"],
            "opp_elo": [1800.0, 1800.0, 1500.0, np.nan, 1600.0],
            "band": ["high", "high", "low", "unrated", "mid"],
            "gf": [2.0, 0.0, 3.0, 1.0, 1.0],
            "ga": [1.0, 0.0, 0.0, 1.0, 2.0],
            "result": ["W", "D", "W", "D", "L"],
            "score_90_known": [True, True, True, True, False],
        }
    )
    t = splits.split_table(tm, upcoming_opp_elo=1780.0).set_index(["level", "venue"])
    assert t.attrs["excluded_unknown_90"] == 1
    assert t.loc[("all", "total"), "n"] == 4
    assert t.loc[("high", "total"), "n"] == 2 and t.loc[("high", "total"), "small_sample"]
    assert t.loc[("similar", "total"), "n"] == 2
    assert t.loc[("unrated", "total"), "n"] == 1
    assert t.loc[("all", "total"), "btts_pct"] == 50
