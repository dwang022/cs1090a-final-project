"""Shared helpers for the main notebook, cs1090a_ms4_main_group77.ipynb, and the extension notebooks.

The main notebook imports this module as c. It holds the code that builds the model inputs from
the raw Kaggle tables, the model wrappers, the random searches, the backtests and the chart style,
so the notebook itself can stay close to the analysis.
"""
from pathlib import Path
import hashlib
import os

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
from scipy.optimize import Bounds, LinearConstraint, milp
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import r2_score
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
CLEAN = ROOT / "clean"  # the cleaned table and the tables built from the raw files
CACHE = HERE / "cache"  # search results and season-by-season predictions, rebuilt on demand
RNG = 109

TARGET = "log_market_value"

# The stats-only inputs of the milestone 3 model, kept identical
NUM = ["age", "height_in_cm", "n_apps", "minutes_played", "goals", "assists",
       "yellow_cards", "red_cards", "league_apps", "league_minutes", "league_goals",
       "league_assists", "intl_apps", "intl_minutes", "goals_per90", "assists_per90",
       "minutes_per_app", "played_europe", "n_clubs", "season", "prev_minutes", "prev_goals"]
CAT = ["league", "position", "sub_position", "foot"]

BIG5 = ["England: premier-league", "Spain: laliga", "Italy: serie-a",
        "Germany: bundesliga", "France: ligue-1"]


# ---------------------------------------------------------------- data

def _seasons_path():
    """Where the cleaned table is. The PLAYER_SEASONS environment variable can point to another copy."""
    return Path(os.environ.get("PLAYER_SEASONS", CLEAN / "player_seasons.parquet"))


def load_seasons():
    """Load the cleaned player-season table from milestone2_data.ipynb."""
    df = pd.read_parquet(_seasons_path())
    df["log_prev_value"] = np.log10(df["prev_market_value_eur"])
    return df


def _stored(name, build):
    """Read a table that is built from the raw Kaggle files from clean/, or build it and store it there.

    The raw files are too large to hand in, so the tables the main notebook needs are stored next
    to the cleaned table and the notebook runs without data/. The file name carries a fingerprint
    of the cleaned table, so a table stored for an older version of it is never read by mistake.
    """
    fingerprint = hashlib.md5(_seasons_path().read_bytes()).hexdigest()[:12]
    path = CLEAN / f"{name}_{fingerprint}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    if not (DATA / "games.csv").exists():
        raise FileNotFoundError(
            f"{path.name} is not in clean/ and the raw Kaggle tables are not in data/. Download "
            "https://www.kaggle.com/datasets/davidcariboo/player-scores and unzip it into data/ to rebuild it.")
    out = build()
    out.to_parquet(path, index=False)
    return out


def short_league(name):
    """Turn a league label such as England premier-league into England."""
    if not isinstance(name, str):
        return name
    return name.split(":")[0]


def club_leagues(df):
    """The league each club played in, season by season, read from its domestic league matches.

    The cleaned table labels its own rows the same way since the fix in milestone2_data.ipynb.
    This function covers every club, including buying clubs that have no row in the table.
    Clubs outside the leagues we cover get no league.
    """
    def build():
        games = pd.read_csv(DATA / "games.csv", usecols=["game_id", "season", "competition_type", "competition_id"])
        cg = pd.read_csv(DATA / "club_games.csv", usecols=["game_id", "club_id"])
        g = cg.merge(games[games.competition_type == "domestic_league"], on="game_id")
        comp = (g.groupby(["club_id", "season"])["competition_id"]
                  .agg(lambda s: s.mode().iat[0]).reset_index())
        names = df.dropna(subset=["league"]).drop_duplicates("domestic_competition_id").set_index(
            "domestic_competition_id")["league"]
        comp["league"] = comp["competition_id"].map(names)
        return comp.dropna(subset=["league"])[["club_id", "season", "league"]].reset_index(drop=True)

    return _stored("club_leagues", build)


def load_transfers():
    """All transfers with a season, a date, a fee and a flag for short loans.

    A loan shows up as two moves, out and back within about a year, where the
    move back carries no fee. Both legs get loan_leg set to True because neither
    is a normal permanent transfer. A move back that carries a fee, such as a
    buy-back or a permanent deal after a loan, is a real transfer and is kept.
    """
    def build():
        t = pd.read_csv(DATA / "transfers.csv", low_memory=False)
        t["date"] = pd.to_datetime(t["transfer_date"], errors="coerce")
        yy = pd.to_numeric(t["transfer_season"].str[:2], errors="coerce")
        t["season"] = np.where(yy > 50, 1900 + yy, 2000 + yy)
        t["fee"] = pd.to_numeric(t["transfer_fee"], errors="coerce")
        t = t.sort_values(["player_id", "date"]).reset_index(drop=True)
        cols = ["from_club_id", "to_club_id", "date"]
        prev = t.groupby("player_id")[cols].shift(1)
        nxt = t.groupby("player_id")[cols].shift(-1)
        no_fee = t["fee"].fillna(0) == 0
        next_no_fee = t.groupby("player_id")["fee"].shift(-1).fillna(0) == 0
        back = ((prev.from_club_id == t.to_club_id) & (prev.to_club_id == t.from_club_id)
                & ((t.date - prev.date).dt.days <= 400) & no_fee)
        out = ((nxt.from_club_id == t.to_club_id) & (nxt.to_club_id == t.from_club_id)
               & ((nxt.date - t.date).dt.days <= 400) & next_no_fee)
        t["loan_leg"] = back | out
        t["window"] = np.where(t.date.dt.month.isin([12, 1, 2, 3]), "winter", "summer")
        return t

    return _stored("transfers", build)


# ---------------------------------------------------------------- extra inputs
# Section 10 of the main notebook describes the match and club inputs and section 13 the past-value
# inputs (extension notebooks 01 and 02 go into more detail). The logic lives here so that every
# notebook builds them the same way in one line.

MATCH = ["starts", "start_share", "unused_share", "captain_share", "injury_exits", "games_missed_injury"]
CONTEXT = ["league_step", "new_league", "new_club", "first_europe"]
TEAM_RESULTS = ["table_rank", "win_rate", "goal_diff_per_game", "club_europe_games", "team_minutes_share"]
TEAM_SQUAD = ["club_level_prev", "club_top_prev"]
TEAM = TEAM_RESULTS + TEAM_SQUAD
ALL_INPUTS = NUM + TEAM + MATCH + CONTEXT  # every stats-only input, the 43 inputs of the final model

# Past-value inputs, used only by the model with past values (section 13 of the main notebook)
HISTORY = ["log_last_known", "log_peak_prev", "n_vals_prev", "years_valued", "prev_staleness",
           "log_value_18m", "log_value_2ago", "trend_6m", "trend_12m", "below_peak"]
FEES = ["moves_this_season", "log_fee_this_season", "log_last_fee", "years_since_fee"]
FORM = ["late_minutes", "late_goals", "late_assists", "late_apps", "late_share", "late_goal_involvements_per90"]
IN_SEASON = ["log_mid_value", "mid_days_before", "since_mid_minutes", "since_mid_goals", "since_mid_apps"]


def valuation_dates(df):
    """Each player-season's valuation date, the cutoff for every match-based input."""
    out = df[["player_id", "season", "value_date"]].copy()
    out["value_date"] = pd.to_datetime(out["value_date"]).astype("datetime64[ns]")
    return out


