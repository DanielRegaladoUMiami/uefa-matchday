"""ESPN public JSON client: fixtures, results and team schedules.

The endpoints are undocumented. What was verified on 2026-12-08:
- ``/{league}/scoreboard?dates=YYYY`` returns a full calendar year; date ranges return 400.
- ``/all/teams/{id}/schedule?season=YYYY`` returns every competition a team played that season.
- Scores include extra time. The 90-minute score is rebuilt from the goal list (``details``).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

import httpx

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
COMPETITIONS = {
    "uefa.champions": "Champions League",
    "uefa.europa": "Europa League",
    "uefa.europa.conf": "Conference League",
}
QUALIFYING = ["uefa.champions_qual", "uefa.europa_qual", "uefa.europa.conf_qual"]

RAW_DIR = Path("data/raw/espn")
_FINISHED = {"STATUS_FULL_TIME", "STATUS_FINAL_AET", "STATUS_FINAL_PEN"}
_client: httpx.Client | None = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=40, headers={"User-Agent": "uefa-matchday"})
    return _client


def fetch_json(url: str, max_age_hours: float | None = None, pause: float = 0.15) -> dict | None:
    """GET a JSON document with a disk cache. Returns None when ESPN answers 4xx.

    ``max_age_hours=None`` means a cached copy never expires (finished seasons).
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / (hashlib.sha1(url.encode()).hexdigest()[:20] + ".json")
    if path.exists():
        age_h = (time.time() - path.stat().st_mtime) / 3600
        if max_age_hours is None or age_h <= max_age_hours:
            return json.loads(path.read_text())
    resp = _http().get(url)
    time.sleep(pause)
    if 400 <= resp.status_code < 500:
        path.write_text("null")
        return None
    resp.raise_for_status()
    path.write_text(resp.text)
    return resp.json()


def competition_teams(league: str, max_age_hours: float | None = 24 * 7) -> list[dict]:
    data = fetch_json(f"{BASE}/{league}/teams?limit=500", max_age_hours) or {}
    teams = data.get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", [])
    return [
        {
            "team_id": t["team"]["id"],
            "team": t["team"]["displayName"],
            "abbr": t["team"].get("abbreviation"),
            "logo": (t["team"].get("logos") or [{}])[0].get("href"),
        }
        for t in teams
    ]


def league_year(league: str, year: int, max_age_hours: float | None = None) -> list[dict]:
    """Every event of one league in one calendar year, as normalised match rows."""
    data = fetch_json(f"{BASE}/{league}/scoreboard?dates={year}&limit=1000", max_age_hours)
    if not data:
        return []
    info = (data.get("leagues") or [{}])[0]
    rows = []
    for event in data.get("events", []):
        row = parse_event(event, league_slug=league, league_name=info.get("name"))
        if row:
            rows.append(row)
    return rows


def team_schedule(
    team_id: str, season: int | None = None, max_age_hours: float | None = None
) -> list[dict]:
    """A team's finished matches in every competition for one season (default: current)."""
    url = f"{BASE}/all/teams/{team_id}/schedule"
    if season is not None:
        url += f"?season={season}"
    data = fetch_json(url, max_age_hours)
    if not data:
        return []
    rows = []
    for event in data.get("events", []):
        row = parse_event(event)
        if row:
            rows.append(row)
    return rows


def _score(competitor: dict) -> float | None:
    raw = competitor.get("score")
    if isinstance(raw, dict):
        raw = raw.get("value", raw.get("displayValue"))
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _regulation_goals(details: list[dict] | None, home_id: str, away_id: str) -> tuple | None:
    """Goals scored up to the 90th minute plus stoppage, from the scoreboard goal list."""
    if details is None:
        return None
    home = away = 0
    for d in details:
        if not d.get("scoringPlay") or d.get("shootout"):
            continue
        clock = (d.get("clock") or {}).get("displayValue") or ""
        m = re.match(r"(\d+)", clock)
        if not m:
            return None
        if int(m.group(1)) > 90:  # "90'+4'" is regulation, "93'" is extra time
            continue
        # ESPN lists the team that benefits, own goals included (258/258 qualifying
        # matches of 2026 rebuilt their final score this way).
        team = str((d.get("team") or {}).get("id"))
        if team == home_id:
            home += 1
        elif team == away_id:
            away += 1
        else:
            return None
    return home, away


def parse_event(
    event: dict[str, Any], league_slug: str | None = None, league_name: str | None = None
) -> dict | None:
    comp = (event.get("competitions") or [None])[0]
    if not comp:
        return None
    sides = {c.get("homeAway"): c for c in comp.get("competitors", [])}
    if "home" not in sides or "away" not in sides:
        return None
    home, away = sides["home"], sides["away"]
    league = event.get("league") or {}
    status = (comp.get("status") or event.get("status") or {}).get("type", {})
    status_name = status.get("name", "")
    finished = status_name in _FINISHED
    hg, ag = _score(home), _score(away)
    went_extra = status_name in {"STATUS_FINAL_AET", "STATUS_FINAL_PEN"}

    hg90, ag90, known90 = hg, ag, finished and hg is not None and ag is not None
    if finished and went_extra:
        reg = _regulation_goals(
            comp.get("details"), str(home["team"]["id"]), str(away["team"]["id"])
        )
        if reg is None:
            hg90 = ag90 = None
            known90 = False
        else:
            hg90, ag90 = float(reg[0]), float(reg[1])

    return {
        "event_id": str(event["id"]),
        "date": event["date"],
        "league_slug": league_slug or league.get("slug"),
        "league_name": league_name or league.get("name"),
        "is_tournament": league.get("isTournament"),
        "season_year": (event.get("season") or {}).get("year"),
        "stage": (event.get("season") or {}).get("slug"),
        "home_id": str(home["team"]["id"]),
        "home": home["team"].get("displayName"),
        "away_id": str(away["team"]["id"]),
        "away": away["team"].get("displayName"),
        "status": status_name,
        "finished": finished,
        "home_goals": hg if finished else None,
        "away_goals": ag if finished else None,
        "home_goals_90": hg90 if finished else None,
        "away_goals_90": ag90 if finished else None,
        "score_90_known": bool(known90),
        "extra_time": went_extra,
        "shootout": status_name == "STATUS_FINAL_PEN",
        "neutral": bool(comp.get("neutralSite")),
        "leg": (comp.get("leg") or {}).get("value"),
    }
