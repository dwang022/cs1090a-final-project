"""Build the course submission zip: the main notebook and every file it needs to run without the raw data.

Run it from anywhere with: python make_submission_zip.py

The raw Kaggle tables in data/ are left out because they are too large. The tables built from them
(in clean/) and the cached search results and predictions (in extensions/cache) go in, so that
"Restart kernel and Run All" works straight after unzipping.
"""
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "cs1090a_ms4_group77"
MAIN = "cs1090a_ms4_main_group77.ipynb"
STORED = ["model_table", "club_leagues", "transfers"]  # built from the raw files by extensions/common.py
CACHED = ["baseline", "all_inputs", "baseline_q10", "baseline_q90", "final", "lightgbm_search", "hgb_search",
          "mlp_search"]

files = [MAIN, "milestone2_data.ipynb", "requirements.txt", "README.md", "extensions/common.py",
         "clean/player_seasons.parquet"]

# The stored tables carry a fingerprint of the cleaned table they were built from
fingerprint = hashlib.md5((ROOT / "clean" / "player_seasons.parquet").read_bytes()).hexdigest()[:12]
files += [f"clean/{name}_{fingerprint}.parquet" for name in STORED]

# The cache can hold results for older versions of the table, so take the newest file of each kind
for name in CACHED:
    matches = [p for p in (ROOT / "extensions" / "cache").glob(f"{name}_*.parquet")
               if re.fullmatch(rf"{name}_[0-9a-f]{{12}}\.parquet", p.name)]
    if not matches:
        raise FileNotFoundError(f"no cached {name} result yet, run the main notebook once first")
    files.append(f"extensions/cache/{max(matches, key=lambda p: p.stat().st_mtime).name}")

out = ROOT / f"{NAME}.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name in files:
        z.write(ROOT / name, f"{NAME}/{name}")

print(f"{out.name}: {len(files)} files, {out.stat().st_size / 1e6:.1f} MB (the limit is 50 MB)")
for name in files:
    print(f"  {name}  {(ROOT / name).stat().st_size / 1e6:.2f} MB")
