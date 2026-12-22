#!/usr/bin/env python3
"""Regenerate weather.json for the Algeria weather tool from Open-Meteo.

Produces exactly the data-object shape documented in SCHEMA.md (the same
shape the weather page embeds). Standard library only, so it runs as-is
on GitHub Actions runners.

Safety: the new object is built and validated fully in memory first.
weather.json is replaced atomically only on complete success; on any
fetch or shape failure the script exits non-zero and leaves the previous
weather.json untouched. Weather numbers are never invented.
"""

import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.open-meteo.com/v1/forecast"
TIMEZONE = "Africa/Algiers"
USER_AGENT = "meteo-algerie-weather-updater/1.0 (github.com/algerie24h-stack/meteo-algerie)"

# 94 places in fixed order: 58 wilayas (official order), then the 36
# communes of Ain Defla wilaya. Index 43 = Ain Defla wilaya (default place).
# Coordinates must match SCHEMA.md verbatim; the page matches by index.
PLACES = [
    (27.8743, -0.2939), (36.1653, 1.3345), (33.8, 2.8651), (35.8754, 7.1135),
    (35.556, 6.1741), (36.7559, 5.0843), (34.8504, 5.728), (31.6167, -2.2167),
    (36.47, 2.8277), (36.3749, 3.902), (22.788, 5.5272), (35.4042, 8.1242),
    (34.8783, -1.315), (35.371, 1.317), (36.7118, 4.0459), (36.7323, 3.0875),
    (34.6728, 3.263), (36.821, 5.7635), (36.1911, 5.4137), (34.8303, 0.1517),
    (36.8762, 6.9092), (35.1899, -0.6309), (36.9, 7.7667), (36.4621, 7.4261),
    (36.365, 6.6147), (36.2642, 2.7539), (35.9312, 0.0892), (35.7089, 4.5372),
    (35.3966, 0.1403), (31.9493, 5.325), (35.6991, -0.6359), (33.6832, 1.0193),
    (26.4833, 8.4667), (36.0739, 4.7614), (36.7664, 3.4772), (36.7672, 8.3138),
    (27.6711, -8.1474), (35.6072, 1.8108), (33.3561, 6.8632), (35.4358, 7.1433),
    (36.2864, 7.9511), (36.5897, 2.4489), (36.4503, 6.2644), (36.264, 1.9679),
    (33.2667, -0.3167), (35.2975, -1.1404), (32.4909, 3.6735), (35.7373, 0.556),
    (29.2642, 0.2358), (21.3292, 0.9479), (34.43, 5.0614), (30.1331, -2.1661),
    (27.1968, 2.4791), (19.5736, 5.7681), (33.1108, 6.07), (24.5553, 9.485),
    (33.9514, 5.9222), (30.5756, 2.8842),
    (36.35152, 2.38014), (36.33229, 1.76336), (36.13369, 2.39823),
    (36.20953, 2.29743), (36.3473, 2.29144), (36.25582, 1.9763),
    (36.36228, 2.07316), (36.11042, 2.48411), (35.93285, 1.79354),
    (36.01861, 1.80909), (36.351, 2.17051), (36.19645, 2.21756),
    (36.09979, 2.18158), (36.35425, 2.50675), (36.18742, 1.91574),
    (36.17478, 2.07074), (36.08006, 1.98755), (36.2404, 2.4281),
    (36.27618, 1.65331), (36.35403, 1.85954), (36.21731, 1.70926),
    (35.98577, 1.92236), (36.30411, 2.39869), (36.08509, 1.74157),
    (36.4013, 2.37087), (36.25835, 2.22195), (36.35042, 1.95573),
    (36.31307, 2.23306), (36.14586, 2.53714), (36.03854, 2.35594),
    (36.23085, 1.82708), (36.26149, 2.14659), (36.37058, 1.61933),
    (35.98017, 2.18111), (36.15643, 1.6487), (36.14504, 1.81957),
]

# 13x13 map grid over Algeria, latitude outer loop, longitude inner loop.
GRID = [
    (round((20 + gi * 1.4) * 100) / 100, round((-8.4 + gj * 1.65) * 100) / 100)
    for gi in range(13)
    for gj in range(13)
]

MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless", "meteofrance_seamless"]