def club_match_dates():
    """Date and season of every club match. National-team matches are left out."""
    games = pd.read_csv(DATA / "games.csv", usecols=["game_id", "season", "date", "competition_type", "competition_id"])
    games["date"] = pd.to_datetime(games["date"]).astype("datetime64[ns]")
    return games[games.competition_type != "national_team_competition"]


def add_match_inputs(df):
    """Starts, captaincy and injury inputs, as described in notebook 01.

    Only club matches played on or before the player's valuation date count.
    """
    games = club_match_dates()
    cutoff = valuation_dates(df)
    apps = pd.read_csv(DATA / "appearances.csv", usecols=["game_id", "player_id", "minutes_played"])
    apps = apps.merge(games[["game_id", "date"]], on="game_id")
    lineups = pd.read_csv(DATA / "game_lineups.csv", usecols=["game_id", "player_id", "type", "team_captain"])
    lu = lineups.merge(games[["game_id", "season", "date"]], on="game_id").merge(cutoff, on=["player_id", "season"])
    lu = lu[lu.date <= lu.value_date]
    played = apps.loc[apps.minutes_played > 0, ["game_id", "player_id"]].drop_duplicates().assign(played=1)
    lu = lu.merge(played, on=["game_id", "player_id"], how="left").fillna({"played": 0})
    lu["start"] = (lu["type"] == "starting_lineup").astype(int)
    lu["unused"] = ((lu["type"] == "substitutes") & (lu["played"] == 0)).astype(int)
    lu["captain"] = pd.to_numeric(lu["team_captain"], errors="coerce").fillna(0).astype(int)
    squad = lu.groupby(["player_id", "season"]).agg(
        squad_games=("game_id", "size"), starts=("start", "sum"),
        unused=("unused", "sum"), captain_games=("captain", "sum")).reset_index()
    squad["start_share"] = squad.starts / squad.squad_games
    squad["unused_share"] = squad.unused / squad.squad_games
    squad["captain_share"] = squad.captain_games / squad.squad_games

    events = pd.read_csv(DATA / "game_events.csv", usecols=["game_id", "club_id", "player_id", "type", "description"])
    injury = events[(events["type"] == "Substitutions")
                    & events["description"].astype(str).str.contains("Injur", case=False)]
    injury = injury.merge(games[["game_id", "season", "date"]], on="game_id").merge(
        cutoff, on=["player_id", "season"])
    injury = injury[injury.date <= injury.value_date]
    next_match = (apps.loc[apps.minutes_played > 0, ["player_id", "date"]]
                  .rename(columns={"date": "next_played"}).sort_values("next_played"))
    injury = pd.merge_asof(injury.sort_values("date"), next_match, left_on="date", right_on="next_played",
                           by="player_id", direction="forward", allow_exact_matches=False)
    injury["until"] = injury[["next_played", "value_date"]].min(axis=1)
    club_games = pd.read_csv(DATA / "club_games.csv", usecols=["game_id", "club_id"]).merge(
        games[["game_id", "date"]], on="game_id")
    dates_by_club = {club: np.sort(g["date"].values) for club, g in club_games.groupby("club_id")}

    def between(club, start, end):
        d = dates_by_club.get(club)
        if d is None:
            return np.nan
        return max(int(np.searchsorted(d, np.datetime64(end), "left")
                       - np.searchsorted(d, np.datetime64(start), "right")), 0)

    injury["games_missed"] = [between(cl, s, e) for cl, s, e in zip(injury.club_id, injury.date, injury.until)]
    injured = injury.groupby(["player_id", "season"]).agg(
        injury_exits=("game_id", "size"), games_missed_injury=("games_missed", "sum")).reset_index()
    out = df.merge(squad[["player_id", "season", "squad_games", "starts", "start_share", "unused_share",
                          "captain_share"]], on=["player_id", "season"], how="left")
    out = out.merge(injured, on=["player_id", "season"], how="left")
    out[["injury_exits", "games_missed_injury"]] = out[["injury_exits", "games_missed_injury"]].fillna(0)
    return out


def add_context_inputs(df):
    """Inputs that flag a change in the player's situation, as described in notebook 01."""
    prev = df[["player_id", "season", "league", "club_id", "intl_minutes"]].copy()
    prev["season"] += 1
    out = df.merge(prev, on=["player_id", "season"], how="left", suffixes=("", "_prev"))
    level = out.groupby(["league", "season"])[TARGET].median()
    ref = out.season - 1
    out["league_step"] = (level.reindex(pd.MultiIndex.from_arrays([out.league, ref])).values
                          - level.reindex(pd.MultiIndex.from_arrays([out.league_prev, ref])).values)
    out["new_league"] = (out.league != out.league_prev).astype(float).where(out.league_prev.notna())
    out["new_club"] = (out.club_id != out.club_id_prev).astype(float).where(out.club_id_prev.notna())
    out["first_europe"] = ((out.intl_minutes > 0) & (out.intl_minutes_prev == 0)).astype(float).where(
        out.intl_minutes_prev.notna())
    return out.drop(columns=["league_prev", "club_id_prev", "intl_minutes_prev"])


def club_strength(df):
    """Last season's squad value of the player's current club, with the player left out.

    Both inputs use Transfermarkt values of teammates from the previous season only,
    so the player's own valuation never enters.
    """
    prev = df[["player_id", "club_id", "season", TARGET]]
    squads = {key: g for key, g in prev.groupby(["club_id", "season"])}
    level, top = [], []
    for pid, club, season in zip(df.player_id, df.club_id, df.season):
        g = squads.get((club, season - 1))
        vals = g.loc[g.player_id != pid, TARGET].values if g is not None else np.array([])
        level.append(vals.mean() if len(vals) else np.nan)
        top.append(np.sort(vals)[::-1][:11].mean() if len(vals) else np.nan)
    return pd.DataFrame({"club_level_prev": level, "club_top_prev": top}, index=df.index)


