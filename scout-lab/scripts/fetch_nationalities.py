"""Refresh the compact player-ID to citizenship-list cache from profile data.

Run from the repository root. Existing cached entries are preserved, so interrupted
or incremental refreshes only request profiles that are still missing.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import time

import requests


APP = Path(__file__).resolve().parent.parent
PLAYERS = APP / "static" / "json" / "players.json"
CACHE = Path(__file__).with_name("player_nationalities.json")
API = "https://transfermarkt-api.fly.dev/players/{}/profile"


def fetch(player_id):
    for attempt in range(3):
        try:
            response = requests.get(API.format(player_id), timeout=30)
            response.raise_for_status()
            values = response.json().get("citizenship") or []
            values = list(dict.fromkeys(v.strip() for v in values if v.strip()))
            return str(player_id), values, None
        except Exception as error:
            if attempt == 2:
                return str(player_id), [], str(error)
            time.sleep(1.5 * (attempt + 1))


def main():
    players = json.loads(PLAYERS.read_text(encoding="utf-8"))
    cached = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    missing = [player_id for player_id in players["id"] if str(player_id) not in cached]
    print(f"{len(cached):,} cached; fetching {len(missing):,}", flush=True)

    failures = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch, player_id) for player_id in missing]
        for index, future in enumerate(as_completed(futures), 1):
            player_id, values, error = future.result()
            if values:
                cached[player_id] = values
            else:
                failures.append((player_id, error))
            if index % 100 == 0:
                CACHE.write_text(
                    json.dumps(cached, separators=(",", ":"), ensure_ascii=False, sort_keys=True),
                    encoding="utf-8",
                )
                print(f"{index:,}/{len(missing):,}", flush=True)

    CACHE.write_text(
        json.dumps(cached, separators=(",", ":"), ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    multi = sum(len(values) > 1 for values in cached.values())
    print(f"{len(cached):,} cached; {multi:,} multi-national; {len(failures):,} failed")
    if failures:
        print("Failed IDs:", ", ".join(player_id for player_id, _ in failures))


if __name__ == "__main__":
    main()
