"""Fetch raw JSON from OpenLigaDB. Same logic as notebooks/01_extraction.ipynb, plus retries."""
import json
import logging
import time

import requests

from src.config import FIRST_SEASON, LAST_SEASON, LEAGUES, RAW_DIR

BASE_URL = "https://api.openligadb.de"
ENDPOINTS = {"getmatchdata": "matches", "getbltable": "tables"}
log = logging.getLogger(__name__)


def get_json(path, retries=3):
    """One API call with retries and a 1 second pause. Returns None if every try fails."""
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(f"{BASE_URL}/{path}", timeout=30)
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as error:
            log.warning("Attempt %s failed for %s: %s", attempt, path, error)
        finally:
            time.sleep(1)
    return None


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def fetch_missing(last_season=LAST_SEASON):
    """Download every league-season file that is not cached yet."""
    changed, failed = set(), []
    for endpoint, folder in ENDPOINTS.items():
        for league in LEAGUES:
            for season in range(FIRST_SEASON, last_season + 1):
                target = RAW_DIR / folder / f"{league}_{season}.json"
                if target.exists():
                    continue
                data = get_json(f"{endpoint}/{league}/{season}")
                if data:
                    _save(target, data)
                    changed.add((league, season))
                else:
                    failed.append(f"{endpoint}/{league}/{season}")
    if failed:
        raise RuntimeError(f"Extraction failed for: {failed}")
    return changed


def refresh_unfinished():
    """Incremental mode: re-fetch only matchdays that are unfinished or edited.
    Seasons where every match is finished are skipped."""
    changed = set()
    for file in sorted((RAW_DIR / "matches").glob("*.json")):
        league, season = file.stem.split("_")
        matches = json.loads(file.read_text(encoding="utf-8"))
        if all(m["matchIsFinished"] for m in matches):
            continue
        by_day = {}
        for m in matches:
            by_day.setdefault(m["group"]["groupOrderID"], []).append(m)
        for day, games in by_day.items():
            stored = max(m["lastUpdateDateTime"] or "" for m in games)
            remote = get_json(f"getlastchangedate/{league}/{season}/{day}")
            unfinished = not all(m["matchIsFinished"] for m in games)
            if unfinished or (remote and remote[:19] != stored[:19]):
                fresh = get_json(f"getmatchdata/{league}/{season}/{day}")
                if fresh and fresh != games:
                    by_day[day] = fresh
                    changed.add((league, int(season)))
        if (league, int(season)) in changed:
            _save(file, [m for games in by_day.values() for m in games])
            table = get_json(f"getbltable/{league}/{season}")
            if table:
                _save(RAW_DIR / "tables" / file.name, table)
    return changed
