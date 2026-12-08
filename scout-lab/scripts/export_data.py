"""Build the data files that the Scout Lab site shows.

The site never runs a model. This script runs the final model of
cs1090a_ms4_main_group77.ipynb (section 11) once and writes small JSON files into
static/json, which the site reads in the browser. The estimates, the value ranges
and the season-by-season history all come from that one model.

Every season since 2014/15 gets its own files, so the site can step back in time.
Each past season is estimated by a model trained only on the seasons before it, and
carries each player's value one year later, so the site can show how the model's
calls played out.

Run it from the repository root with the project environment, once the Kaggle data
is in data/ as the main README explains:

    python scout-lab/scripts/export_data.py

The first run takes about twenty minutes on a laptop CPU, mostly for the season-by-season
models. Later runs reuse the results stored in extensions/cache and take a few seconds.
"""
from pathlib import Path
import hashlib
import json
import re
import sys
import time

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.spatial.distance import cdist

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP.parent / "extensions"))
import common as c  # noqa: E402

OUT = APP / "static" / "json"
SCRIPTS = Path(__file__).resolve().parent
COUNTRY_CODES = json.loads((SCRIPTS / "country_codes.json").read_text(encoding="utf-8"))
COUNTRY_CODES["Namibia"] = "na"
PROFILE_NATIONALITIES = json.loads((SCRIPTS / "player_nationalities.json").read_text(encoding="utf-8"))
PLAYER_IMAGES = SCRIPTS / "player_images.json"
PHOTO_BASE = "https://img.a.transfermarkt.technology/portrait/header/"
SEASON = 2025
FIRST_HISTORY = 2014
SEASONS = list(range(FIRST_HISTORY, SEASON + 1))
KEYS = ["player_id", "season"]
ALL = c.ALL_INPUTS
X = ALL + c.CAT

# Input groups for the breakdown of each estimate, in the order the site lists them
THEMES = {
    "League": ["league", "league_step"],
    "Club": ["club_level_prev", "club_top_prev", "table_rank", "win_rate", "goal_diff_per_game",
             "club_europe_games"],
    "Age": ["age"],
    "Minutes": ["n_apps", "minutes_played", "league_apps", "league_minutes", "minutes_per_app", "starts",
                "start_share", "unused_share", "team_minutes_share", "prev_minutes", "n_clubs"],
    "Goals": ["goals", "assists", "league_goals", "league_assists", "goals_per90", "assists_per90",
              "prev_goals"],
    "Europe": ["intl_apps", "intl_minutes", "played_europe", "first_europe"],
    "Position": ["position", "sub_position", "foot", "height_in_cm"],
    "Other": ["season", "yellow_cards", "red_cards", "captain_share", "injury_exits", "games_missed_injury",
              "new_league", "new_club"],
}
assert sorted(sum(THEMES.values(), [])) == sorted(X)

SUB = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB",
       "Defensive Midfield": "DM", "Central Midfield": "CM", "Attacking Midfield": "AM",
       "Left Midfield": "LM", "Right Midfield": "RM", "Left Winger": "LW", "Right Winger": "RW",
       "Centre-Forward": "CF", "Second Striker": "SS"}
POS = {"Goalkeeper": "GK", "Defender": "DEF", "Midfield": "MID", "Attack": "FWD"}

# The 4-3-3 from notebook 08
SLOT = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB",
        "Defensive Midfield": "MID", "Central Midfield": "MID", "Attacking Midfield": "MID",
        "Left Midfield": "MID", "Right Midfield": "MID", "Left Winger": "W", "Right Winger": "W",
        "Centre-Forward": "ST", "Second Striker": "ST"}
FORMATION = {"GK": 1, "CB": 2, "LB": 1, "RB": 1, "MID": 3, "W": 2, "ST": 1}
XI_MIN_MINUTES = 1500
XI_BUDGETS = [5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000]
YOUNG = 23


def thousands(log_value):
    """A log10 euro value as whole thousands of euros."""
    return np.rint(10 ** (np.asarray(log_value, dtype=float) - 3)).astype(int)


def label(season):
    """2025 as 2025/26."""
    return f"{season}/{(season + 1) % 100:02d}"


def fingerprint(frame, cols, *settings):
    """A short name for the given values and settings, so stored results are never reused for other data."""
    digest = hashlib.md5(pd.util.hash_pandas_object(frame[cols], index=False).values.tobytes())
    digest.update(repr((cols, settings)).encode())
    return digest.hexdigest()[:12]


def nationalities(value):
    """A deduplicated citizenship list; allow future sources to supply several values."""
    if isinstance(value, (list, tuple, set, np.ndarray)):
        values = value
    elif pd.isna(value):
        values = ["Unknown"]
    else:
        values = re.split(r"\s*(?:/|;|\|)\s*", str(value))
    return list(dict.fromkeys(v.strip() for v in values if str(v).strip()))