def add_team_inputs(df):
    """Club and team inputs, counted only up to each player's valuation date.

    League results and European matches stop at the valuation date. Squad strength
    uses teammates' values from the previous season, with the player left out.
    """
    games = club_match_dates()[["game_id", "season", "date", "competition_type", "competition_id"]]
    cg = pd.read_csv(DATA / "club_games.csv",
                     usecols=["game_id", "club_id", "own_goals", "opponent_goals", "own_position", "is_win"])
    g = cg.merge(games, on="game_id").sort_values("date")
    out = df.reset_index(drop=True)
    left = valuation_dates(out).assign(row=np.arange(len(out)), club_id=out.club_id.values)
    left = left.sort_values("value_date")

    def as_of(table, cols):
        hit = pd.merge_asof(left, table[["club_id", "season", "date"] + cols], left_on="value_date",
                            right_on="date", by=["club_id", "season"], direction="backward")
        return hit.set_index("row").sort_index()[cols]

    # League results so far this season
    league = g[g.competition_type == "domestic_league"].copy()
    by_club = league.groupby(["club_id", "season"])
    league["league_games"] = by_club.cumcount() + 1
    league["wins"] = by_club["is_win"].cumsum()
    league["goal_diff"] = by_club["own_goals"].cumsum() - by_club["opponent_goals"].cumsum()
    league["position"] = by_club["own_position"].ffill()
    size = league.groupby(["competition_id", "season"])["own_position"].transform("max")
    league["table_rank"] = (league["position"] - 1) / (size - 1)
    res = as_of(league, ["league_games", "wins", "goal_diff", "table_rank"])
    out["table_rank"] = res["table_rank"].values
    out["win_rate"] = (res["wins"] / res["league_games"]).values
    out["goal_diff_per_game"] = (res["goal_diff"] / res["league_games"]).values

    # European matches so far this season
    europe = g[g.competition_type == "international_cup"].copy()
    europe["club_europe_games"] = europe.groupby(["club_id", "season"]).cumcount() + 1
    out["club_europe_games"] = as_of(europe, ["club_europe_games"])["club_europe_games"].fillna(0).values

    # Share of the club's league minutes the player was on the pitch for, up to the valuation date
    apps = pd.read_csv(DATA / "appearances.csv", usecols=["game_id", "player_id", "minutes_played"])
    apps = apps.merge(games[games.competition_type == "domestic_league"][["game_id", "season", "date"]],
                      on="game_id").merge(valuation_dates(out), on=["player_id", "season"])
    mins = apps[apps.date <= apps.value_date].groupby(["player_id", "season"])["minutes_played"].sum()
    mins = mins.reindex(pd.MultiIndex.from_frame(out[["player_id", "season"]])).fillna(0).values
    out["team_minutes_share"] = np.clip(mins / (90 * res["league_games"].values), 0, 1)

    return out.join(club_strength(out))


def load_with_all_inputs():
    """The player-season table with every new stats-only input from notebook 01, built from the raw files."""
    return add_team_inputs(add_context_inputs(add_match_inputs(load_seasons())))


def load_model_table():
    """The table the main notebook models, stored in clean/ so that it loads without the raw files.

    It is the cleaned table with every stats-only input, the past-value inputs and the leaver flags.
    """
    return _stored("model_table", lambda: add_leavers(add_past_value_inputs(load_with_all_inputs())))


def add_past_value_inputs(df):
    """Older values, transfer fees, recent form and the latest in-season value, described in notebook 02.

    Older values use valuations up to the end of last season. Fees and form use only club events
    dated before the player's valuation date. The in-season value is Transfermarkt's latest update
    inside the current season, dated before the valuation we predict.
    """
    out = df.reset_index(drop=True).copy()
    rows = np.arange(len(out))
    value_date = pd.to_datetime(out["value_date"]).astype("datetime64[ns]")
    prev_end = pd.to_datetime(out["season_end"]).astype("datetime64[ns]") - pd.DateOffset(years=1)

    def days(delta):
        return delta / np.timedelta64(1, "D")

    # Valuation history
    vals = pd.read_csv(DATA / "player_valuations.csv", usecols=["player_id", "date", "market_value_in_eur"],
                       parse_dates=["date"])
    vals = (vals[vals.market_value_in_eur > 0].sort_values(["player_id", "date"])
            .drop_duplicates(["player_id", "date"], keep="last"))
    vals["logv"] = np.log10(vals.market_value_in_eur)
    vals["peak"] = vals.groupby("player_id").logv.cummax()
    vals["n_vals"] = vals.groupby("player_id").cumcount() + 1
    vals["first_date"] = vals.groupby("player_id").date.transform("min")
    vals["seen"] = vals["date"]
    vals = vals.sort_values("date")

    def value_as_of(when, cols, within_days=None, same_day=True):
        left = pd.DataFrame({"player_id": out.player_id.values, "row": rows, "when": when.values})
        tolerance = pd.Timedelta(days=within_days) if within_days else None
        hit = pd.merge_asof(left.sort_values("when"), vals[["player_id", "date", "seen"] + cols], left_on="when",
                            right_on="date", by="player_id", direction="backward", tolerance=tolerance,
                            allow_exact_matches=same_day)
        return hit.set_index("row").sort_index()

    h = value_as_of(prev_end, ["logv", "peak", "n_vals", "first_date"])
    out["log_last_known"] = h.logv.values
    out["log_peak_prev"] = h.peak.values
    out["n_vals_prev"] = h.n_vals.values
    out["years_valued"] = days(prev_end.values - h.first_date.values) / 365.25
    out["prev_staleness"] = days(prev_end.values - h.seen.values)
    out["log_value_18m"] = value_as_of(prev_end - pd.Timedelta(days=182), ["logv"], 180).logv.values
    out["log_value_2ago"] = value_as_of(prev_end - pd.DateOffset(years=1), ["logv"], 180).logv.values
    out["trend_6m"] = out.log_prev_value - out.log_value_18m
    out["trend_12m"] = out.log_prev_value - out.log_value_2ago
    out["below_peak"] = out.log_peak_prev - out.log_prev_value

    # Latest valuation inside this season, strictly before the value we predict
    inside = value_as_of(value_date, ["logv"], same_day=False)
    in_season = inside.seen.values > prev_end.values
    out["log_mid_value"] = np.where(in_season, inside.logv.values, np.nan)
    out["mid_days_before"] = np.where(in_season, days(value_date.values - inside.seen.values), np.nan)

    # Transfer fees
    t = pd.read_csv(DATA / "transfers.csv", usecols=["player_id", "transfer_date", "transfer_fee", "from_club_id",
                                                     "to_club_id"], parse_dates=["transfer_date"])
    t["fee"] = pd.to_numeric(t.transfer_fee, errors="coerce")
    t = t[t.from_club_id != t.to_club_id]
    m = pd.DataFrame({"row": rows, "player_id": out.player_id.values, "prev_end": prev_end.values,
                      "value_date": value_date.values}).merge(t, on="player_id")
    m = m[(m.transfer_date > m.prev_end) & (m.transfer_date < m.value_date)]
    moves = m.groupby("row").agg(n=("fee", "size"), top=("fee", "max")).reindex(rows)
    out["moves_this_season"] = moves.n.fillna(0).values
    out["log_fee_this_season"] = np.log10(moves.top.where(moves.top > 0)).values
    paid = t[t.fee > 0].assign(log_fee=lambda x: np.log10(x.fee)).sort_values("transfer_date")
    left = pd.DataFrame({"player_id": out.player_id.values, "row": rows, "value_date": value_date.values})
    last = pd.merge_asof(left.sort_values("value_date"), paid[["player_id", "transfer_date", "log_fee"]],
                         left_on="value_date", right_on="transfer_date", by="player_id", direction="backward",
                         allow_exact_matches=False).set_index("row").sort_index()
    out["log_last_fee"] = last.log_fee.values
    out["years_since_fee"] = days(value_date.values - last.transfer_date.values) / 365.25

    # Recent form in club matches, from 1 January and since the in-season value
    games = club_match_dates()[["game_id", "season", "date"]]
    apps = pd.read_csv(DATA / "appearances.csv", usecols=["game_id", "player_id", "minutes_played", "goals", "assists"])
    a = apps.merge(games, on="game_id").merge(
        pd.DataFrame({"player_id": out.player_id.values, "season": out.season.values, "value_date": value_date.values,
                      "mid_days_before": out.mid_days_before.values}), on=["player_id", "season"])
    a = a[a.date < a.value_date]
    late = a[a.date >= pd.to_datetime((a.season + 1).astype(str) + "-01-01")]
    form = late.groupby(["player_id", "season"]).agg(late_minutes=("minutes_played", "sum"),
                                                     late_goals=("goals", "sum"), late_assists=("assists", "sum"),
                                                     late_apps=("game_id", "size"))
    since = a[a.mid_days_before.notna() & (a.date > a.value_date - pd.to_timedelta(a.mid_days_before, unit="D"))]
    since = since.groupby(["player_id", "season"]).agg(since_mid_minutes=("minutes_played", "sum"),
                                                       since_mid_goals=("goals", "sum"),
                                                       since_mid_apps=("game_id", "size"))
    out = out.merge(form.reset_index(), on=["player_id", "season"], how="left").merge(
        since.reset_index(), on=["player_id", "season"], how="left")
    counts = ["late_minutes", "late_goals", "late_assists", "late_apps"]
    out[counts] = out[counts].fillna(0)
    out["late_share"] = out.late_minutes / out.minutes_played.replace(0, np.nan)
    out["late_goal_involvements_per90"] = 90 * (out.late_goals + out.late_assists) / out.late_minutes.replace(0, np.nan)
    since_cols = ["since_mid_minutes", "since_mid_goals", "since_mid_apps"]
    out[since_cols] = out[since_cols].where(out.mid_days_before.isna(), out[since_cols].fillna(0))
    return out