CURRENT_VARS = [
    ("temperature_2m", 10), ("apparent_temperature", 10),
    ("relative_humidity_2m", 1), ("weather_code", 1), ("is_day", 1),
    ("wind_speed_10m", 10), ("wind_direction_10m", 1),
    ("wind_gusts_10m", 10), ("pressure_msl", 1), ("cloud_cover", 1),
]
HOURLY_VARS = [
    ("temperature_2m", 10), ("apparent_temperature", 10),
    ("relative_humidity_2m", 1), ("precipitation_probability", 1),
    ("precipitation", 100), ("weather_code", 1), ("is_day", 1),
    ("wind_speed_10m", 10),
]
DAILY_VARS = [
    ("weather_code", 1), ("temperature_2m_max", 10),
    ("temperature_2m_min", 10), ("sunrise", None), ("sunset", None),
    ("precipitation_sum", 100), ("precipitation_probability_max", 1),
    ("wind_speed_10m_max", 10), ("wind_gusts_10m_max", 10),
    ("uv_index_max", 10),
]
MODEL_DAILY_VARS = [
    ("temperature_2m_max", 10), ("temperature_2m_min", 10),
    ("precipitation_sum", 100),
]
GRID_HOURLY_VARS = [
    ("cloud_cover", 1), ("precipitation", 100),
    ("precipitation_probability", 1), ("temperature_2m", 10),
]


class UpdateError(Exception):
    pass


