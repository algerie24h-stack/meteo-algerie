# weather.json — schema for the Algeria weather tool (أداة الأحوال الجوية)

The page fetches this file from GitHub (raw.githubusercontent.com first, then
cdn.jsdelivr.net) on open and from the «تحديث الطقس الآن» button. The file must
contain **exactly one JSON object** with the shape below — the same shape as the
snapshot embedded in the page. An external script (GitHub Actions, hourly)
regenerates it from Open-Meteo; `weather.json` next to this file is a real
example (the snapshot embedded in the page on 2026-12-13, `asOf`
`2026-12-13T06:15:27.934698+00:00`, 905218 bytes compact).

## How the page validates and uses it

The fetched object is used only if **all** of these hold; otherwise the page
silently continues to the next route (jsDelivr → Open-Meteo → met.no → wttr.in
→ proxies), keeping whatever data is on screen:

- parses as JSON and is an object;
- `asOf` is a string parseable as a date, and **not older** than the timestamp
  of the snapshot currently in the page (equal is accepted);
- `currentTime` matches `YYYY-MM-DDTHH:MM…`, `startDate` equals its date part,
  `mapStartHour` equals its hour (integer 0–23);
- `places` has exactly 94 entries, each with `c` (10), `h` (8 arrays of 336),
  `d` (10 arrays of 14), `m` (4 models × 3 arrays of 7);
- `grid` has exactly 169 entries, each `[lat, lon, a72, b72, c72, d72]` with
  lat/lon matching the grid definition below;
- every numeric slot is a JSON number or `null` (no strings, no NaN).

When accepted, the object **replaces the embedded snapshot wholesale**: the
bulletin, search (94 places), model comparison and the 72-hour map all read
from it. The page displays `asOf` converted to Africa/Algiers time as the
"fetched at" time, and warns when it is more than 3 hours old.

## Scaling convention

To keep the file small, decimal values are stored as **integers**:
temperatures, wind speeds, gusts and UV ×10; precipitation amounts ×100.
Percentages, humidity, pressure, direction, weather codes and `is_day` are
stored unscaled (×1). Every value is `round(value × factor)`; `null` stays
`null`. The page divides by the same factor when reading. Do not clamp:
Open-Meteo occasionally returns tiny negative precipitation (e.g. −0.1 mm →
stored −10); the page shows it as-is, exactly as its own live refresh does.

## Top level

| field | type | meaning |
|---|---|---|
| `asOf` | string | When the data was fetched from Open-Meteo, ISO 8601 **with UTC offset** (e.g. `2026-12-13T06:15:27.934698+00:00` or `…Z`). Displayed in Africa/Algiers time; compared against the embedded snapshot's `asOf`. Set it to the moment the update script fetched the data. |
| `currentTime` | string | `YYYY-MM-DDTHH:MM` local time (Africa/Algiers, UTC+1) of the `current` block, taken verbatim from Open-Meteo `current.time` of place index 43 (Ain Defla wilaya). Minutes are normally `:00` or `:15`. |
| `startDate` | string | `YYYY-MM-DD`, the date part of `currentTime`. Day 0 of every hourly/daily array; hourly index `i` is `startDate + floor(i/24) days`, hour `i mod 24`. |
| `mapStartHour` | integer 0–23 | Hour part of `currentTime`. The map's 72 hours start at `startDate` + `mapStartHour`; grid arrays are sliced from the hourly forecast at that offset, and wilaya/commune map labels slice `h[0]` the same way. |
| `places` | array of 94 | One entry per place, in the fixed order in the table at the end (58 wilayas, then 36 Ain Defla communes). Names/coordinates are **not** in the file; the page holds them and matches by index. Index 43 (Ain Defla wilaya) is the default place. |
| `grid` | array of 169 | Map grid points, see below. |

## `places[i]`

### `c` — current conditions, array of 10 numbers (or null)

| idx | Open-Meteo `current` variable | stored | unit |
|---|---|---|---|
| 0 | `temperature_2m` | ×10 | °C |
| 1 | `apparent_temperature` | ×10 | °C |
| 2 | `relative_humidity_2m` | ×1 | % |
| 3 | `weather_code` | ×1 | WMO code |
| 4 | `is_day` | ×1 | 1 = day, 0 = night |
| 5 | `wind_speed_10m` | ×10 | km/h |
| 6 | `wind_direction_10m` | ×1 | degrees |
| 7 | `wind_gusts_10m` | ×10 | km/h |
| 8 | `pressure_msl` | ×1 | hPa |
| 9 | `cloud_cover` | ×1 | % |

