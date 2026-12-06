# Scout Lab

Scout Lab is the website for the project. It shows every 2025/26 player's value from the final model (section 11 of `cs1090a_ms4_main_group77.ipynb`), the hidden-gem flags and the Best XI on a budget.

- The site never runs a model. It only shows the numbers that `scripts/export_data.py` writes into `static/json`, so it needs no server and no Python once it is deployed.
- The market page plots every player's model value against their Transfermarkt value. Players above the line are undervalued by the model's reading, and the top and bottom 10% by gap are colored.
- Each player card shows the 80% value range from the final model (section 15 of the main notebook), a breakdown of the estimate by input group, the season-by-season history and cheaper players with a similar profile.
- The Best XI page solves the 4-3-3 from notebook 08 for every budget on the slider, with at most two players per club.

## How to read the colors

- A chalk ring is always the Transfermarkt value.
- A green dot or bar means the model sees more value than the market, or that an input pushes the estimate up.
- An orange dot or bar means the opposite, and gray players sit between the two flagged groups.
- The green and orange pair passes color-blind checks on the dark background.

## Run it locally

```sh
cd scout-lab
npm install
npm run dev
```

## Update the data

Run the export from the repository root with the project environment, once the Kaggle data is in `data/` as the main README explains.

```sh
.venv/Scripts/python scout-lab/scripts/export_data.py
```

- The first run takes about ten minutes on a laptop CPU, and later runs reuse the predictions stored in `extensions/cache`.
- To match the notebooks exactly, set the `PLAYER_SEASONS` environment variable to a copy of the committed `clean/player_seasons.parquet`, as the extensions README explains.
- Commit the three files in `static/json` after an export, because the hosted site builds from them.

## Deploy

`npm run build` writes a plain static site into `build`, which any static host can serve.

- **Vercel.** Import the repository, set the root directory to `scout-lab` and the output directory to `build`.
- **Netlify.** Set the base directory to `scout-lab`, the build command to `npm run build` and the publish directory to `build`.
- **GitHub Pages.** Build with `BASE_PATH=/cs1090a-final-project npm run build` so that links work under the repository path, then publish the `build` folder.