# ---------------------------------------------------------------- models

def make_hgb(num, cat, **kwargs):
    """The gradient boosting pipeline from milestone 3. Extra settings can be passed in."""
    pre = ColumnTransformer([
        ("num", "passthrough", num),
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                               encoded_missing_value=-1), cat),
    ])
    params = dict(max_iter=500, learning_rate=0.05, max_leaf_nodes=31, random_state=RNG)
    params.update(kwargs)
    model = HistGradientBoostingRegressor(
        categorical_features=[False] * len(num) + [True] * len(cat), **params)
    return Pipeline([("pre", pre), ("model", model)])


def make_mlp(num, cat, hidden_layer_sizes="256-128-64", **kwargs):
    """A feed-forward neural network, the model from outside the tree family in section 11.5 of the main notebook.

    A network needs complete inputs on one scale, so it gets the ridge baseline's preprocessing:
    median fill with a missing indicator, standardised numbers and one-hot categories. The target
    is standardised as well. hidden_layer_sizes is written like "256-128-64", one number per layer.
    Training stops when a random tenth of the training rows, held out by scikit-learn, has not
    improved for 10 epochs.
    """
    pre = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)),
                          ("sc", StandardScaler())]), num),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="missing")),
                          ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), cat),
    ])
    params = dict(alpha=1e-3, learning_rate_init=1e-3, batch_size=256, early_stopping=True,
                  validation_fraction=0.1, n_iter_no_change=10, max_iter=200, random_state=RNG)
    params.update(kwargs)
    net = MLPRegressor(hidden_layer_sizes=tuple(int(n) for n in hidden_layer_sizes.split("-")), **params)
    return Pipeline([("pre", pre), ("model", TransformedTargetRegressor(regressor=net, transformer=StandardScaler()))])


LGB_FIXED = dict(subsample_freq=1, cat_smooth=20, min_data_per_group=50, random_state=RNG, verbose=-1)

# The settings we first picked by hand, kept as the first candidate of the search
LGB_HAND_PICKED = dict(learning_rate=0.03, num_leaves=63, min_child_samples=40, subsample=0.8,
                       colsample_bytree=0.8, reg_lambda=0.0)

# The final model's settings, the winner of lightgbm_search with every stats-only input.
# Section 11 of the main notebook runs the search and checks that it still picks these.
LGB_TUNED = dict(learning_rate=0.02, num_leaves=31, min_child_samples=20, subsample=0.8,
                 colsample_bytree=0.8, reg_lambda=20.0)
LGB_PARAMS = {**LGB_TUNED, **LGB_FIXED}

# Candidate values for the random searches. Every candidate is fitted on 2012 to 2022 and scored on 2023.
LGB_SPACE = {"learning_rate": [0.02, 0.03, 0.05, 0.08], "num_leaves": [15, 31, 63, 127],
             "min_child_samples": [10, 20, 40, 80], "subsample": [0.6, 0.8, 1.0],
             "colsample_bytree": [0.5, 0.65, 0.8, 1.0], "reg_lambda": [0.0, 1.0, 5.0, 20.0]}
HGB_SPACE = {"learning_rate": [0.05, 0.08, 0.12, 0.2], "max_leaf_nodes": [15, 31, 63, 127],
             "min_samples_leaf": [10, 20, 40, 80], "max_features": [0.5, 0.65, 0.8, 1.0],
             "l2_regularization": [0.0, 1.0, 5.0, 20.0]}
HGB_DEFAULT = dict(learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20, max_features=1.0,
                   l2_regularization=0.0)  # the milestone 3 settings, kept as the first candidate
MLP_SPACE = {"hidden_layer_sizes": ["128-64", "256-128-64", "512-256-128"], "alpha": [1e-4, 1e-3, 1e-2],
             "learning_rate_init": [3e-4, 1e-3]}
MLP_DEFAULT = dict(hidden_layer_sizes="256-128-64", alpha=1e-3, learning_rate_init=1e-3)  # the first candidate
MAX_TREES = 8000  # upper limit for LightGBM, where early stopping picks the number of trees
HGB_MAX_TREES = 2100  # upper limit for scikit-learn boosting, where we stop early by hand


def lightgbm_frame(df):
    """A copy of the table with the categorical inputs typed the way LightGBM expects."""
    out = df.copy()
    for col in CAT:
        out[col] = pd.Categorical(out[col].astype(str).where(out[col].notna()))
    return out


def _lightgbm_probe(lg, X, y, inner, stop, params):
    """Fit on the inner seasons with 2023 as the stopping season and return the fitted model."""
    import warnings
    import lightgbm as lgb

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*eval_set.*")
        return lgb.LGBMRegressor(**params, n_estimators=MAX_TREES).fit(
            lg.loc[inner, X], y[inner], eval_set=[(lg.loc[stop, X], y[stop])],
            callbacks=[lgb.early_stopping(150, verbose=False)])


def lightgbm_fit(lg, num, y=None, rows=None, params=None):
    """Fit LightGBM for both scoring seasons and return the predictions and models by split.

    The number of trees is picked on seasons up to 2022 with 2023 as the stopping season,
    so neither scoring season is used for tuning. y and rows allow a different target or
    a subset of rows, such as predicting the change in value. params replaces LGB_PARAMS,
    for example to fit a quantile instead of the average.
    """
    import lightgbm as lgb

    X = num + CAT
    y = lg[TARGET] if y is None else y
    rows = pd.Series(True, index=lg.index) if rows is None else rows
    params = LGB_PARAMS if params is None else params
    inner, stop = rows & (lg.season <= 2022), rows & (lg.season == 2023)
    trees = int(_lightgbm_probe(lg, X, y, inner, stop, params).best_iteration_ * 1.1)
    preds, models = {}, {}
    for split, (train, test) in SPLITS.items():
        fit_rows = rows & train(lg)
        models[split] = lgb.LGBMRegressor(**params, n_estimators=trees).fit(lg.loc[fit_rows, X], y[fit_rows])
        preds[split] = models[split].predict(lg.loc[test(lg), X])
    return preds, models


