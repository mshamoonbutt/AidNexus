# Data

- `orgs.json`: real organisations in several countries, but **capacities and locations are
  illustrative**. No phone numbers; nothing is ever sent to them. They are not partners.
- `zones.geojson`: real crises, each with the date, the source and a link to it. The **outlines are
  approximate and drawn by us**, not official boundaries. Some are past disasters kept as demo
  examples. Add an area only with a source. Live natural-disaster alerts come from GDACS at run time.
- `districts.json`: approximate centres of Pakistani districts; only used as an offline fallback
  when the geocoder cannot be reached.
- `river_points.json`: points on river channels that return real discharge from the
  Open-Meteo Flood API (each was tested; points off the channel return zero).
- `demo/`: pictures for the demo requests, **made with AI**, not real photos. Each one says so on the picture.
