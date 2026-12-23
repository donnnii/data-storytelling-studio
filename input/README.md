# input/ — put your source material here

The agent reads everything in this folder (recursively) and **never modifies it**.
Drop files directly here, or organize them in subfolders (e.g. `input/2025/`, `input/maps/`).

## Supported data formats

| Type | Extensions | Notes |
|---|---|---|
| Spreadsheets | `.xlsx`, `.xlsm`, `.xls`, `.ods` | Every sheet is read. Multi-row headers, footnotes and total rows are detected/flagged. |
| Delimited text | `.csv`, `.tsv`, `.txt` | Encoding, delimiter (`;` `,` tab `|`) and decimal commas are auto-detected. |
| JSON | `.json`, `.jsonl`, `.ndjson` | Arrays of records, nested objects, or newline-delimited JSON. |
| GeoJSON | `.geojson` (or `.json` with FeatureCollection) | WGS84 lon/lat, Polygon/MultiPolygon; join keys and geometry validity are checked. A map panel is built only when a GeoJSON is supplied. |
| Parquet | `.parquet` | Columnar data; needs `pyarrow`. |
| SQLite | `.sqlite`, `.db` | Every table is profiled. |
| Word manuscript | `.docx` | Text, every table, and embedded figures are extracted (`scripts/extract_docx.py`); captions and draft placeholders are detected. Needs `python-docx`. Legacy `.doc` → save as `.docx` first. |

Other files (PDF reports, methodology notes, images, logos) are welcome too as context/assets.
For a Word full of tables and figures, the agent will profile and extract it, then shortlist the
3–5 most interesting findings and confirm that résumé with you before building the dashboard and PDF.

Password-protected workbooks and Excel temp files (`~$*.xlsx`) cannot be read — remove protection
or export to `.xlsx` first.

## What makes a great drop

- **The cleanest file you have** (raw exports are fine — the profile step will surface issues).
- **A short brief** — copy `brief.example.md` → `brief.md` and fill in what matters. Everything is
  optional; the agent will ask at most a few questions or use sensible defaults.
- **A GeoJSON** if the story is geographic; include a property (name/code) that matches your data.
- **Brand assets** (optional): logo (SVG/PNG with transparent background), hex colors, font names.
- **A preferred UI style** — the agent offers four styles (Editorial Bento, Clean SaaS Light, Dark
  Analytics, Neo-Brutalist Editorial) with Dribbble references; pick one or leave it to the agent.

## Tips

- Multiple sheets or files are fine. If the data is huge or offers many possible stories, the
  agent will explore first, propose **3–5 most interesting highlights** (a “résumé” of the data)
  and ask you to confirm before building.
- Keep one project's data together (use subfolders and mention which one to use in your prompt if
  you store several projects in `input/`).
- Don't put passwords or secrets in these files. Remove personal/sensitive columns you don't want
  used in charts or copy.
- The agent writes profile reports, deliverables, and all other generated files under `output/`
  — this `input/` folder is treated as read-only.
