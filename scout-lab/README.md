# Scout Lab

Scout Lab is the website for the project. It shows every 2025/26 player's value from the final model (section 11 of `cs1090a_ms4_main_group77.ipynb`), the hidden-gem flags and the Best XI on a budget.

- The site never runs a model. It only shows the numbers that `scripts/export_data.py` writes into `static/json`, so it needs no server and no Python once it is deployed.
- The market page plots every player's model value against their Transfermarkt value. Players above the line are undervalued by the model's reading, and the top and bottom 10% by gap are colored.
- Each player card shows the 80% value range from the final model (section 15 of the main notebook), a breakdown of the estimate by input group, the season-by-season history and cheaper players with a similar profile.
- The Best XI page solves the 4-3-3 from notebook 08 for every budget on the slider, with at most two players per club.
- The season control beside the name steps back through every season since 2014/15. Each past season is estimated by a model trained only on the seasons before it, so the site shows what the model would have said at the time.
- A past season also carries each player's Transfermarkt value one year later. The figures above the chart give the average change in value of the players the model rated above and below their value, and the chart can plot the later value in place of the model value.
- No player is chosen when the site opens. Until one is picked, the panel beside the chart compares the model with the market by league and by position, and a press on a row filters the page to that group.
- On a laptop the market page fits the window without scrolling, and the player card shows the breakdown, the history and the similar players one at a time. On a phone the card opens over the page.

## How to read the colors

- A chalk ring is always the Transfermarkt value.
- A filled chalk dot is the Transfermarkt value one year later, which only past seasons have.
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

- The first run takes about twenty minutes on a laptop CPU, and later runs reuse the results stored in `extensions/cache` and take a few seconds.
- To match the notebooks exactly, set the `PLAYER_SEASONS` environment variable to a copy of the committed `clean/player_seasons.parquet`, as the extensions README explains.
- The export writes the newest season at the top of `static/json`, one folder for each earlier season and `history.json` with every player's seasons.
- Commit everything in `static/json` after an export, because the hosted site builds from it.
- When the raw Kaggle players table is in `data/`, the export also adds the portraits of earlier seasons' players to `scripts/player_images.json`, which should be committed with the rest.

## Deploy

`npm run build` writes a plain static site into `build`, which any static host can serve.

- **Vercel.** Import the repository, set the root directory to `scout-lab` and the output directory to `build`.
- **Netlify.** Set the base directory to `scout-lab`, the build command to `npm run build` and the publish directory to `build`.
- **GitHub Pages.** Build with `BASE_PATH=/cs1090a-final-project npm run build` so that links work under the repository path, then publish the `build` folder.