def photo_addresses(player_ids):
    """Portrait addresses by player id, from the list stored next to this script.

    The list first held the 2025/26 players only. When the raw Kaggle players table is in data/,
    the players of earlier seasons are added to it, so that every season shows faces.
    """
    images = json.loads(PLAYER_IMAGES.read_text(encoding="utf-8"))
    raw = c.DATA / "players.csv"
    if raw.exists():
        table = pd.read_csv(raw, usecols=["player_id", "image_url"]).dropna()
        table = table[table.player_id.isin(player_ids) & ~table.image_url.str.contains("/default.", regex=False)]
        new = {str(int(pid)): url for pid, url in zip(table.player_id, table.image_url) if str(int(pid)) not in images}
        if new:
            images.update(new)
            PLAYER_IMAGES.write_text(json.dumps(images, separators=(",", ":"), sort_keys=True), encoding="utf-8")
            print(f"{len(new):,} portraits added to {PLAYER_IMAGES.name}", flush=True)
    return images


def photo_code(player_id, address):
    """A short form of a portrait address, which the site expands again.

    Nearly every address is the shared folder, the player id, a number and .jpg. Only the number is
    kept for those. The standard silhouette becomes an empty string, and anything else is kept whole.
    """
    if not address or not address.startswith(PHOTO_BASE):
        return address or ""
    name = address[len(PHOTO_BASE):].removesuffix("?lm=1")
    if name == "default.jpg":
        return ""
    match = re.fullmatch(rf"{player_id}-(\d+)\.jpg", name)
    return match.group(1) if match else name


def value_ranges(lg, hist):
    """80% ranges for 2025 from the final model's quantile models, built as in section 15 of the main notebook."""
    d = lg[KEYS + [c.TARGET]].merge(hist, on=KEYS).merge(c.lightgbm_quantiles(lg, ALL), on=KEYS)
    return c.value_ranges(d, SEASON)[KEYS + ["lo", "hi"]]


def theme_breakdown(model, frame):
    """Each estimate split into one additive part per theme, on the log10 scale."""
    contrib = model.predict(frame[X], pred_contrib=True)
    parts = pd.DataFrame(contrib[:, :-1], columns=X, index=frame.index)
    themes = pd.DataFrame({name: parts[cols].sum(axis=1) for name, cols in THEMES.items()})
    return float(contrib[0, -1]), themes


def model_outputs(lg):
    """The final model's estimate for every player and season since FIRST_HISTORY, split by theme.

    The table has one row per player and season with the estimate, the average the breakdown starts
    from and one part per theme. Each season comes from a model trained only on earlier seasons, with
    the final model's settings and number of trees, as in c.lightgbm_rolling. The 2025 rows also carry
    the 80% value range. Everything is stored in extensions/cache, because the fits take minutes.
    """
    import lightgbm as lgb

    key = fingerprint(lg, KEYS + [c.TARGET] + X, sorted(c.LGB_PARAMS.items()), c.MAX_TREES, SEASONS,
                      sorted(THEMES.items()))
    path = c.CACHE / f"scoutlab_models_{key}.parquet"
    if path.exists():
        return pd.read_parquet(path)

    preds, models = c.lightgbm_fit(lg, ALL)
    trees = models[f"Test {SEASON}"].n_estimators
    print(f"final model fitted with {trees} trees", flush=True)
    hist = c.lightgbm_rolling(lg, ALL, "final", preds, trees, first=FIRST_HISTORY).rename(columns={"pred": "est"})
    print("season-by-season estimates done", flush=True)

    # The breakdown needs each season's model, so the earlier seasons are fitted once more
    fitted = {int(lg.loc[test(lg), "season"].iloc[0]): models[split] for split, (train, test) in c.SPLITS.items()}
    parts = []
    for season in SEASONS:
        model = fitted.get(season)
        if model is None:
            train = lg.season < season
            model = lgb.LGBMRegressor(**c.LGB_PARAMS, n_estimators=trees).fit(lg.loc[train, X], lg.loc[train, c.TARGET])
        frame = lg[lg.season == season]
        base, themes = theme_breakdown(model, frame)
        part = pd.concat([frame[KEYS], themes], axis=1).assign(base=base).merge(hist, on=KEYS, validate="one_to_one")
        # The parts must add up to the estimate the site shows for that season
        drift = (part.base + part[list(THEMES)].sum(axis=1) - part.est).abs().max()
        assert len(part) == len(frame) and drift < 1e-6, f"the {season} breakdown misses the estimates by up to {drift}"
        parts.append(part)
        print(f"breakdown for {label(season)} done", flush=True)
    out = pd.concat(parts, ignore_index=True)
    assert len(out) == len(hist) == int((lg.season >= FIRST_HISTORY).sum())

    out = out.merge(value_ranges(lg, hist), on=KEYS, how="left")
    c.CACHE.mkdir(exist_ok=True)
    out.to_parquet(path, index=False)
    return out


