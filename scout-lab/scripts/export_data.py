"""Build the data files that the Scout Lab site shows.

The site never runs a model. This script runs the final model from
extensions/2_models/03_final_model.ipynb once and writes small JSON files into
static/json, which the site reads in the browser.

Run it from the repository root with the project environment, once the Kaggle data
is in data/ as the main README explains:

    python scout-lab/scripts/export_data.py

The first run takes about ten minutes on a laptop CPU, mostly for the season-by-season
history. Later runs reuse the predictions stored in extensions/cache.
"""
from pathlib import Path
import json
import re
import sys

import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.spatial.distance import cdist

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP.parent / "extensions"))
import common as c  # noqa: E402

OUT = APP / "static" / "json"
COUNTRY_CODES = json.loads((Path(__file__).with_name("country_codes.json")).read_text(encoding="utf-8"))
COUNTRY_CODES["Namibia"] = "na"
PROFILE_NATIONALITIES = json.loads(
    (Path(__file__).with_name("player_nationalities.json")).read_text(encoding="utf-8")
)
PLAYER_IMAGES = json.loads(
    (Path(__file__).with_name("player_images.json")).read_text(encoding="utf-8")
)
SEASON = 2025
FIRST_HISTORY = 2014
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


def nationalities(value):
    """A deduplicated citizenship list; allow future sources to supply several values."""
    if isinstance(value, (list, tuple, set, np.ndarray)):
        values = value
    elif pd.isna(value):
        values = ["Unknown"]
    else:
        values = re.split(r"\s*(?:/|;|\|)\s*", str(value))
    return list(dict.fromkeys(v.strip() for v in values if str(v).strip()))


def history_predictions(lg, preds, trees):
    """The final model's estimate for every season, each from a model trained only on earlier seasons."""
    path = c.CACHE / f"scoutlab_history_{c._cache_key(lg, ALL, c.CAT, ('lightgbm', trees, FIRST_HISTORY))}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    parts = []
    for season in range(FIRST_HISTORY, SEASON - 1):
        train, rows = lg.season < season, lg.season == season
        model = lgb.LGBMRegressor(**c.LGB_PARAMS, n_estimators=trees).fit(lg.loc[train, X], lg.loc[train, c.TARGET])
        parts.append(lg.loc[rows, KEYS].assign(est=model.predict(lg.loc[rows, X])))
        print(f"history {season} done", flush=True)
    for split, season in [("Validation 2024", SEASON - 1), ("Test 2025", SEASON)]:
        parts.append(lg.loc[lg.season == season, KEYS].assign(est=preds[split]))
    out = pd.concat(parts, ignore_index=True)
    c.CACHE.mkdir(exist_ok=True)
    out.to_parquet(path, index=False)
    return out


def value_ranges(df):
    """80% ranges for 2025, built exactly as in notebook 03."""
    low = c.rolling_predictions(df, ALL, c.CAT, name="all_inputs_q10", first=SEASON - 1, make=c.make_hgb_q10)
    high = c.rolling_predictions(df, ALL, c.CAT, name="all_inputs_q90", first=SEASON - 1, make=c.make_hgb_q90)
    q = (low.rename(columns={"pred": "q10"}).merge(high.rename(columns={"pred": "q90"}), on=KEYS)
         .merge(df[KEYS + [c.TARGET]], on=KEYS))
    last, now = q[q.season == SEASON - 1], q[q.season == SEASON]
    errors = np.maximum(last.q10 - last[c.TARGET], last[c.TARGET] - last.q90)
    n = len(errors)
    fix = np.quantile(errors, min(1.0, np.ceil((n + 1) * 0.8) / n))
    return now.assign(lo=now.q10 - fix, hi=now.q90 + fix)[KEYS + ["lo", "hi"]]


def theme_breakdown(model, frame):
    """Each estimate split into one additive part per theme, on the log10 scale."""
    contrib = model.predict(frame[X], pred_contrib=True)
    parts = pd.DataFrame(contrib[:, :-1], columns=X, index=frame.index)
    themes = pd.DataFrame({name: parts[cols].sum(axis=1) for name, cols in THEMES.items()})
    return float(contrib[0, -1]), themes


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


