# cs1090a-final-project

Predicting soccer player market values from Transfermarkt data. CS1090A final project, Canvas group 77.

## Project snapshot

The modeling table contains 83,899 player-seasons from 14 consistently covered European leagues (2012/13–2025/26). The target is the log10 Transfermarkt value at season end, and every match total stops at the date of that value. Models use a chronological split: train through 2023, validate on 2024, and test on 2025. Settings are tuned inside training, on 2023.

The final model is a tuned LightGBM on 43 stats-only inputs. It reaches R² = 0.906 on the untouched 2025 season, with a typical prediction error of about ×1.34. The Milestone 3 boosting model gets 0.83 and the ridge baseline 0.76 on the same season.

## How to run the main notebook

1. Use Python 3.11 or newer and install the packages: `pip install -r requirements.txt`. No GPU is needed.
2. Open `cs1090a_ms4_main_group77.ipynb` from this folder, restart the kernel and run all cells.

The notebook needs no download. The raw data is too large to include, so the tables built from it are stored in `clean/`, and the results of the slow steps (three random searches and the season-by-season predictions) are stored in `extensions/cache`. The top of the notebook lists each stored file and the code that creates it.

To rebuild everything from the raw data, download `archive.zip` from [Kaggle](https://www.kaggle.com/datasets/davidcariboo/player-scores), unzip it into `data/`, run `milestone2_data.ipynb` and then the main notebook. Kaggle updates the dataset weekly, so a new download gives slightly different numbers.

## Files

| File | What it does |
|---|---|
| `cs1090a_ms4_main_group77.ipynb` | **The main notebook.** EDA, baseline, tuned final model, error analysis, SHAP values, value ranges, hidden-gem and Best XI backtests |
| `milestone2_data.ipynb` | The data-preparation notebook. Loads and cleans the raw Kaggle tables and builds `clean/player_seasons.parquet` (one row per player per season) |
| `extensions/common.py` | Helpers the main notebook imports: input building, model wrappers, the random searches, backtests and chart style |
| `requirements.txt` | The packages, with the versions the saved outputs were produced with |
| `clean/` | The cleaned table and the tables built from the raw files |
| `extensions/cache/` | Stored results of the slow steps, rebuilt on demand if missing |

The repository also holds material that is not part of the course submission zip:

| File | What it does |
|---|---|
| `extensions/*/` | Ten earlier working notebooks that the main notebook condenses (see the note at the top of `extensions/README.md`) |
| `scout-lab/` | **Scout Lab**, a static site that shows the final model's estimates, value ranges, hidden gems and budget XIs, and `scripts/export_data.py`, which writes its data |
| `make_submission_zip.py` | Builds `cs1090a_ms4_group77.zip` from the files in the first table |

### Modeling guardrails

- Treat predictions as **Transfermarkt-style estimates**, not actual transfer fees.
- Use only information available on or before the date of the value being predicted; current club and player snapshot fields can leak future information, and so can matches played after the valuation date.
- Treat hidden-gem rankings as scouting leads, not recommendations: the flagged players grow about 14% faster than average over the next season, but simply picking the youngest players does better.
- Injury logs are a promising extension: the models already see matches missed after an in-match injury, but time-stamped injury type, days missed and recurrence could do more. Any source should be checked for uneven coverage, and only information known by the prediction date should be used.