### `h` — hourly forecast, 8 arrays of 336 (14 days × 24 h, from `startDate` 00:00 local)

| idx | Open-Meteo `hourly` variable | stored | unit |
|---|---|---|---|
| 0 | `temperature_2m` | ×10 | °C |
| 1 | `apparent_temperature` | ×10 | °C |
| 2 | `relative_humidity_2m` | ×1 | % |
| 3 | `precipitation_probability` | ×1 | % |
| 4 | `precipitation` | ×100 | mm |
| 5 | `weather_code` | ×1 | WMO code |
| 6 | `is_day` | ×1 | 1/0 |
| 7 | `wind_speed_10m` | ×10 | km/h |

### `d` — daily forecast, 10 arrays of 14 (from `startDate`)

| idx | Open-Meteo `daily` variable | stored | unit |
|---|---|---|---|
| 0 | `weather_code` | ×1 | WMO code |
| 1 | `temperature_2m_max` | ×10 | °C |
| 2 | `temperature_2m_min` | ×10 | °C |
| 3 | `sunrise` | minutes since local midnight | e.g. `07:34` → 454 |
| 4 | `sunset` | minutes since local midnight | e.g. `17:51` → 1071 |
| 5 | `precipitation_sum` | ×100 | mm |
| 6 | `precipitation_probability_max` | ×1 | % |
| 7 | `wind_speed_10m_max` | ×10 | km/h |
| 8 | `wind_gusts_10m_max` | ×10 | km/h |
| 9 | `uv_index_max` | ×10 | UV index |

### `m` — 4-model comparison, 4 entries × 3 arrays of 7 (first 7 days)

Model order is fixed: `m[0]` = `ecmwf_ifs025` (ECMWF), `m[1]` =
`gfs_seamless` (GFS), `m[2]` = `icon_seamless` (ICON), `m[3]` =
`meteofrance_seamless` (Météo-France). Each entry is
`[temperature_2m_max ×10, temperature_2m_min ×10, precipitation_sum ×100]`,
each an array of 7 daily values starting at `startDate`. A model that does
not cover all 7 days yields `null` for the missing days (Météo-France
commonly covers only ~4 days, so `m[3][*][4..6]` are often `null`); keep the
arrays at length 7 with `null`s, never shorten them.

## `grid` — map grid, 169 points

13 × 13 lattice over Algeria. Point order: latitude outer loop, longitude
inner loop — index `gi*13 + gj` for `gi, gj` in 0..12, with

- `lat = round((20 + gi*1.4) * 100) / 100` → 20.0, 21.4, 22.8, 24.2, 25.6,
  27.0, 28.4, 29.8, 31.2, 32.6, 34.0, 35.4, 36.8
- `lon = round((-8.4 + gj*1.65) * 100) / 100` → −8.4, −6.75, −5.1, −3.45,
  −1.8, −0.15, 1.5, 3.15, 4.8, 6.45, 8.1, 9.75, 11.4

Each entry is `[lat, lon, cloud, precip, precipProb, temp]`, where the four
arrays hold **72 hourly values** starting at `startDate` + `mapStartHour`
(i.e. `hourly[mapStartHour : mapStartHour+72]` of a 5-day hourly forecast):

| idx | content | stored | unit |
|---|---|---|---|
| 0 | latitude | as-is | degrees |
| 1 | longitude | as-is | degrees |
| 2 | `cloud_cover` | ×1 | % |
| 3 | `precipitation` | ×100 | mm |
| 4 | `precipitation_probability` | ×1 | % |
| 5 | `temperature_2m` | ×10 | °C |

## How to produce it from Open-Meteo (what the page itself does)

All requests go to `https://api.open-meteo.com/v1/forecast` with
`timezone=Africa%2FAlgiers`, comma-separated `latitude=` / `longitude=` lists
(multi-location; the response is a JSON array in request order). The page
batches 32 places / 43 grid points per request and retries up to 3 times on
429/5xx/network errors; an update script should do the same. Three request
families:

1. **Main** (94 place coordinates, batches of 32):
   `current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day,wind_speed_10m,wind_direction_10m,wind_gusts_10m,pressure_msl,cloud_cover`
   `&hourly=temperature_2m,apparent_temperature,relative_humidity_2m,precipitation_probability,precipitation,weather_code,is_day,wind_speed_10m`
   `&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,wind_gusts_10m_max,uv_index_max`
   `&forecast_days=14`
   → fills `c`, `h`, `d`. `currentTime` = `current.time` of place 43;
   `startDate`/`mapStartHour` derive from it. Sanity: `hourly.time[0]` must
   be `startDateT00:00`, hourly arrays length 336, daily length 14.
