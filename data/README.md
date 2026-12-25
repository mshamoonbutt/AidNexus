# Data

- `orgs.json`: real organisations in several countries, but **capacities and locations are
  illustrative**. No phone numbers; nothing is ever sent to them. They are not partners.
- `zones.geojson`: crisis zones an authority has declared (flood, conflict, wildfire, earthquake, storm). **Hand-drawn boxes**
  for the demo, not official boundaries. Live natural-disaster alerts come from GDACS at run time.
- `districts.json`: approximate centres of Pakistani districts; only used as an offline fallback
  when the geocoder cannot be reached.
- `river_points.json`: points on river channels that return real discharge from the
  Open-Meteo Flood API (each was tested; points off the channel return zero).