def similar_for_less(p, k=5):
    """For each player, up to k players in the same slot who play alike, cost less and rate as high.

    Candidates cost at most 80% of the player's value and played at least 900 minutes. The model
    rates them at least 80% as high as the lower of the player's value and estimate, so an
    underpriced player is compared with their price. The closest profiles on estimate, age,
    minutes, goal and assist rates and height come first, with the estimate counting double.
    """
    minutes = p.minutes_played.clip(lower=450)
    profile = pd.DataFrame({
        "est": p.est, "age": p.age, "minutes": p.minutes_played,
        "g90": 90 * p.goals / minutes, "a90": 90 * p.assists / minutes,
        "height": p.height_in_cm.fillna(p.height_in_cm.median())})
    weights = np.array([2.0, 1.0, 1.0, 1.0, 1.0, 0.5])
    z = ((profile - profile.mean()) / profile.std()).values * weights
    out = {}
    for _, g in p.groupby("slot"):
        idx = g.index.values
        zz = z[p.index.get_indexer(idx)]
        mv, est, mins = g[c.TARGET].values, g.est.values, g.minutes_played.values
        bar = np.minimum(mv, est)
        dist = cdist(zz, zz)
        ok = ((mv[None, :] <= mv[:, None] + np.log10(0.8)) & (est[None, :] >= bar[:, None] + np.log10(0.8))
              & (mins[None, :] >= 900))
        dist = np.where(ok, dist, np.inf)
        for row, pid in enumerate(g.player_id.values):
            order = np.argsort(dist[row])[:k]
            out[int(pid)] = [int(g.player_id.values[j]) for j in order if np.isfinite(dist[row, j])]
    return out


def best_xi(pool, budget):
    """The 4-3-3 with the highest total estimate whose total value fits the budget, as in notebook 08."""
    rows = [(pool.slot == slot).astype(float).values for slot in FORMATION]
    lower, upper = list(FORMATION.values()), list(FORMATION.values())
    rows.append(pool.market_value_eur.values.astype(float))
    lower.append(0)
    upper.append(budget)
    clubs = pd.get_dummies(pool.club_id).T.values.astype(float)
    matrix = np.vstack(rows + [clubs])
    lower += [0] * len(clubs)
    upper += [2] * len(clubs)
    res = milp(-(10 ** pool.est.values), constraints=LinearConstraint(matrix, lower, upper),
               integrality=np.ones(len(pool)), bounds=Bounds(0, 1))
    return pool[res.x > 0.5] if res.success else None


def season_xi(now):
    """The best XI of one season for each budget, for every player and for players aged 23 or under."""
    pool = now[(now.minutes_played >= XI_MIN_MINUTES) & now.slot.notna()].reset_index(drop=True)
    key = fingerprint(pool, ["player_id", "club_id", "market_value_eur", "est", "slot", "age"], XI_BUDGETS, YOUNG,
                      sorted(FORMATION.items()))
    path = c.CACHE / f"scoutlab_xi_{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    xi = {"budgets": [], "all": [], "young": []}
    top_cost = best_xi(pool, 1e12).market_value_eur.sum() / 1e6
    for budget in XI_BUDGETS:
        if budget > top_cost * 1.25:
            break
        picks = {name: best_xi(p, budget * 1e6) for name, p in [("all", pool), ("young", pool[pool.age <= YOUNG])]}
        xi["budgets"].append(budget)
        for name, team in picks.items():
            xi[name].append([] if team is None else team.player_id.astype(int).tolist())
    xi["top"] = round(float(top_cost))
    c.CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(xi), encoding="utf-8")
    return xi


