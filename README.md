# Thunder Boards Lacrosse — Player Analytics & Card Generation

**Sports analytics, statistical modeling, and automated tabletop game production**

Developed by **Ryan Strauss**, founder of Pitch Invasion Games, for Thunder Boards Lacrosse, a box lacrosse tabletop simulation. This project translates real National Lacrosse League (NLL) player performance into a common set of game ratings and produces printable player cards for the 2025–26 season.

## Project overview

The objective is to turn a season's multidimensional player statistics into a consistent, role-sensitive rating system that can be used by a tabletop sports simulation. The workflow combines automated web data collection, feature engineering, statistical standardization, weighted composite scoring, nonlinear rating transformations, and automated PDF generation.

## Pipeline

| Stage | Implementation | Output |
|---|---|---|
| 1. Data collection | Python / Playwright | Player statistics in CSV or JSON |
| 2. Feature engineering | Season workbook and derived metrics | Player and team performance dataset |
| 3. Rating construction | pandas / NumPy / Jupyter | 17 game-specific ratings per player |
| 4. Distribution analysis | matplotlib / seaborn | Rating distribution histograms |
| 5. Card production | ReportLab | Printable player card PDF |

The supplied source workbook contains **354 player records**, team offense and defense statistics for **14 teams**, allocated team loose-ball and caused-turnover totals, and a metric guide.

## Rating methodology

- Calculate population Z-scores for numeric player and contextual performance metrics.
- Combine relevant statistics using custom weights to construct 17 skill-specific composites.
- Normalize each composite between its empirical 1.5th and 98.5th percentiles in the final notebook iteration and clip values to the unit interval.
- Apply a category-specific power transformation: 0.40 for standard passing and caused turnovers, 0.60 for selected shooting, dodging, penalties, and faceoff ratings, and 0.85 for remaining categories.
- Scale the transformed values to **15–28**, round to the nearest half-point, and assign 15 to missing final ratings.
- Inspect the resulting distributions to understand how the ratings are allocated across the player population.

The ratings are designed as simulation inputs, not projections of future performance or independently validated measures of player ability. The original notebook also retains its earlier rating transformation for comparison.

### Rating categories

| Skill group | Ratings |
|---|---|
| Shooting | Corner shot, non-corner shot, dunk, create shot |
| Passing | Standard pass, great pass |
| Ball carry | Dodge, keep, transition |
| Defense | Loose balls, caused turnovers, defensive activity, team-adjusted defense |
| Faceoffs | Faceoff power, faceoff win |
| Discipline and availability | Penalty, injury |

### Example rating distributions

![Historical rating distributions from the original notebook](figures/rating-distributions.png)

*Saved output from the final exponent-selection iteration of the rating notebook.*

## Automated player card generation

A ReportLab generator takes the rated player dataset and creates team-themed cards, each with skill ratings, offensive and defensive composite summaries, core season statistics, and rookie/team indicators. Cards are organized by current team and player name.

- Six cards per US-letter page (2 columns × 3 rows).
- Approximate card dimensions: 4.25 × 3.67 inches.
- Optional team filtering and cut guides for test printing.
- The supplied notebook's recorded run generated **354 cards across 59 pages**.

## Repository contents

| File or directory | Purpose |
|---|---|
| [scripts/scrape_nll_players.py](scripts/scrape_nll_players.py) | Browser-based NLL statistics scraper |
| [data/](data/) | Original enhanced season workbook and instructions for intermediate CSV files |
| [notebooks/player_rating_model.ipynb](notebooks/player_rating_model.ipynb) | Feature standardization, composite model, rating distributions and export |
| [notebooks/player_card_generation.ipynb](notebooks/player_card_generation.ipynb) | Original card-production workflow |
| [scripts/generate_player_cards.py](scripts/generate_player_cards.py) | Command-line entry point extracted from the card-generation notebook |
| [figures/](figures/) | Saved analytical visualization |
| [requirements.txt](requirements.txt) | Python dependencies |

## Getting started

Install the Python dependencies from the repository root:

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

### Collect statistics (optional)

```bash
python scripts/scrape_nll_players.py --season 2026 -o data/nll_players.csv
```

The scraper reads the two JavaScript-rendered views of the NLLStats player table and merges them by player ID, or by player name and teams when an ID is unavailable. It supports CSV and JSON exports. Website structure may change over time; respect applicable access and data-use terms.

### Build ratings and cards

The supplied workbook represents an earlier feature-engineering stage, not the exact enriched CSV used in the original rating notebook. Some downstream defensive features and the final ratings CSV were not supplied. See [data/README.md](data/README.md) for the expected inputs. The notebooks and saved outputs document the methodology without claiming that all stages can currently be rerun from the included workbook alone.

After supplying the enriched and final rated datasets, open the notebooks using:

```bash
jupyter lab
```

For direct card generation with a prepared ratings CSV:

```bash
python scripts/generate_player_cards.py data/NLL_stats_2025-2026_8.0_withRatings_simplifiedView.csv -o thunder_boards_cards.pdf --guides
```

Add `--team PHI` to generate only Philadelphia players, or repeat the option to include multiple teams.

## Technologies

Python · pandas · NumPy · Playwright · Jupyter Notebook · matplotlib · seaborn · ReportLab · Statistical Feature Engineering · Sports Analytics

## Data source and project ownership

Player statistics originate from [NLLStats.com](https://nllstats.com/allplayers). The statistical workbook, game-rating methodology, and card-production workflow are provided by Ryan Strauss for Thunder Boards Lacrosse / Pitch Invasion Games. Review source-data redistribution permissions before making the repository public. No open-source license is assigned here.