def scale(value, factor):
    """round(value * factor) with JS Math.round semantics; null stays null."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UpdateError(f"non-numeric value from Open-Meteo: {value!r}")
    return math.floor(value * factor + 0.5)


def scale_array(values, factor, expected_len, what):
    if not isinstance(values, list) or len(values) != expected_len:
        got = len(values) if isinstance(values, list) else type(values).__name__
        raise UpdateError(f"{what}: expected {expected_len} values, got {got}")
    return [scale(v, factor) for v in values]


def sun_minutes(iso_local):
    """'2026-12-13T07:34' -> minutes since local midnight; null stays null."""
    if iso_local is None:
        return None
    try:
        hh = int(iso_local[11:13])
        mm = int(iso_local[14:16])
    except (TypeError, ValueError, IndexError):
        raise UpdateError(f"bad sunrise/sunset value: {iso_local!r}")
    return hh * 60 + mm


def fetch_json(url):
    """GET JSON with up to 6 retries on 429/5xx/network errors."""
    last_error = None
    for attempt in range(6):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code != 429 and exc.code < 500:
                raise UpdateError(f"Open-Meteo HTTP {exc.code} for {url}") from exc
        except (OSError, json.JSONDecodeError) as exc:
            # URLError, TimeoutError, connection resets, TLS errors, bad JSON
            last_error = exc
        if attempt < 5:
            time.sleep(min(60, 5 * (attempt + 1) ** 2))
    raise UpdateError(f"Open-Meteo request failed after 6 attempts: {last_error}")


def fetch_locations(coords, params, batch_size):
    """Fetch one forecast object per coordinate, batched, in request order."""
    results = []
    for start in range(0, len(coords), batch_size):
        batch = coords[start:start + batch_size]
        query = dict(params)
        query["latitude"] = ",".join(str(lat) for lat, _ in batch)
        query["longitude"] = ",".join(str(lon) for _, lon in batch)
        query["timezone"] = TIMEZONE
        url = API + "?" + urllib.parse.urlencode(query)
        data = fetch_json(url)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list) or len(data) != len(batch):
            raise UpdateError(
                f"Open-Meteo returned {len(data) if isinstance(data, list) else 'non-list'}"
                f" locations for a batch of {len(batch)}"
            )
        results.extend(data)
    return results


def build_snapshot():
    fetched_at = datetime.now(timezone.utc)

    # 1) Main forecast for the 94 places.
    main = fetch_locations(PLACES, {
        "current": ",".join(name for name, _ in CURRENT_VARS),
        "hourly": ",".join(name for name, _ in HOURLY_VARS),
        "daily": ",".join(name for name, _ in DAILY_VARS),
        "forecast_days": 14,
    }, batch_size=32)

    current_time = main[43].get("current", {}).get("time")
    if not isinstance(current_time, str) or len(current_time) < 13:
        raise UpdateError(f"missing current.time for place 43: {current_time!r}")
    start_date = current_time[:10]
    try:
        map_start_hour = int(current_time[11:13])
    except ValueError:
        raise UpdateError(f"bad current.time: {current_time!r}")
    if not 0 <= map_start_hour <= 23:
        raise UpdateError(f"mapStartHour out of range: {map_start_hour}")

    places = []
    for i, loc in enumerate(main):
        current = loc.get("current") or {}
        hourly = loc.get("hourly") or {}
        daily = loc.get("daily") or {}
        if (hourly.get("time") or [None])[0] != start_date + "T00:00":
            raise UpdateError(f"place {i}: hourly does not start at {start_date}T00:00")
        if (daily.get("time") or [None])[0] != start_date:
            raise UpdateError(f"place {i}: daily does not start at {start_date}")
        c = [scale(current.get(name), factor) for name, factor in CURRENT_VARS]
        h = [scale_array(hourly.get(name), factor, 336, f"place {i} hourly {name}")
             for name, factor in HOURLY_VARS]
        d = []
        for name, factor in DAILY_VARS:
            values = daily.get(name)
            if not isinstance(values, list) or len(values) != 14:
                raise UpdateError(f"place {i} daily {name}: expected 14 values")
            if factor is None:  # sunrise / sunset
                d.append([sun_minutes(v) for v in values])
            else:
                d.append([scale(v, factor) for v in values])
        places.append({"c": c, "h": h, "d": d, "m": None})

    # 2) Four-model daily comparison, first 7 days.
    models_data = fetch_locations(PLACES, {
        "daily": ",".join(name for name, _ in MODEL_DAILY_VARS),
        "models": ",".join(MODELS),
        "forecast_days": 7,
    }, batch_size=32)
    wanted_dates = [
        (datetime.strptime(start_date, "%Y-%m-%d") + timedelta(days=k))
        .strftime("%Y-%m-%d")
        for k in range(7)
    ]
    for i, loc in enumerate(models_data):
        daily = loc.get("daily") or {}
        times = daily.get("time") or []
        m = []
        for model in MODELS:
            entry = []
            for name, factor in MODEL_DAILY_VARS:
                values = daily.get(f"{name}_{model}")
                by_date = {}
                if isinstance(values, list):
                    for date, value in zip(times, values):
                        by_date[date] = value
                entry.append([scale(by_date.get(date), factor)
                              for date in wanted_dates])
            m.append(entry)
        places[i]["m"] = m

    # 3) Map grid, 72 hours from startDate + mapStartHour.
    grid_data = fetch_locations(GRID, {
        "hourly": ",".join(name for name, _ in GRID_HOURLY_VARS),
        "forecast_days": 5,
    }, batch_size=43)
    grid = []
    for i, loc in enumerate(grid_data):
        hourly = loc.get("hourly") or {}
        if (hourly.get("time") or [None])[0] != start_date + "T00:00":
            raise UpdateError(f"grid {i}: hourly does not start at {start_date}T00:00")
        lat, lon = GRID[i]
        entry = [lat, lon]
        for name, factor in GRID_HOURLY_VARS:
            values = hourly.get(name)
            if not isinstance(values, list) or len(values) < map_start_hour + 72:
                raise UpdateError(f"grid {i} hourly {name}: too few values")
            window = values[map_start_hour:map_start_hour + 72]
            entry.append([scale(v, factor) for v in window])
        grid.append(entry)

    snapshot = {
        "asOf": fetched_at.isoformat(),
        "currentTime": current_time,
        "startDate": start_date,
        "mapStartHour": map_start_hour,
        "places": places,
        "grid": grid,
    }
    validate(snapshot)
    return snapshot


def validate(snapshot):
    """Mirror the page's validation; raise UpdateError on any mismatch."""
    if len(snapshot["places"]) != 94:
        raise UpdateError("places must have exactly 94 entries")
    for i, place in enumerate(snapshot["places"]):
        if len(place["c"]) != 10:
            raise UpdateError(f"place {i}: c must have 10 values")
        if len(place["h"]) != 8 or any(len(a) != 336 for a in place["h"]):
            raise UpdateError(f"place {i}: h must be 8 arrays of 336")
        if len(place["d"]) != 10 or any(len(a) != 14 for a in place["d"]):
            raise UpdateError(f"place {i}: d must be 10 arrays of 14")
        if (len(place["m"]) != 4
                or any(len(e) != 3 or any(len(a) != 7 for a in e)
                       for e in place["m"])):
            raise UpdateError(f"place {i}: m must be 4 models x 3 arrays of 7")
    if len(snapshot["grid"]) != 169:
        raise UpdateError("grid must have exactly 169 entries")
    for i, entry in enumerate(snapshot["grid"]):
        if entry[0] != GRID[i][0] or entry[1] != GRID[i][1]:
            raise UpdateError(f"grid {i}: lat/lon mismatch")
        if len(entry) != 6 or any(len(a) != 72 for a in entry[2:]):
            raise UpdateError(f"grid {i}: must hold 4 arrays of 72")


def main():
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "weather.json")
    try:
        snapshot = build_snapshot()
    except UpdateError as exc:
        print(f"update failed, weather.json left untouched: {exc}",
              file=sys.stderr)
        return 1
    payload = json.dumps(snapshot, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
    tmp_path = out_path + ".tmp"
    with open(tmp_path, "wb") as fh:
        fh.write(payload)
    os.replace(tmp_path, out_path)
    print(f"weather.json updated: {len(payload)} bytes, "
          f"asOf {snapshot['asOf']}, currentTime {snapshot['currentTime']}, "
          f"Ain Defla {snapshot['places'][43]['c'][0] / 10}°C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
