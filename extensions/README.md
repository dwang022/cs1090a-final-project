# Extensions to the project

This folder builds on milestones 2 and 3. The ten notebooks here are the working notebooks behind Part B of `cs1090a_ms4_main_group77.ipynb`, which condenses them.

> **Read this first.** The saved outputs of these notebooks, and the key results listed below, come from the cleaned table and the model settings as they were at Milestone 3. Since then two problems in the cleaned table have been fixed in `milestone2_data.ipynb`, the final model's settings come from a random search, and the value ranges, hidden-gem test and Best XI use the final model. **The current numbers are in `cs1090a_ms4_main_group77.ipynb`**, where the final model reaches an R² of 0.906 on 2025. The notebooks here still run against the current table and `common.py`, and rerunning one gives numbers close to the main notebook's and not the ones printed below.

- The notebooks sit in four folders that follow the order of the work, from new inputs to models, Scout Lab features and insights.
- They are numbered in reading order across the folders, so a notebook can point to an earlier one by its number.
- Each notebook opens with its starting point in the earlier work, what it adds and its key results.

## Folders

| Folder | Notebooks | What it covers |
|---|---|---|
| 1_inputs | 01 Match and club inputs, 02 Past-value inputs | The new inputs and what each group adds |
| 2_models | 03 Final model, 04 Model with past values | The best stats-only model and the best model that also sees past values |
| 2_models/understanding | 05 Glass-box model | What drives a player's value, as a readable check on the final model |
| 3_features | 06 Value ranges and reasons, 07 Hidden gems, 08 Best XI | What Scout Lab would show, and tests of whether it works |
| 4_insights | 09 League exchange rates, 10 Fees and values | Findings about the market that stand on their own |

## Key results

### Inputs

- **The new match and club inputs lift R² on 2025 from 0.830 to 0.892 with the milestone 3 model.** Team results add the most, and the gap for injured players shrinks from about 17% to about 2%.
- **Last season's value lifts R² on 2025 from 0.900 to 0.945 on top of the stats-only inputs.** Transfer fees add a little more, while older values and recent form add nothing measurable.

### Models

- **The final model reaches an R² of 0.900 on 2025, and its typical miss falls from a factor of 1.50 to 1.34.** It never sees the player's past values, so it can disagree with the market.
- **The model with past values reaches an R² of 0.950 on 2025, against 0.925 for milestone 3's version.** It mostly repeats the market's last opinion, so it is never used to flag hidden gems.
- **The glass-box model gives up about 0.03 of R² against boosting with the same inputs.** In return every effect is a curve, which shows that value peaks in the early twenties and rises with minutes and club strength.

### Features

- **The 80% value ranges cover 81 to 82% of 2025 values.** They are widest for young players and players with few minutes.
- **The hidden-gem gap is a real but modest lead.** The top 10% by gap grows about 15% faster than the average player, or about 7% if every player who leaves the data lost half their value, and simply picking the youngest 10% grows faster still.
- **The model's Best XI beats the most expensive XI in all six seasons tested when averaged over budgets.** Most of its gain comes from the rebound after the pandemic cut in 2019.

### Insights

- **Most of the league gap is about who plays there.** The average Scottish player is worth about 6% of the average Premier League player, but the same player gains only about 30% in value by moving between the two.
- **English clubs pay about a third more than Transfermarkt values.** Values match fees on average, but single fees spread so widely that a typical fee is a poor forecast for one deal.

## The final model

Scout Lab would run on the stats-only model from notebook 03. It estimates a player's value from how they played and where, and it never sees any of their past Transfermarkt values, which is what lets it disagree with the market and flag hidden gems.

| Part | Choice |
|---|---|
| Target | Log10 of the player's last Transfermarkt value on or before 30 June |
| Inputs | The 26 milestone 3 inputs plus the four groups from notebook 01, for 43 in total |
| Method | LightGBM, with league, position, sub-position and foot as categories |
| Settings | The winner of a random search over 40 settings, each fitted on 2012 to 2022 and scored on 2023 (`lightgbm_search` in common.py) |
| Training | Every season before the one being estimated, with the number of trees chosen using 2023 as the stopping season |
| Accuracy | R² of 0.906 on 2025 in the main notebook, with a typical miss of a factor of 1.34 |

Scout Lab would build everything it shows on these estimates.

| Output | How it is built | Notebook |
|---|---|---|
| Estimated value | The model's prediction | 03 |
| 80% value range | Low and high quantile models with a conformal correction from the previous season | 06, and section 15 of the main notebook for the final model |
| Reasons | An exact Shapley breakdown of the estimate by input group | 06 |
| Hidden-gem flag | The top 10% of players by how far the estimate sits above the actual value, read alongside age | 07 |
| Best XI | The 4-3-3 with the highest total estimate within a budget | 08 |

- Notebooks 06 to 08 run on the milestone 3 model, so their results compare directly with the earlier work.
- Sections 15 to 17 of the main notebook repeat the three features on the final model, with the milestone 3 model as the comparison.
- The model with past values in notebook 04 suits questions about how values move from one season to the next and is never used to flag hidden gems.
- The glass-box model in notebook 05 is a readable check on the final model rather than a replacement.

## How to run

1. Download the Kaggle data into the data folder, as the main README explains. These notebooks need the match tables, not just the cleaned table.
2. Install the packages in the requirements.txt at the top of the repository, for example with `uv pip install -r requirements.txt` inside a Python 3.11 environment.
3. Open a notebook and run all cells. Each notebook finds common.py in this folder on its own. Most take a few minutes on a laptop CPU with no GPU needed, and the ones that fit the final model several times (02 and 04) or the glass-box model (05) take longer.

The first run stores season-by-season predictions in the cache folder so that later notebooks can reuse them. Git ignores that folder.

## Things to know

- **The printed numbers come from the cleaned table as it was at Milestone 3.** See the note at the top. The Kaggle data is also updated weekly, so rebuilding the cleaned table from a newer download shifts the results slightly.
- **Every test respects the leakage guardrail.** The new inputs count only matches played up to each player's valuation date, every model and backtest trains only on earlier seasons, and growth into the 2025 test season is never used to choose anything.
- **Growth backtests lose the players who leave the data.** Between a fifth and a quarter of the players flagged as hidden gems have no Transfermarkt value a season later, nearly twice the share among all players, and most of them are never valued again. Every backtest therefore sets its flags before anyone's future is known, reports the share of picks with no next value and shows the result if each of those players lost half their value.
- **Small differences come with intervals.** Comparisons between flags, rules and models report bootstrap intervals, and several small differences, such as the stricter hidden-gem rule against the plain one, turn out to be within chance.
- **The cleaned table had two problems when these notebooks were run, and both are now fixed in milestone2_data.ipynb.** Its season totals also counted matches played after the valuation date (7.5% of appearances, mostly in 2013 to 2015 and 2019), and about 1% of rows sat at clubs that were outside our 14 leagues that season but carried the club's current league, which quietly revealed later promotions. The saved outputs here predate the fixes. On the fixed table the milestone 3 model's R² on 2025 is 0.832, against 0.830 before.
- **All inputs are built in common.py.** Notebooks 01 and 02 describe them, and every other notebook loads them from there.
