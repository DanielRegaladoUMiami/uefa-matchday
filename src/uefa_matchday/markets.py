"""Market prices per fixture. Kalshi here; Polymarket is added in the same shape.

Prices are kept as bid / ask / volume. Nothing in this module computes a midpoint,
an edge or a recommendation (data rule 7).
"""

from __future__ import annotations

import httpx
import pandas as pd

from .names import similarity

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_PREFIX = {"uefa.champions": "KXUCL", "uefa.europa": "KXUEL", "uefa.europa.conf": "KXUECL"}
KALSHI_KINDS = {"GAME": "winner", "TOTAL": "total", "BTTS": "btts", "SPREAD": "spread"}
MATCH_THRESHOLD = 0.6


def kalshi_events(series_ticker: str, client: httpx.Client | None = None) -> list[dict]:
    client = client or httpx.Client(timeout=40)
    events, cursor = [], None
    while True:
        params = {
            "series_ticker": series_ticker,
            "status": "open",
            "limit": 200,
            "with_nested_markets": "true",
        }
        if cursor:
            params["cursor"] = cursor
        data = client.get(f"{KALSHI}/events", params=params).raise_for_status().json()
        events += data.get("events") or []
        cursor = data.get("cursor")
        if not cursor or not data.get("events"):
            return events


def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def kalshi_prices(competition_slug: str, kinds: tuple[str, ...] = ("GAME",)) -> pd.DataFrame:
    """One row per Kalshi market (contract) for open events of one competition."""
    rows = []
    with httpx.Client(timeout=40) as client:
        for kind in kinds:
            series = KALSHI_PREFIX[competition_slug] + kind
            for event in kalshi_events(series, client):
                for market in event.get("markets") or []:
                    rows.append(
                        {
                            "source": "kalshi",
                            "competition_slug": competition_slug,
                            "kind": KALSHI_KINDS[kind],
                            "event_ticker": event.get("event_ticker"),
                            "event_title": event.get("title"),
                            "market_ticker": market.get("ticker"),
                            "outcome": market.get("yes_sub_title"),
                            "bid": _num(market.get("yes_bid_dollars")),
                            "ask": _num(market.get("yes_ask_dollars")),
                            "last": _num(market.get("last_price_dollars")),
                            "volume": _num(market.get("volume_fp", market.get("volume"))),
                            "close_time": market.get("close_time"),
                            "expected_expiration": market.get("expected_expiration_time"),
                        }
                    )
    return pd.DataFrame(rows)


def match_to_fixtures(prices: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """Attach ESPN ``event_id`` to each market event by team names ("Home vs Away" titles).

    Unmatched events keep ``event_id`` = None so the caller can show them as unmatched.
    """
    out = prices.copy()
    out["event_id"] = None
    out["match_score"] = 0.0
    for (comp, title), idx in prices.groupby(["competition_slug", "event_title"]).groups.items():
        parts = [p.strip() for p in str(title).replace(" vs. ", " vs ").split(" vs ")]
        if len(parts) != 2:
            continue
        pool = fixtures[fixtures["league_slug"] == comp]
        best, best_score = None, 0.0
        for fx in pool.itertuples():
            score = min(similarity(parts[0], fx.home), similarity(parts[1], fx.away))
            if score > best_score:
                best, best_score = fx.event_id, score
        if best is not None and best_score >= MATCH_THRESHOLD:
            out.loc[idx, "event_id"] = best
        out.loc[idx, "match_score"] = round(best_score, 2)
    return out