def lightgbm_quantiles(lg, num, level=0.8):
    """Low and high quantile predictions of LightGBM for 2024 and 2025, in the columns q10 and q90.

    Each quantile is its own model with the final model's settings. As in lightgbm_fit, 2024 is
    predicted from seasons up to 2023 and 2025 from seasons up to 2024, so value_ranges can
    correct the 2025 ranges with the 2024 errors.
    """
    tail = (1 - level) / 2
    q = {name: lightgbm_fit(lg, num, params={**LGB_PARAMS, "objective": "quantile", "alpha": alpha})[0]
         for name, alpha in [("q10", tail), ("q90", 1 - tail)]}
    parts = [lg.loc[test(lg), ["player_id", "season"]].assign(q10=q["q10"][split], q90=q["q90"][split])
             for split, (train, test) in SPLITS.items()]
    return pd.concat(parts, ignore_index=True)


# ---------------------------------------------------------------- tuning

def sample_settings(space, n, first=()):
    """n different settings drawn at random from the candidate values, after the ones given in first."""
    rng = np.random.default_rng(RNG)
    out = [dict(s) for s in first]
    while len(out) < n:
        setting = {name: values[int(rng.integers(len(values)))] for name, values in space.items()}
        if setting not in out:
            out.append(setting)
    return out


def best_setting(search, space):
    """The top row of a search table as a dict of settings, with the types the model expects."""
    return {name: type(values[0])(search.iloc[0][name]) for name, values in space.items()}


def _search(name, df, num, space, first, n, score_one):
    """Score n settings with score_one and return them best first.

    Every result is saved to the cache folder as soon as it is ready, so an interrupted search
    carries on where it stopped and a longer search reuses the settings already scored.
    """
    settings = sample_settings(space, n, first)
    path = CACHE / f"{name}_{_cache_key(df, num, CAT, repr(sorted(space.items())))}.parquet"
    rows = pd.read_parquet(path).to_dict("records") if path.exists() else []
    X, inner, stop = num + CAT, df.season <= 2022, df.season == 2023
    CACHE.mkdir(exist_ok=True)
    for setting in settings:
        if not any(all(row[key] == value for key, value in setting.items()) for row in rows):
            rows.append({**setting, **score_one(setting, X, inner, stop)})
            pd.DataFrame(rows).to_parquet(path, index=False)
    asked = [row for setting in settings for row in rows
             if all(row[key] == value for key, value in setting.items())]
    return pd.DataFrame(asked).sort_values("R2", ascending=False, kind="stable").reset_index(drop=True)


def lightgbm_search(lg, num, n=40):
    """A random search over LightGBM's settings, fitted on 2012 to 2022 and scored on 2023.

    Each setting gets its own number of trees by early stopping on 2023. The hand-picked
    settings are always the first candidate, so the search can only match or beat them.
    Neither scoring season (2024 and 2025) is touched.
    """
    def score_one(setting, X, inner, stop):
        probe = _lightgbm_probe(lg, X, lg[TARGET], inner, stop, {**setting, **LGB_FIXED})
        return {"trees": int(probe.best_iteration_), **scores(lg.loc[stop, TARGET], probe.predict(lg.loc[stop, X]))}

    return _search("lightgbm_search", lg, num, LGB_SPACE, [LGB_HAND_PICKED], n, score_one)


def hgb_search(df, num, n=40):
    """The same random search for scikit-learn's boosting, so the two libraries get the same tuning effort.

    Older scikit-learn versions cannot stop early on a season of our choice, so we do it by hand,
    which works in every version: trees are added 150 at a time and scored on 2023 after every
    tree, until 150 more trees bring no improvement or HGB_MAX_TREES is reached. That is LightGBM's
    stopping rule, checked every 150 trees.
    """
    def score_one(setting, X, inner, stop):
        model = make_hgb(num, CAT, **setting, early_stopping=False, warm_start=True)
        y, best_r2, trees, best_pred, fitted = df.loc[stop, TARGET].values, -np.inf, 0, None, 0
        while fitted < HGB_MAX_TREES and fitted - trees < 150:
            model.set_params(model__max_iter=fitted + 150).fit(df.loc[inner, X], df.loc[inner, TARGET])
            encoded = model[:-1].transform(df.loc[stop, X])
            for i, pred in enumerate(model[-1].staged_predict(encoded), start=1):
                r2 = r2_score(y, pred) if i > fitted else -np.inf
                if r2 > best_r2:
                    best_r2, trees, best_pred = r2, i, pred.copy()
            fitted += 150
        return {"trees": trees, **scores(y, best_pred)}

    return _search("hgb_search", df, num, HGB_SPACE, [HGB_DEFAULT], n, score_one)


def hgb_tuned(search):
    """The settings of the best row of hgb_search, with 10% more trees as in lightgbm_fit."""
    return {**best_setting(search, HGB_SPACE), "max_iter": int(search.iloc[0]["trees"] * 1.1),
            "early_stopping": False}


def mlp_search(df, num, n=12):
    """A random search over the neural network's settings, fitted on 2012 to 2022 and scored on 2023.

    It follows the two boosting searches, with fewer candidates because the space is small.
    The number of epochs comes from the network's own early stopping.
    """
    def score_one(setting, X, inner, stop):
        model = make_mlp(num, CAT, **setting).fit(df.loc[inner, X], df.loc[inner, TARGET])
        return {"epochs": int(model.named_steps["model"].regressor_.n_iter_),
                **scores(df.loc[stop, TARGET], model.predict(df.loc[stop, X]))}

    return _search("mlp_search", df, num, MLP_SPACE, [MLP_DEFAULT], n, score_one)


def make_hgb_q10(num, cat):
    """Quantile boosting for the bottom of an 80% value range."""
    return make_hgb(num, cat, loss="quantile", quantile=0.1)


def make_hgb_q90(num, cat):
    """Quantile boosting for the top of an 80% value range."""
    return make_hgb(num, cat, loss="quantile", quantile=0.9)


def scores(y, pred):
    """R squared and mean absolute error on the log10 scale, plus the typical miss.

    The typical miss is the median error turned into a multiplier, so 1.5 means
    a typical estimate is off by a factor of 1.5 in either direction.
    """
    err = np.abs(np.asarray(y) - np.asarray(pred))
    return {"R2": r2_score(y, pred), "MAE log10": float(err.mean()),
            "typical miss": float(10 ** np.median(err))}


SPLITS = {"Validation 2024": (lambda d: d.season <= 2023, lambda d: d.season == 2024),
          "Test 2025": (lambda d: d.season <= 2024, lambda d: d.season == 2025)}


def compare_models(df, specs, make=make_hgb, target=TARGET):
    """Fit each spec on both splits and return one row per spec and split.

    specs maps a label to a pair made of the numeric and the categorical inputs.
    """
    rows = []
    for label, (num, cat) in specs.items():
        for split, (train, test) in SPLITS.items():
            tr = df[train(df)].dropna(subset=[target])
            te = df[test(df)].dropna(subset=[target])
            model = make(num, cat).fit(tr[num + cat], tr[target])
            rows.append({"model": label, "split": split,
                         **scores(te[target], model.predict(te[num + cat]))})
    return pd.DataFrame(rows).set_index(["model", "split"])


