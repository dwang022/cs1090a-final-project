# Material for the Final Report

These passages were written for the main notebook, `cs1090a_ms4_main_group77.ipynb`, and taken out of it because they belong in the report: limits, assumptions, what changed between milestones and discussion. They are kept here as they stood, with numbers that match the notebook's saved outputs. Section numbers refer to the notebook. This file is not part of the submission zip.

## Limits and next steps (was section 21)

* **The target is Transfermarkt's estimate, not a price.** A model trained on it partly learns Transfermarkt's habits. Section 19 shows values match fees on average but not deal by deal.
* **Only 14 leagues are covered.** Players from other leagues are invisible, and players who leave have no later value. That is why the growth backtests report a pessimistic version.
* **The final model is still biased at the edges.** It overvalues players under €500k by about 20% and undervalues players over €10m by 11 to 17%, and on the 2025 test season its estimates for players aged 21 or under were about 16% too low (section 11.3).
* **The hidden-gem signal is modest.** It beats the average but not a simple "pick young players" rule, and the Best XI result leans on the 2019 pandemic rebound.
* **The settings barely matter, and they were tuned on one season.** The 40 candidates of each search differ by less than 0.01 of R², so the winner is one of several equally good settings. The season-by-season estimates in sections 11.2, 16 and 17 use those settings for seasons before 2023 as well, which is a small amount of hindsight.
* **Rows valued early in the season hold fewer matches.** Match totals stop at the valuation date, so the 2013 to 2015 rows, mostly valued in January or February, cover about half a season. The models have no input for how far into the season a value is dated.
* **The value ranges are uneven.** Coverage is 80% overall but 59% in Scotland and 74% for players aged 21 or under.
* **Things the models can't see:** contract length, wages, injuries beyond in-match substitutions, and anything about how a player actually plays beyond goals, assists and minutes.

**Next steps:** add a per-league correction to the value ranges, add an input for how far into the season the value is dated, correct the bias at the two ends of the value scale, and look for contract data, which is the most obvious thing the market sees and the model does not.

## Assumptions (was in section 6)

* Transfermarkt values are a crowd estimate, not transfer fees. We predict the estimate (section 19 compares it with real fees).
* Only information dated on or before each player's valuation date is used.
* Relationships learned on earlier seasons carry over to the next one. The season-based split is our check on this.
* A player's seasons are treated as separate rows when fitting. When we put intervals on results we resample whole players, since their seasons are linked.
* Players who leave our 14 leagues have no later value. We report how results change if they are assumed to have lost half their value.
* Two problems in the Milestone 2 table are fixed in `milestone2_data.ipynb`: season totals used to include matches played after the valuation date (7.5% of appearances, mostly in 2013 to 2015 and 2019), and about 1% of rows sat at clubs that were outside our 14 leagues that season but carried the club's league today. Every number in this notebook comes from the fixed table.

## The test season was looked at more than once (was in section 20)

One thing to be upfront about: the test season was meant to be looked at once, and by now we have reported 2025 scores for several models. All choices (inputs, settings, which model is final) were made on 2023 and 2024, and the final model's settings on 2023 alone, but the 2025 numbers are no longer a completely untouched estimate.

## What changed since Milestone 3

**Since Milestone 3** two problems in the cleaned table have been fixed in `milestone2_data.ipynb` (match totals now stop at the valuation date, and each club carries the league it played in that season). The final model's settings come from a random search (section 11.1), the final model has its own error analysis (section 11.3), and the value ranges, the hidden-gem test and the Best XI (sections 15 to 17) use the final model.

## Comparison with the Milestone 3 claim about LightGBM (was in section 11.2)

Our Milestone 3 notebook credited LightGBM with a gain of 0.008 over scikit-learn's boosting. That gain was the tuning, mostly the larger number of trees, and not the library.

## How the EDA changed the question (was in section 1)

**How the EDA changed the question.** In Milestone 2 the question was just "can we predict market value". Three things from the EDA below made us change it:

* **Last season's value has a correlation of 0.90 with this season's value** (section 3.5). A model that sees it is accurate but mostly copies what Transfermarkt already said, so it can't tell us who is mispriced. That is why we now keep two kinds of model apart: a **stats-only** model, which is our main one, and a **with-history** model that we only use as an accuracy reference.
* **League is the biggest split in the data** (section 3.3). The Premier League median is about 20 times the Scottish one. This made us ask how much of that gap is the players and how much is the league, which we come back to in section 18.
* **The target is very skewed** (section 3.1), so the question is about relative error. We ask "are we off by a factor of 1.5" and not "are we off by €1m".

## On transfer fees (was in section 19)

A premium is also not the same as overpaying: sellers may simply charge English clubs more.

## Key findings, long version (was at the top of the notebook)

1. **What drives value:** league, age, playing time and the strength of the player's club. Goals and assists add little once those are known.
2. **Baseline:** a ridge regression on stats alone gets R² = 0.74 on the 2024 validation season, with a typical miss of ×1.7. It is worst for young players and at both ends of the value scale.
3. **Better models:** on the same validation season gradient boosting gets to 0.82 and new inputs about the player's club and matches get it to 0.89. The tuned final model gets 0.90 there and **0.906 on the 2025 test season** (typical miss ×1.34). Tuning adds 0.008, and LightGBM and scikit-learn's boosting are level once both are tuned the same way. Adding past Transfermarkt values gives 0.95, but that model mostly repeats the market.
4. **Where the final model is still wrong:** it is weakest for players aged 21 or under and players with few minutes (typical miss about ×1.5), and it still overvalues the cheapest players and undervalues the most expensive ones.
5. **Position encoding:** we tried nine encodings and it barely matters. R² moves by about 0.002 at most for boosting.
6. **Hidden gems:** players the final model rates above their value do grow faster the next season (about 14%, or 9% if players who leave the data lost half their value), but just picking the youngest players does better, so the gap is a lead for scouts and not a strategy.

## Column notes (was 'How to read the table' in section 2)

* One row is one player in one season. `season` is the starting year, so `2023` means 2023/24.
* `market_value_eur` is the player's last Transfermarkt value on or before 30 June at the end of the season, and `log_market_value` is its **log10**. `value_date` is the date of that value.
* Appearances, minutes, goals and the other match totals only count matches played **on or before `value_date`**, so no input comes from after the value we predict. `league` is the league the player's club played in that season.
* `log_value_growth` = log10(next season's value / this season's value), so 0.3 is roughly ×2. It is only ever a target, never an input, and it is missing for 2025 because that future has not happened yet.