2. **Models** (same 94 coordinates, batches of 32):
   `daily=temperature_2m_max,temperature_2m_min,precipitation_sum`
   `&models=ecmwf_ifs025,gfs_seamless,icon_seamless,meteofrance_seamless`
   `&forecast_days=7`
   → response daily keys are suffixed per model
   (`temperature_2m_max_ecmwf_ifs025`, …); fills `m` in the model order above.
3. **Grid** (169 grid coordinates, batches of 43):
   `hourly=cloud_cover,precipitation,precipitation_probability,temperature_2m`
   `&forecast_days=5`
   → slice `[mapStartHour : mapStartHour+72]` of each hourly array; fills
   `grid`. Sanity: `hourly.time[0]` must be `startDateT00:00`.

Then set `asOf` to the fetch instant (ISO 8601 with offset) and write the
object as compact JSON. If any request family fails or a shape check fails,
**do not overwrite** the previous `weather.json` — the page would reject a
malformed file anyway and fall back to older routes, but keeping the last
good file preserves the freshest usable data.

## The 94 places, in `places` order

Coordinates are the exact query points; reuse them verbatim so the data
matches what the page labels. Wilayas carry a display `tier` in the page
(not needed by the update script).

| index | name | kind | latitude | longitude |
|---|---|---|---|---|
| 0 | أدرار | wilaya | 27.8743 | -0.2939 |
| 1 | الشلف | wilaya | 36.1653 | 1.3345 |
| 2 | الأغواط | wilaya | 33.8 | 2.8651 |
| 3 | أم البواقي | wilaya | 35.8754 | 7.1135 |
| 4 | باتنة | wilaya | 35.556 | 6.1741 |
| 5 | بجاية | wilaya | 36.7559 | 5.0843 |
| 6 | بسكرة | wilaya | 34.8504 | 5.728 |
| 7 | بشار | wilaya | 31.6167 | -2.2167 |
| 8 | البليدة | wilaya | 36.47 | 2.8277 |
| 9 | البويرة | wilaya | 36.3749 | 3.902 |
| 10 | تمنراست | wilaya | 22.788 | 5.5272 |
| 11 | تبسة | wilaya | 35.4042 | 8.1242 |
| 12 | تلمسان | wilaya | 34.8783 | -1.315 |
| 13 | تيارت | wilaya | 35.371 | 1.317 |
| 14 | تيزي وزو | wilaya | 36.7118 | 4.0459 |
| 15 | الجزائر | wilaya | 36.7323 | 3.0875 |
| 16 | الجلفة | wilaya | 34.6728 | 3.263 |
| 17 | جيجل | wilaya | 36.821 | 5.7635 |
| 18 | سطيف | wilaya | 36.1911 | 5.4137 |
| 19 | سعيدة | wilaya | 34.8303 | 0.1517 |
| 20 | سكيكدة | wilaya | 36.8762 | 6.9092 |
| 21 | سيدي بلعباس | wilaya | 35.1899 | -0.6309 |
| 22 | عنابة | wilaya | 36.9 | 7.7667 |
| 23 | قالمة | wilaya | 36.4621 | 7.4261 |
| 24 | قسنطينة | wilaya | 36.365 | 6.6147 |
| 25 | المدية | wilaya | 36.2642 | 2.7539 |
| 26 | مستغانم | wilaya | 35.9312 | 0.0892 |
| 27 | المسيلة | wilaya | 35.7089 | 4.5372 |
| 28 | معسكر | wilaya | 35.3966 | 0.1403 |
| 29 | ورقلة | wilaya | 31.9493 | 5.325 |
| 30 | وهران | wilaya | 35.6991 | -0.6359 |
| 31 | البيض | wilaya | 33.6832 | 1.0193 |
| 32 | إليزي | wilaya | 26.4833 | 8.4667 |
| 33 | برج بوعريريج | wilaya | 36.0739 | 4.7614 |
| 34 | بومرداس | wilaya | 36.7664 | 3.4772 |
| 35 | الطارف | wilaya | 36.7672 | 8.3138 |
| 36 | تندوف | wilaya | 27.6711 | -8.1474 |
| 37 | تيسمسيلت | wilaya | 35.6072 | 1.8108 |
| 38 | الوادي | wilaya | 33.3561 | 6.8632 |
| 39 | خنشلة | wilaya | 35.4358 | 7.1433 |
| 40 | سوق أهراس | wilaya | 36.2864 | 7.9511 |
| 41 | تيبازة | wilaya | 36.5897 | 2.4489 |
| 42 | ميلة | wilaya | 36.4503 | 6.2644 |
| 43 | عين الدفلى | wilaya | 36.264 | 1.9679 |
| 44 | النعامة | wilaya | 33.2667 | -0.3167 |
| 45 | عين تموشنت | wilaya | 35.2975 | -1.1404 |
| 46 | غرداية | wilaya | 32.4909 | 3.6735 |
| 47 | غليزان | wilaya | 35.7373 | 0.556 |
| 48 | تيميمون | wilaya | 29.2642 | 0.2358 |
| 49 | برج باجي مختار | wilaya | 21.3292 | 0.9479 |
| 50 | أولاد جلال | wilaya | 34.43 | 5.0614 |
| 51 | بني عباس | wilaya | 30.1331 | -2.1661 |
| 52 | عين صالح | wilaya | 27.1968 | 2.4791 |
| 53 | عين قزام | wilaya | 19.5736 | 5.7681 |
| 54 | تقرت | wilaya | 33.1108 | 6.07 |
| 55 | جانت | wilaya | 24.5553 | 9.485 |
| 56 | المغير | wilaya | 33.9514 | 5.9222 |
| 57 | المنيعة | wilaya | 30.5756 | 2.8842 |
| 58 | عين بنيان | commune (Ain Defla) | 36.35152 | 2.38014 |
| 59 | عين بويحيى | commune (Ain Defla) | 36.33229 | 1.76336 |
| 60 | عين الأشياخ | commune (Ain Defla) | 36.13369 | 2.39823 |
| 61 | عين السلطان | commune (Ain Defla) | 36.20953 | 2.29743 |
| 62 | عين التركي | commune (Ain Defla) | 36.3473 | 2.29144 |
| 63 | عين الدفلى | commune (Ain Defla) | 36.25582 | 1.9763 |
| 64 | عريب | commune (Ain Defla) | 36.36228 | 2.07316 |
| 65 | بربوش | commune (Ain Defla) | 36.11042 | 2.48411 |
| 66 | البطحية | commune (Ain Defla) | 35.93285 | 1.79354 |
| 67 | بلعاص | commune (Ain Defla) | 36.01861 | 1.80909 |
| 68 | بن علال | commune (Ain Defla) | 36.351 | 2.17051 |
| 69 | بئر ولد خليفة | commune (Ain Defla) | 36.19645 | 2.21756 |
| 70 | برج الأمير خالد | commune (Ain Defla) | 36.09979 | 2.18158 |
| 71 | بومدفع | commune (Ain Defla) | 36.35425 | 2.50675 |
| 72 | بوراشد | commune (Ain Defla) | 36.18742 | 1.91574 |
| 73 | جليدة | commune (Ain Defla) | 36.17478 | 2.07074 |
| 74 | جمعة أولاد الشيخ | commune (Ain Defla) | 36.08006 | 1.98755 |
| 75 | جندل | commune (Ain Defla) | 36.2404 | 2.4281 |
| 76 | العبادية | commune (Ain Defla) | 36.27618 | 1.65331 |
| 77 | العامرة | commune (Ain Defla) | 36.35403 | 1.85954 |
| 78 | العطاف | commune (Ain Defla) | 36.21731 | 1.70926 |
| 79 | الحسنية | commune (Ain Defla) | 35.98577 | 1.92236 |
| 80 | الحسينية | commune (Ain Defla) | 36.30411 | 2.39869 |
| 81 | الماين | commune (Ain Defla) | 36.08509 | 1.74157 |
| 82 | حمام ريغة | commune (Ain Defla) | 36.4013 | 2.37087 |
| 83 | خميس مليانة | commune (Ain Defla) | 36.25835 | 2.22195 |
| 84 | المخاطرية | commune (Ain Defla) | 36.35042 | 1.95573 |
| 85 | مليانة | commune (Ain Defla) | 36.31307 | 2.23306 |
| 86 | وادي الشرفة | commune (Ain Defla) | 36.14586 | 2.53714 |
| 87 | وادي الجمعة | commune (Ain Defla) | 36.03854 | 2.35594 |
| 88 | الروينة | commune (Ain Defla) | 36.23085 | 1.82708 |
| 89 | سيدي لخضر | commune (Ain Defla) | 36.26149 | 2.14659 |
| 90 | تاشتة زقاغة | commune (Ain Defla) | 36.37058 | 1.61933 |
| 91 | طارق بن زياد | commune (Ain Defla) | 35.98017 | 2.18111 |
| 92 | تبركانين | commune (Ain Defla) | 36.15643 | 1.6487 |
| 93 | زدين | commune (Ain Defla) | 36.14504 | 1.81957 |