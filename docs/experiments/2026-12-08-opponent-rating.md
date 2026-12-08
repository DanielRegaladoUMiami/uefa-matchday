# Opponent rating: how it was chosen (2026-12-08)

## Question
Which rating puts every opponent on one European scale, so "high / mid / low" means the same
thing for a Serie A game and a Conference League qualifier?

## What was tried

| Option | Result |
|---|---|
| ClubElo API | Not usable today: `api.clubelo.com` timed out from two networks. Left as a possible swap-in. |
| Sequential Elo from ESPN results (K=20, home +65, 4 passes) | Rejected. League levels were compressed: Getafe 1507 vs Inter d'Escaldes 1477, a game Kalshi priced at 0.89 for Getafe. |
| Joint Bradley-Terry fit (Newton), recency-weighted | Adopted. |

## Evidence

Out of sample: each UEFA match since 2025-07-01 is predicted with a rating snapshot that only
contains earlier matches (1,038 matches where both teams had 12+ matches).

| Setting | Brier | Calibration slope |
|---|---|---|
| Coin flip | 0.1965 | — |
| margin weight, half-life 270 d, ridge 0.3 | 0.1634 | 0.980 |
| no margin weight, half-life 270 d, ridge 0.3 | 0.1657 | 1.093 |
| no margin weight, half-life 365 d, ridge 1.0 | 0.1696 | 1.218 |
| margin weight, half-life 365 d, ridge 0.1 | 0.1614 | 0.883 |
| **margin weight, half-life 365 d, ridge 0.3 (adopted)** | **0.1623** | **0.978** |

Ridge 0.1 has a slightly lower Brier but a slope of 0.88 (ratings too spread out), so 0.3 was kept.

Against Kalshi winner markets for the 46 upcoming games with a spread of 4 cents or less
(home expected points share, rating vs price):

| Rating | Correlation | Mean absolute difference |
|---|---|---|
| Sequential Elo | 0.773 | 0.100 |
| Joint fit (adopted) | 0.867 | 0.079 |

The market still disagrees on single games (for example Roma v Sporting: rating 0.55, market 0.73).
The rating only knows results; it is used to band opponents, not to price games.

## Known limits
- ESPN has no domestic league for some participants (Kazakhstan, Armenia, Czechia, Slovakia and
  others), and its Romanian and Swiss coverage stops in September 2025. Those teams are rated on
  European matches only. In the last 12 months 30 of 108 participants have fewer than 20 matches
  (minimum 8, median 45).
- Snapshots are every 14 days, so a pre-match rating can be up to two weeks old.
- 38 of 4,089 participant matches in the last 12 months went to extra time in a competition where
  ESPN gives no goal list; their 90-minute score is unknown and they are left out of the tables.

## Bands
Cut-offs 1750 / 1550 on the last 12 months of participant matches: high 26.1%, mid 41.5%,
low 25.5%, unrated 6.9%. "High" is 48 teams today, roughly Champions League level
(the Champions League lower quartile is 1732). Pending Daniel's validation.
