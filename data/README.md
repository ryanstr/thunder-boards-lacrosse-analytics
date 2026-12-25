# Data and pipeline inputs

## Provided workbook

`NLL_stats_2025-2026_team_shares_corrected.xlsx` is the supplied original workbook. It is included unchanged.

| Worksheet | Contents |
|---|---|
| 2025-2026 Player Stats | 354 players, conventional statistics, calculated rates, contextual metrics, and player shares of team totals |
| Team Offense | Team-level offense and activity metrics |
| Team Defense | Team-level goals/shot/save measures |
| Metric Guide | Definitions and caveats for calculated measures |
| Player-Derived Team Totals | Allocated loose-ball and caused-turnover team totals |

The workbook represents an earlier feature-engineering stage. It can be used to explore the source metrics, but it is not a drop-in input for the rating notebook.

## Expected additional files

These are the historical filenames from the original Colab workflow:

| File | Purpose | Availability |
|---|---|---|
| `NLL_stats_2025-2026_5.0.csv` | Enriched player statistics input for rating model | Not supplied |
| `NLL_stats_2025-2026_5.0_processed.csv` | Output of rating notebook | Produced by notebook with its required input |
| `NLL_stats_2025-2026_8.0_withRatings_simplifiedView.csv` | Final rated player input for card generator | Not supplied |

The later enriched input must include, at minimum, the additional columns used by the composite scoring code:

- `CTO x Team Defense Index`
- `Defensive Activity x Team Index`
- `LB x Team Defense Index`
- `Team-Adjusted Defensive Rating`

The source notebook also relies on the ordering of statistical columns from `G` through `Team-Adjusted Defensive Rating` when calculating Z-scores. Supply the original enriched file rather than substituting the earlier workbook or inventing these fields. The original rated card input may also incorporate adjustments made after the notebook's scoring export.

## Output and publication

The notebooks retain historical results for review and are not rerun as part of portfolio packaging. Generated CSV/JSON/PDF files are ignored by Git by default to avoid accidentally publishing full output datasets or game-card sets.

The included workbook originates from NLLStats.com and includes derived metrics. Verify permission to redistribute underlying data before publishing publicly. If permission is uncertain, remove the workbook from the public repository and keep this documentation instead.
