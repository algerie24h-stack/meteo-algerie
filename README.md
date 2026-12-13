# meteo-algerie

Weather data for the Algeria weather tool («أداة الأحوال الجوية») by
**الإعلامي عبد النور عباس** (Abdenour Abbas).

`weather.json` holds hourly forecasts for the 58 Algerian wilayas and the
36 communes of Aïn Defla wilaya, a 4-model comparison, and a 72-hour
cloud/rain map grid. Data comes from [Open-Meteo](https://open-meteo.com/)
and is refreshed **every hour** by GitHub Actions
(`.github/workflows/update-weather.yml` runs `update_weather.py` and commits
the fresh file).

The weather page fetches this file directly, so it always shows fresh data
without being republished:

- https://raw.githubusercontent.com/algerie24h-stack/meteo-algerie/main/weather.json
- https://cdn.jsdelivr.net/gh/algerie24h-stack/meteo-algerie@main/weather.json
