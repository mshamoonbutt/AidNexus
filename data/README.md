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
- `demo/`: pictures for the demo requests. Most are **made with AI** and say so on the picture. Two are real photos,
  used as examples and not taken for these requests, cropped, with the credit on the picture:
  `school_before.jpg` by [Hla.bashbash](https://commons.wikimedia.org/wiki/Special:Redirect/page/161080116), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
  `collapse_before.jpg` by [China News Service](https://commons.wikimedia.org/w/index.php?curid=163104882), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