def season_files(now, images):
    """The three files of one season, as the site reads them.

    players holds one list per column, in the same player order. details holds the theme parts in
    thousandths of a log10 step and the similar players as positions in that order.
    """
    season = int(now.season.iloc[0])
    now = now.reset_index(drop=True)
    now["gap"] = now.est - now[c.TARGET]
    now["flag"] = np.where(c.top_share(now.gap), 1, np.where(now.gap <= now.gap.quantile(0.1), -1, 0))
    now["slot"] = now.sub_position.astype(str).map(SLOT)

    leagues = sorted(now.league.astype(str).map(c.short_league).unique())
    clubs = sorted(now.club_name.astype(str).unique())
    citizens = [PROFILE_NATIONALITIES.get(str(int(pid)), nationalities(value))
                for pid, value in zip(now.player_id, now.country_of_citizenship)]
    nations = sorted({name for names in citizens for name in names})
    nation_at = {name: i for i, name in enumerate(nations)}
    players = {
        "id": now.player_id.astype(int).tolist(),
        "name": now.name.tolist(),
        "club": now.club_name.astype(str).map({n: i for i, n in enumerate(clubs)}).tolist(),
        "clubId": now.club_id.astype(int).tolist(),
        "photo": [photo_code(int(pid), images.get(str(int(pid)), "")) for pid in now.player_id],
        "league": now.league.astype(str).map(c.short_league).map({n: i for i, n in enumerate(leagues)}).tolist(),
        "nat": [[nation_at[name] for name in names] for names in citizens],
        "pos": now.position.astype(str).map(POS).fillna("").tolist(),
        "sub": now.sub_position.astype(str).map(SUB).fillna("").tolist(),
        "age": now.age.round(1).tolist(),
        "mv": thousands(now[c.TARGET]).tolist(),
        "est": thousands(now.est).tolist(),
        # The value one year later, or 0 when the player had none by the next 30 June
        "next": np.rint(now.next_market_value_eur.fillna(0) / 1e3).astype(int).tolist(),
        "min": now.minutes_played.astype(int).tolist(),
        "g": now.goals.astype(int).tolist(),
        "a": now.assists.astype(int).tolist(),
        "flag": now.flag.astype(int).tolist(),
    }
    if now.lo.notna().all():
        # The range comes from separate quantile models, so stretch it in the rare case it misses the point estimate
        players["lo"] = thousands(np.minimum(now.lo, now.est)).tolist()
        players["hi"] = thousands(np.maximum(now.hi, now.est)).tolist()

    at = {int(pid): i for i, pid in enumerate(now.player_id)}
    similar = similar_for_less(now.dropna(subset=["slot"]))
    details = {
        "r": np.rint(now[list(THEMES)].values * 1000).astype(int).tolist(),
        "s": [[at[other] for other in similar.get(int(pid), [])] for pid in now.player_id],
    }
    meta = {"season": season, "label": label(season), "latest": SEASON, "seasons": SEASONS, "leagues": leagues,
            "clubs": clubs, "nations": nations, "natCodes": [COUNTRY_CODES.get(name, "un") for name in nations],
            "photos": PHOTO_BASE, "themes": list(THEMES), "base": round(float(now.base.iloc[0]), 4), "young": YOUNG}
    return {"players": {"meta": meta, **players}, "details": details, "xi": season_xi(now)}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return path.stat().st_size / 1e3


def main():
    start = time.time()
    df = c.load_with_all_inputs()
    lg = c.lightgbm_frame(df)
    table = lg[lg.season >= FIRST_HISTORY].merge(model_outputs(lg), on=KEYS, how="left", validate="one_to_one")
    assert table.est.notna().all()
    images = photo_addresses(set(table.player_id))

    # One folder per past season, and the latest season at the top, where the site starts
    sizes = {}
    for season in SEASONS:
        now = table[table.season == season]
        folder = OUT if season == SEASON else OUT / str(season)
        files = season_files(now, images)
        sizes[season] = sum(write(folder / f"{name}.json", obj) for name, obj in files.items())
        known = now.dropna(subset=["log_value_growth"])
        under = known.est >= known[c.TARGET]
        line = f"{label(season)}: {len(now):,} players, typical miss ×{10 ** (now.est - now[c.TARGET]).abs().median():.2f}"
        if len(known):
            line += (f", a year later undervalued {10 ** known.log_value_growth[under].mean() - 1:+.0%}"
                     f" and overvalued {10 ** known.log_value_growth[~under].mean() - 1:+.0%}")
        print(f"{line}, top XI costs {files['xi']['top']:,}m, {sizes[season]:,.0f} kB", flush=True)

    # Every player's value and estimate by season, shared by all seasons
    history = {int(pid): [[int(s), int(m), int(e)] for s, m, e in zip(g.season, thousands(g[c.TARGET]), thousands(g.est))]
               for pid, g in table.sort_values(KEYS).groupby("player_id")}
    total = sum(sizes.values()) + write(OUT / "history.json", history)

    now = table[table.season == SEASON]
    inside = ((now[c.TARGET] >= np.minimum(now.lo, now.est)) & (now[c.TARGET] <= np.maximum(now.hi, now.est))).mean()
    print(f"{len(SEASONS)} seasons, {total / 1e3:,.1f} MB, {inside:.0%} of {label(SEASON)} values inside their range, "
          f"{time.time() - start:,.0f} s")


if __name__ == "__main__":
    main()
