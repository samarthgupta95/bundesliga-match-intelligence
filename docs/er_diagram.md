# ER diagram

```mermaid
erDiagram
  dim_league ||--o{ fact_match : has
  dim_team ||--o{ fact_match : "home / away"
  dim_venue |o--o{ fact_match : hosts
  fact_match ||--o{ fact_goal : contains
  fact_match ||--o{ elo_rating : updates
  dim_team ||--o{ elo_rating : rated
  fact_match ||--o{ backtest_prediction : predicted
  dim_team ||--o{ table_validation : checked
  dim_team ||--o{ sim_results : simulated
  dim_league ||--o{ sim_results : for
  etl_run_log ||--o{ dq_results : records
  dim_team { int team_id PK
    string team_name }
  fact_match { int match_id PK
    string league_shortcut FK
    int season_start_year
    int matchday
    int home_team_id FK
    int away_team_id FK
    int venue_id FK }
  fact_goal { int goal_id PK
    int match_id FK }
  elo_rating { int team_id PK
    int match_id PK }
  sim_results { string league_shortcut PK
    int season_start_year PK
    int as_of_matchday PK
    int team_id PK }
```