def score_rows(label, df, preds):
    """Scores for predictions that are already made, one array per split, in the layout of compare_models."""
    return pd.DataFrame([{"model": label, "split": split, **scores(df[test(df)][TARGET], preds[split])}
                         for split, (train, test) in SPLITS.items()]).set_index(["model", "split"])


def error_breakdown(df, error):
    """Typical miss and bias of a model's errors within league, age, minutes and value groups.

    error is the estimate minus the actual value on the log10 scale, indexed like df.
    """
    groups = {
        "League": df.league.map(short_league),
        "Age": pd.cut(df.age, [0, 21, 25, 29, 50], labels=["21 or under", "22 to 25", "26 to 29", "30 or over"]),
        "Minutes played": pd.cut(df.minutes_played, [-1, 500, 1500, 2500, 10000],
                                 labels=["Under 500", "500 to 1,500", "1,500 to 2,500", "2,500 or more"]),
        "Actual value": pd.cut(df.market_value_eur, [0, 5e5, 2e6, 1e7, 1e10],
                               labels=["Under €500k", "€500k to €2m", "€2m to €10m", "Over €10m"]),
    }
    out = {}
    for name, key in groups.items():
        g = error.groupby(key, observed=True)
        out[name] = pd.DataFrame({"players": g.size(), "typical miss": 10 ** g.apply(lambda e: e.abs().median()),
                                  "estimate ÷ actual": 10 ** g.median()})
    return out


def _cache_key(df, num, cat, extra=""):
    """A fingerprint of the rows, the input values and the model, so stale predictions are never reused."""
    cols = list(dict.fromkeys(["player_id", "season", TARGET] + list(num) + list(cat)))
    digest = hashlib.md5(pd.util.hash_pandas_object(df[cols], index=False).values.tobytes())
    digest.update(repr((list(num), list(cat), extra)).encode())
    return digest.hexdigest()[:12]


def rolling_predictions(df, num, cat, name, first=2014, last=2025, make=make_hgb):
    """Predict every season with a model trained only on earlier seasons.

    This mirrors how the model would be used in real time. Results are cached
    in the cache folder so other notebooks can reuse them.
    """
    model_id = getattr(make, "__name__", repr(make))
    path = CACHE / f"{name}_{_cache_key(df, num, cat, (first, last, model_id))}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    parts = []
    for season in range(first, last + 1):
        train = df[df.season < season]
        rows = df.season == season
        part = df.loc[rows, ["player_id", "season"]].copy()
        model = make(num, cat).fit(train[num + cat], train[TARGET])
        part["pred"] = model.predict(df.loc[rows, num + cat])
        parts.append(part)
    out = pd.concat(parts, ignore_index=True)
    CACHE.mkdir(exist_ok=True)
    out.to_parquet(path, index=False)
    return out


def lightgbm_rolling(lg, num, name, preds, trees, first=2014):
    """The final model's estimate for every season, each from a model trained only on earlier seasons.

    preds and trees come from lightgbm_fit. Its predictions for 2024 and 2025 are reused, and the
    earlier seasons are fitted with the same settings and the same number of trees. The settings
    were tuned on 2023, so for seasons up to 2023 they carry a little hindsight, although each
    model's trees only ever see earlier seasons.
    """
    import lightgbm as lgb

    X = num + CAT
    seasons = {split: int(lg.loc[test(lg), "season"].iloc[0]) for split, (train, test) in SPLITS.items()}
    path = CACHE / f"{name}_{_cache_key(lg, num, CAT, ('lightgbm', sorted(LGB_PARAMS.items()), trees, first))}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    parts = []
    for season in range(first, min(seasons.values())):
        train, rows = lg.season < season, lg.season == season
        model = lgb.LGBMRegressor(**LGB_PARAMS, n_estimators=trees).fit(lg.loc[train, X], lg.loc[train, TARGET])
        parts.append(lg.loc[rows, ["player_id", "season"]].assign(pred=model.predict(lg.loc[rows, X])))
    for split, season in seasons.items():
        parts.append(lg.loc[lg.season == season, ["player_id", "season"]].assign(pred=preds[split]))
    out = pd.concat(parts, ignore_index=True)
    CACHE.mkdir(exist_ok=True)
    out.to_parquet(path, index=False)
    return out


def r2_gain_interval(y, before, after, reps=1000, level=0.95):
    """A bootstrap interval for the change in R squared between two sets of predictions on the same rows.

    Each player appears once per season, so rows are resampled one at a time.
    """
    rng = np.random.default_rng(RNG)
    y, before, after = (np.asarray(a, dtype=float) for a in (y, before, after))
    gains = []
    for _ in range(reps):
        i = rng.integers(0, len(y), len(y))
        gains.append(r2_score(y[i], after[i]) - r2_score(y[i], before[i]))
    tail = 100 * (1 - level) / 2
    return tuple(np.percentile(gains, [tail, 100 - tail]))


# ---------------------------------------------------------------- growth backtests

def add_leavers(df):
    """Mark player-seasons whose player is never valued again, and add a pessimistic growth.

    Next-season growth is missing when a player has no Transfermarkt value by the next 30 June.
    Most of these players are never valued again, because they retired or left the leagues the
    data covers. growth_pessimistic keeps every known growth and counts each of these players as
    losing half their value, which shows how much leaving the data could flatter a backtest.
    """
    vals = pd.read_csv(DATA / "player_valuations.csv", usecols=["player_id", "date", "market_value_in_eur"],
                       parse_dates=["date"])
    last = vals[vals.market_value_in_eur > 0].groupby("player_id").date.max()
    out = df.copy()
    when = pd.to_datetime(out["value_date"])
    out["left_data"] = out.log_value_growth.isna() & ~(out.player_id.map(last) > when)
    out["growth_pessimistic"] = out.log_value_growth.where(~out.left_data, np.log10(0.5))
    return out


def flag_table(pop, flags):
    """Next-season growth of each flagged group compared with the average player in pop.

    Flags are set before anyone's future is known, so players who later leave the data stay in
    their group. Growth is averaged over players who still have a value. The last column instead
    counts every player who is never valued again as losing half their value.
    """
    avg = pop.log_value_growth.mean()
    avg_pessimistic = pop.growth_pessimistic.mean()
    rows = {}
    for label, mask in flags.items():
        g = pop[mask]
        rows[label] = {
            "flagged": int(mask.sum()),
            "share with no next value": g.log_value_growth.isna().mean(),
            "growth versus average": 10 ** (g.log_value_growth.mean() - avg),
            "same if leavers lost half": 10 ** (g.growth_pessimistic.mean() - avg_pessimistic),
        }
    return pd.DataFrame(rows).T.astype({"flagged": int})


def top_share(values, share=0.1):
    """True for the top share of values, such as the top 10% by gap."""
    return values >= values.quantile(1 - share)


def cluster_interval(frame, stat, reps=500, level=0.95, groups="player_id"):
    """A bootstrap interval for stat(frame) that resamples whole players.

    A player's seasons are linked, so resampling single rows would make the interval too narrow.
    groups can name another column, such as the buying club.
    """
    rng = np.random.default_rng(RNG)
    index = list(frame.groupby(groups).indices.values())
    draws = []
    for _ in range(reps):
        pick = rng.integers(0, len(index), len(index))
        draws.append(stat(frame.iloc[np.concatenate([index[i] for i in pick])]))
    tail = 100 * (1 - level) / 2
    return tuple(np.percentile(draws, [tail, 100 - tail]))


