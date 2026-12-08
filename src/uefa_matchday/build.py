"""Refresh the local data: ``uv run python -m uefa_matchday.build``."""

from __future__ import annotations

from . import dataset, ratings


def main() -> None:
    teams = dataset.participants()
    matches = dataset.build_matches()
    dataset.save(matches, teams)
    snaps = ratings.snapshots(matches)
    snaps.to_parquet(dataset.PROCESSED / "rating_snapshots.parquet", index=False)
    current = ratings.current(matches)
    current.to_parquet(dataset.PROCESSED / "ratings_current.parquet", index=False)
    finished = int(matches["finished"].sum())
    print(
        f"{len(teams)} teams, {len(matches)} matches ({finished} finished), "
        f"{snaps['as_of'].nunique()} rating snapshots, {int(current['rated'].sum())} rated teams"
    )


if __name__ == "__main__":
    main()
