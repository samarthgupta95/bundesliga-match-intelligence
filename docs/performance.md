# Query 14 performance

## All teams

Before (no team indexes)
```
WindowAgg  (cost=2331.68..2821.28 rows=19584 width=20) (actual time=10.669..17.047 rows=19584 loops=1)
  ->  Sort  (cost=2331.68..2380.64 rows=19584 width=16) (actual time=10.657..11.432 rows=19584 loops=1)
        Sort Key: "*SELECT* 1".team_id, "*SELECT* 1".kickoff_utc
        Sort Method: quicksort  Memory: 1687kB
        ->  Append  (cost=0.00..935.60 rows=19584 width=16) (actual time=0.056..4.802 rows=19584 loops=1)
              ->  Subquery Scan on "*SELECT* 1"  (cost=0.00..418.84 rows=9792 width=16) (actual time=0.056..1.785 rows=9792 loops=1)
                    ->  Seq Scan on fact_match  (cost=0.00..320.92 rows=9792 width=67) (actual time=0.054..1.101 rows=9792 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
              ->  Subquery Scan on "*SELECT* 2"  (cost=0.00..418.84 rows=9792 width=16) (actual time=0.047..1.923 rows=9792 loops=1)
                    ->  Seq Scan on fact_match fact_match_1  (cost=0.00..320.92 rows=9792 width=67) (actual time=0.047..1.249 rows=9792 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
Planning Time: 0.141 ms
Execution Time: 17.702 ms
```
After (ix_match_home, ix_match_away)
```
WindowAgg  (cost=2331.68..2821.28 rows=19584 width=20) (actual time=10.567..16.914 rows=19584 loops=1)
  ->  Sort  (cost=2331.68..2380.64 rows=19584 width=16) (actual time=10.553..11.316 rows=19584 loops=1)
        Sort Key: "*SELECT* 1".team_id, "*SELECT* 1".kickoff_utc
        Sort Method: quicksort  Memory: 1687kB
        ->  Append  (cost=0.00..935.60 rows=19584 width=16) (actual time=0.055..4.633 rows=19584 loops=1)
              ->  Subquery Scan on "*SELECT* 1"  (cost=0.00..418.84 rows=9792 width=16) (actual time=0.054..1.799 rows=9792 loops=1)
                    ->  Seq Scan on fact_match  (cost=0.00..320.92 rows=9792 width=67) (actual time=0.053..1.160 rows=9792 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
              ->  Subquery Scan on "*SELECT* 2"  (cost=0.00..418.84 rows=9792 width=16) (actual time=0.038..1.775 rows=9792 loops=1)
                    ->  Seq Scan on fact_match fact_match_1  (cost=0.00..320.92 rows=9792 width=67) (actual time=0.038..1.096 rows=9792 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
Planning Time: 0.131 ms
Execution Time: 17.552 ms
```

## One team (what the app runs)

Before (no team indexes)
```
WindowAgg  (cost=723.68..737.28 rows=544 width=20) (actual time=1.222..1.389 rows=544 loops=1)
  ->  Sort  (cost=723.68..725.04 rows=544 width=16) (actual time=1.218..1.237 rows=544 loops=1)
        Sort Key: "*SELECT* 1".kickoff_utc
        Sort Method: quicksort  Memory: 50kB
        ->  Append  (cost=0.00..698.96 rows=544 width=16) (actual time=0.020..1.159 rows=544 loops=1)
              ->  Subquery Scan on "*SELECT* 1"  (cost=0.00..348.12 rows=272 width=16) (actual time=0.020..0.584 rows=272 loops=1)
                    ->  Seq Scan on fact_match  (cost=0.00..345.40 rows=272 width=67) (actual time=0.020..0.566 rows=272 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL) AND (home_team_id = 40))
                          Rows Removed by Filter: 9520
              ->  Subquery Scan on "*SELECT* 2"  (cost=0.00..348.12 rows=272 width=16) (actual time=0.015..0.545 rows=272 loops=1)
                    ->  Seq Scan on fact_match fact_match_1  (cost=0.00..345.40 rows=272 width=67) (actual time=0.014..0.527 rows=272 loops=1)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL) AND (away_team_id = 40))
                          Rows Removed by Filter: 9520
Planning Time: 0.079 ms
Execution Time: 1.420 ms
```
After (ix_match_home, ix_match_away)
```
WindowAgg  (cost=537.73..551.33 rows=544 width=20) (actual time=0.306..0.472 rows=544 loops=1)
  ->  Sort  (cost=537.73..539.09 rows=544 width=16) (actual time=0.302..0.321 rows=544 loops=1)
        Sort Key: "*SELECT* 1".kickoff_utc
        Sort Method: quicksort  Memory: 50kB
        ->  Append  (cost=14.39..513.01 rows=544 width=16) (actual time=0.017..0.202 rows=544 loops=1)
              ->  Subquery Scan on "*SELECT* 1"  (cost=14.39..255.15 rows=272 width=16) (actual time=0.016..0.092 rows=272 loops=1)
                    ->  Bitmap Heap Scan on fact_match  (cost=14.39..252.43 rows=272 width=67) (actual time=0.016..0.074 rows=272 loops=1)
                          Recheck Cond: (home_team_id = 40)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
                          Heap Blocks: exact=56
                          ->  Bitmap Index Scan on ix_match_home  (cost=0.00..14.32 rows=272 width=0) (actual time=0.011..0.011 rows=272 loops=1)
                                Index Cond: (home_team_id = 40)
              ->  Subquery Scan on "*SELECT* 2"  (cost=14.39..255.15 rows=272 width=16) (actual time=0.011..0.080 rows=272 loops=1)
                    ->  Bitmap Heap Scan on fact_match fact_match_1  (cost=14.39..252.43 rows=272 width=67) (actual time=0.011..0.062 rows=272 loops=1)
                          Recheck Cond: (away_team_id = 40)
                          Filter: (is_finished AND (home_goals_ft IS NOT NULL))
                          Heap Blocks: exact=56
                          ->  Bitmap Index Scan on ix_match_away  (cost=0.00..14.32 rows=272 width=0) (actual time=0.008..0.008 rows=272 loops=1)
                                Index Cond: (away_team_id = 40)
Planning Time: 0.082 ms
Execution Time: 0.506 ms
```

Note: a query over all teams has to read every match, so an index is not expected to help it.