# ---------------------------------------------------------------- value ranges

def conformal_quantile(errors, level=0.8):
    """The error size that the given share of players stayed within, with the usual finite-sample correction."""
    n = len(errors)
    return np.quantile(errors, min(1.0, np.ceil((n + 1) * level) / n))


def value_ranges(d, season, level=0.8):
    """Value ranges for one season, corrected with the one-season-ahead errors of the season before.

    d holds season-by-season estimates in est and quantile predictions in q10 and q90. The simple
    range gives every player the same margin around the estimate. The quantile range widens the
    quantile predictions by a small conformal correction, so each player gets a range of their own.
    """
    last, now = d[d.season == season - 1], d[d.season == season].copy()
    margin = conformal_quantile(np.abs(last[TARGET] - last.est), level)
    fix = conformal_quantile(np.maximum(last.q10 - last[TARGET], last[TARGET] - last.q90), level)
    now["simple_inside"] = (now[TARGET] - now.est).abs() <= margin
    now["simple_width"] = 10 ** (2 * margin)
    now["lo"], now["hi"] = now.q10 - fix, now.q90 + fix
    now["inside"] = (now[TARGET] >= now.lo) & (now[TARGET] <= now.hi)
    now["width"] = 10 ** (now.hi - now.lo)
    return now


# ---------------------------------------------------------------- best XI

SLOT = {"Goalkeeper": "Goalkeeper", "Centre-Back": "Centre-back", "Left-Back": "Left-back",
        "Right-Back": "Right-back", "Defensive Midfield": "Midfield", "Central Midfield": "Midfield",
        "Attacking Midfield": "Midfield", "Left Midfield": "Midfield", "Right Midfield": "Midfield",
        "Left Winger": "Winger", "Right Winger": "Winger", "Centre-Forward": "Striker", "Second Striker": "Striker"}
FORMATION = {"Goalkeeper": 1, "Centre-back": 2, "Left-back": 1, "Right-back": 1, "Midfield": 3, "Winger": 2, "Striker": 1}


def xi_candidates(df, season, max_age=None):
    """Regular starters of one season who have a model estimate in pred and a place in the formation."""
    pool = df[(df.season == season) & (df.minutes_played >= 1500) & df.sub_position.isin(list(SLOT)) & df.pred.notna()]
    if max_age is not None:
        pool = pool[pool.age <= max_age]
    return pool.assign(slot=pool.sub_position.map(SLOT), model_value=10 ** pool.pred).reset_index(drop=True)


def best_xi(pool, budget, score, max_per_club=2):
    """The 4-3-3 with the highest total score whose total Transfermarkt value fits the budget."""
    rows = [(pool.slot == slot).astype(float).values for slot in FORMATION]
    lower = list(FORMATION.values())
    upper = list(FORMATION.values())
    rows.append(pool.market_value_eur.values.astype(float))
    lower.append(0)
    upper.append(budget)
    clubs = pd.get_dummies(pool.club_id).T.values.astype(float)
    matrix = np.vstack(rows + [clubs])
    lower += [0] * len(clubs)
    upper += [max_per_club] * len(clubs)
    res = milp(-np.asarray(score, dtype=float), constraints=LinearConstraint(matrix, lower, upper),
               integrality=np.ones(len(pool)), bounds=Bounds(0, 1))
    return pool[res.x > 0.5] if res.success else None


def expensive_xis(pool, budget, orders=10):
    """The most expensive XI under the budget, solved again for several row orders.

    Transfermarkt values are round numbers, so many XIs share the top cost. The solver returns
    one of them depending on the row order, so we keep the XIs that different orders give.
    """
    rng = np.random.default_rng(RNG)
    teams = []
    for _ in range(orders):
        shuffled = pool.sample(frac=1, random_state=int(rng.integers(1e9))).reset_index(drop=True)
        teams.append(best_xi(shuffled, budget, shuffled.market_value_eur))
    return teams


# ---------------------------------------------------------------- formatting

def euros(x):
    """Format a euro amount as 350k or 1.2m."""
    if pd.isna(x):
        return ""
    if abs(x) >= 1e6:
        return f"€{x / 1e6:,.1f}m"
    return f"€{x / 1e3:,.0f}k"


def times(log_diff):
    """Turn a log10 difference into a multiplier such as ×1.35."""
    return f"×{10 ** log_diff:,.2f}"


# ---------------------------------------------------------------- chart style

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
RED = "#e34948"
GRAY = "#898781"
LIGHT_GRAY = "#c3c2b7"
INK, INK2 = "#0b0b0b", "#52514e"
GRID = "#e1e0d9"
SURFACE = "#fcfcfb"


def use_style():
    """A quiet chart style with thin marks, hairline grids and muted axes."""
    available = {f.name for f in font_manager.fontManager.ttflist}
    family = next((f for f in ["Segoe UI", "Helvetica Neue", "Helvetica", "Arial"]
                   if f in available), "DejaVu Sans")
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": family, "font.size": 10,
        "axes.edgecolor": LIGHT_GRAY, "axes.linewidth": 0.8, "axes.labelcolor": INK2,
        "axes.titlesize": 12, "axes.titleweight": "semibold", "axes.titlecolor": INK,
        "axes.titlelocation": "left", "axes.titlepad": 12,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "axes.axisbelow": True,
        "xtick.color": LIGHT_GRAY, "ytick.color": LIGHT_GRAY,
        "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "lines.linewidth": 2, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
        "legend.frameon": False, "legend.labelcolor": INK2, "figure.dpi": 110,
    })


def dot(ax, x, y, color=BLUE, size=8, **kwargs):
    """Markers with a ring in the surface color so they stay readable where they overlap."""
    return ax.plot(x, y, "o", color=color, markersize=size, markeredgecolor=SURFACE,
                   markeredgewidth=2, linestyle="none", **kwargs)


# ---------------------------------------------------------------- shared charts

def plot_scores(table, title, order=None, divider=None, legend="lower right"):
    """R squared and typical miss on both scoring seasons, one row per model.

    table is the output of compare_models or any frame with the same index and columns.
    divider draws a line above that row, to set apart a model that answers another question.
    """
    labels = order or list(dict.fromkeys(table.index.get_level_values("model")))
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 0.5 * len(labels) + 1.7), sharey=True,
                             gridspec_kw={"width_ratios": [3, 2]})
    y = np.arange(len(labels))
    for ax, metric, fmt, xlabel in [(axes[0], "R2", "{:.3f}", "R² on log value"),
                                    (axes[1], "typical miss", "×{:.2f}", "Typical miss, as a factor")]:
        wide = table[metric].unstack("split").loc[labels]
        for offset, (split, color) in zip([-0.14, 0.14], [("Validation 2024", ORANGE), ("Test 2025", BLUE)]):
            vals = wide[split].values
            dot(ax, vals, y + offset, color=color, label=split, zorder=3)
            for v, yy in zip(vals, y + offset):
                ax.annotate(fmt.format(v), (v, yy), xytext=(9, 0), textcoords="offset points", va="center",
                            color=INK2, fontsize=8.5)
        low, high = np.nanmin(wide.values), np.nanmax(wide.values)
        span = max(high - low, 0.01)
        ax.set_xlim(low - 0.08 * span, high + 0.35 * span)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel(xlabel)
        if divider is not None:
            ax.axhline(divider - 0.5, color=LIGHT_GRAY, linewidth=0.8)
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    axes[0].legend(loc=legend)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="semibold", color=INK)
    plt.tight_layout()
    plt.show()


