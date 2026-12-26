# Part 1 findings (input for the report)

## Data
* 9,792 matches, 32 of 32 league-seasons complete.
* Official points match in 31 of 32 league-seasons. bl2 2010/11: the API table is empty (18 exceptions).
* Goal rows match the score in 96.25% of matches. The rest: no goals entered 152, some missing 112, extra rows 103.
  The main cause is incomplete or wrong volunteer entry.
* About 12% of goal rows have no minute. Attendance is missing for 7,220 matches; one value (450,000) is impossible.
* bl2 2010/11 labels results with resultTypeID 0, so the parser matches on resultName.

## Home advantage (home win %)
| League | Before | Closed doors | After |
|---|---|---|---|
| bl1 | 45.6 | 40.1 | 44.1 |
| bl2 | 43.1 | 44.7 | 43.5 |

The drop shows in bl1 only. bl2 did not fall.

## Model (test seasons 2019/20 to 2025/26, 4,284 matches)
* Fitted: K = 24, home bonus = 80.
* Brier: baseline 0.6512, Elo logit 0.6143, Elo Poisson 0.6147 (lower is better).
* The favourite won 51.3% of bl1 and 45.3% of bl2 matches. bl2 is much harder to predict.

## Where it is weak
* A draw is essentially never the most likely outcome, though about a quarter of matches are draws.
* The home bonus was learned before the empty stadium period.
* No squad, injury or transfer information, so summer changes are picked up only after matches are played.
* Teams entering from the 3. Liga get an average rating, which is a guess and probably generous.

## Other
* Crowd and home points per game correlate at 0.46 (bl1) and 0.34 (bl2). This is not causation: strong teams draw
  crowds, and attendance is only partly filled.
* Longest unbeaten run: Bayern, 53 league matches. Highest Elo: Bayern, 2046 (April 2026).