def main():
    df = c.load_with_all_inputs()
    lg = c.lightgbm_frame(df)
    preds, models = c.lightgbm_fit(lg, ALL)
    model = models["Test 2025"]
    print(f"final model fitted with {model.n_estimators} trees", flush=True)

    now = lg[lg.season == SEASON].copy()
    now["est"] = preds["Test 2025"]
    now = now.merge(value_ranges(df), on=KEYS, how="left")
    # The range comes from quantile models, so stretch it in the rare case it misses the point estimate
    now["lo"] = np.minimum(now.lo, now.est)
    now["hi"] = np.maximum(now.hi, now.est)
    base, themes = theme_breakdown(model, now)
    assert np.allclose(base + themes.sum(axis=1), now.est, atol=1e-6)

    now["gap"] = now.est - now[c.TARGET]
    now["flag"] = np.where(c.top_share(now.gap), 1, np.where(now.gap <= now.gap.quantile(0.1), -1, 0))
    now["slot"] = now.sub_position.astype(str).map(SLOT)
    now = now.reset_index(drop=True)

    leagues = sorted(now.league.astype(str).map(c.short_league).unique())
    clubs = sorted(now.club_name.astype(str).unique())
    nations = [PROFILE_NATIONALITIES.get(str(int(pid)), nationalities(value))
               for pid, value in zip(now.player_id, now.country_of_citizenship)]
    players = {
        "id": now.player_id.astype(int).tolist(),
        "name": now.name.tolist(),
        "club": now.club_name.astype(str).map({n: i for i, n in enumerate(clubs)}).tolist(),
        "clubId": now.club_id.astype(int).tolist(),
        "photo": [PLAYER_IMAGES.get(str(int(pid)), "") for pid in now.player_id],
        "league": now.league.astype(str).map(c.short_league).map({n: i for i, n in enumerate(leagues)}).tolist(),
        "nat": nations,
        "natCode": [[COUNTRY_CODES.get(name, "un") for name in names] for names in nations],
        "pos": now.position.astype(str).map(POS).fillna("").tolist(),
        "sub": now.sub_position.astype(str).map(SUB).fillna("").tolist(),
        "age": now.age.round(1).tolist(),
        "mv": thousands(now[c.TARGET]).tolist(),
        "est": thousands(now.est).tolist(),
        "lo": thousands(now.lo).tolist(),
        "hi": thousands(now.hi).tolist(),
        "min": now.minutes_played.astype(int).tolist(),
        "g": now.goals.astype(int).tolist(),
        "a": now.assists.astype(int).tolist(),
        "flag": now.flag.astype(int).tolist(),
    }

    # Season-by-season history of every 2025 player
    hist = history_predictions(lg, preds, model.n_estimators)
    hist = hist[hist.player_id.isin(now.player_id)].merge(df[KEYS + [c.TARGET]], on=KEYS).sort_values(KEYS)
    history = {int(pid): [[int(s), int(m), int(e)] for s, m, e in
                          zip(g.season, thousands(g[c.TARGET]), thousands(g.est))]
               for pid, g in hist.groupby("player_id")}
    similar = similar_for_less(now.dropna(subset=["slot"]))
    details = {int(pid): {"r": [round(float(v), 4) for v in themes.iloc[i].values],
                          "h": history.get(int(pid), []), "s": similar.get(int(pid), [])}
               for i, pid in enumerate(now.player_id)}

    # Best XI for each budget, for every player and for players aged 23 or under
    xi = {"budgets": [], "all": [], "young": []}
    pool = now[(now.minutes_played >= XI_MIN_MINUTES) & now.slot.notna()].reset_index(drop=True)
    top_cost = best_xi(pool, 1e12).market_value_eur.sum() / 1e6
    for budget in XI_BUDGETS:
        if budget > top_cost * 1.25:
            break
        picks = {name: best_xi(p, budget * 1e6) for name, p in [("all", pool), ("young", pool[pool.age <= YOUNG])]}
        xi["budgets"].append(budget)
        for name, team in picks.items():
            xi[name].append([] if team is None else team.player_id.astype(int).tolist())
        print(f"XI for {budget}m done", flush=True)

    meta = {"season": SEASON, "label": f"{SEASON}/{(SEASON + 1) % 100:02d}", "leagues": leagues, "clubs": clubs,
            "themes": list(THEMES), "base": round(base, 4), "young": YOUNG}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in [("players", {"meta": meta, **players}), ("details", details), ("xi", xi)]:
        path = OUT / f"{name}.json"
        path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size / 1e3:,.0f} kB")

    inside = ((now[c.TARGET] >= now.lo) & (now[c.TARGET] <= now.hi)).mean()
    print(f"{len(now):,} players, {inside:.0%} of values inside their range, top XI costs {top_cost:,.0f}m")


if __name__ == "__main__":
    main()