def plot_gains(gains, title):
    """The gain in R squared on 2025 for each step, with its 95% bootstrap interval.

    gains has one row per step and the columns gain, low and high.
    """
    fig, ax = plt.subplots(figsize=(8.5, 0.5 * len(gains) + 1.5))
    y = np.arange(len(gains))
    ax.hlines(y, gains["low"], gains["high"], color=LIGHT_GRAY, linewidth=4, zorder=1)
    dot(ax, gains["gain"], y, zorder=3)
    for yy, v in zip(y, gains["gain"]):
        ax.annotate(f"{v:+.3f}", (v, yy), xytext=(0, 9), textcoords="offset points", ha="center",
                    color=INK2, fontsize=9)
    ax.axvline(0, color=GRAY, linewidth=1, zorder=0)
    ax.set_yticks(y, gains.index)
    ax.invert_yaxis()
    ax.set_ylim(len(gains) - 0.4, -0.7)
    ax.grid(axis="y", visible=False)
    ax.set(title=title, xlabel="Gain in R² on 2025, with a 95% bootstrap interval over the 2025 players")
    plt.tight_layout()
    plt.show()


def plot_breakdown(tables, title):
    """The output of error_breakdown, one panel per grouping, with the typical miss as a dot and the bias next to it."""
    fig, axes = plt.subplots(1, 4, figsize=(15, 4.6), sharex=True, gridspec_kw={"wspace": 0.75})
    for ax, (name, table) in zip(axes, tables.items()):
        if name == "League":
            table = table.sort_values("typical miss")
        y = np.arange(len(table))
        dot(ax, table["typical miss"], y, zorder=3)
        for yy, miss, ratio in zip(y, table["typical miss"], table["estimate ÷ actual"]):
            ax.annotate(f"×{miss:.2f}, est ÷ actual {ratio:.2f}", (miss, yy), xytext=(8, 0),
                        textcoords="offset points", va="center", color=INK2, fontsize=8)
        ax.set_yticks(y, table.index)
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(name, fontsize=10.5)
        ax.set_xlabel("Typical miss, as a factor")
    low = min(1.3, min(t["typical miss"].min() for t in tables.values()) - 0.05)
    axes[0].set_xlim(low, max(t["typical miss"].max() for t in tables.values()) + 0.9)
    fig.suptitle(title, x=0.01, y=1.02, ha="left", fontsize=12, fontweight="semibold", color=INK)
    plt.show()


def plot_shap_summary(shap_values, df, title, top=12):
    """A SHAP summary plot: one row per input, one dot per player, colored by the value of the input.

    shap_values has one column per input on the log10 scale and the same index as df.
    Categorical inputs have no low or high, so their dots are gray.
    """
    order = shap_values.abs().mean().sort_values(ascending=False).head(top)
    low_high = LinearSegmentedColormap.from_list("low_high", [BLUE, LIGHT_GRAY, ORANGE])
    rng = np.random.default_rng(RNG)
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(order) + 1.2))
    points = None
    for yy, name in enumerate(order.index):
        jitter = yy + rng.uniform(-0.3, 0.3, len(df))
        if pd.api.types.is_numeric_dtype(df[name]):
            points = ax.scatter(shap_values[name], jitter, s=4, c=df[name].rank(pct=True), cmap=low_high,
                                alpha=0.6, linewidths=0, vmin=0, vmax=1)
        else:
            ax.scatter(shap_values[name], jitter, s=4, color=GRAY, alpha=0.35, linewidths=0)
    ax.axvline(0, color=GRAY, linewidth=1, zorder=0)
    ax.set_yticks(range(len(order)), [f"{name}  ({v:.3f})" for name, v in order.items()])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ticks = [0.2, 0.5, 1, 2, 5]
    ax.set_xticks(np.log10(ticks), [f"×{t:g}" for t in ticks])
    bar = fig.colorbar(points, ax=ax, ticks=[0, 1], pad=0.02, aspect=30)
    bar.ax.set_yticklabels(["low", "high"])
    bar.set_label("Value of the input, categories in gray", color=INK2)
    bar.outline.set_visible(False)
    ax.set(title=title, xlabel="Effect on the estimate, with the average size of the effect in log10 next to each input")
    plt.tight_layout()
    plt.show()


def plot_effects(ax, effect, title, xlabel):
    """Horizontal bars for additive effects on the log10 scale, labelled as multipliers."""
    y = np.arange(len(effect))
    ax.barh(y, effect.values, color=[BLUE if v >= 0 else RED for v in effect.values], height=0.55)
    for yy, v in zip(y, effect.values):
        ax.annotate(f"×{10 ** v:.2f}", (v, yy), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                    ha="left" if v >= 0 else "right", va="center", color=INK2, fontsize=8.5)
    ax.axvline(0, color=GRAY, linewidth=1)
    ax.set_yticks(y, effect.index)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    span = np.abs(effect.values).max() * 1.5
    ax.set_xlim(-span, span)
    ax.set_xticks([])
    ax.set_title(title, fontsize=10.5)
    ax.set_xlabel(xlabel)


def plot_pitch(xi, title):
    """An XI from best_xi drawn on a pitch, with each player's cost and model estimate."""
    spots = {"Goalkeeper": [(50, 9)], "Left-back": [(14, 31)], "Centre-back": [(37, 27), (63, 27)],
             "Right-back": [(86, 31)], "Midfield": [(25, 58), (50, 43), (75, 58)],
             "Winger": [(15, 74), (85, 74)], "Striker": [(50, 91)]}
    side = {"Left Winger": 0, "Right Winger": 1, "Left Midfield": 0, "Defensive Midfield": 1,
            "Central Midfield": 1, "Attacking Midfield": 1, "Right Midfield": 2}
    fig, ax = plt.subplots(figsize=(7.5, 9.2))
    ax.add_patch(Rectangle((0, 0), 100, 100, fill=False, edgecolor=LIGHT_GRAY, linewidth=1))
    ax.plot([0, 100], [50, 50], color=LIGHT_GRAY, linewidth=1)
    for y0, h in [(0, 18), (82, 18)]:
        ax.add_patch(Rectangle((22, y0), 56, h, fill=False, edgecolor=LIGHT_GRAY, linewidth=1))
    for slot, places in spots.items():
        players = xi[xi.slot == slot].copy()
        players["side"] = players.sub_position.map(side).fillna(1)
        players = players.sort_values("side")
        for (x, y), (_, p) in zip(places, players.iterrows()):
            dot(ax, [x], [y], size=13, zorder=3)
            ax.text(x, y + 3.6, p["name"], ha="center", va="bottom", fontsize=9.5, color=INK, fontweight="semibold")
            ax.text(x, y - 3.6, f"{short_league(p.league)}, costs {euros(p.market_value_eur)}",
                    ha="center", va="top", fontsize=8.5, color=INK2)
            ax.text(x, y - 6.6, f"model {euros(p.model_value)}", ha="center", va="top", fontsize=8.5, color=INK2)
    ax.set_xlim(-2, 102)
    ax.set_ylim(-4, 104)
    ax.axis("off")
    ax.set_title(title, loc="left")
    plt.tight_layout()
    plt.show()
