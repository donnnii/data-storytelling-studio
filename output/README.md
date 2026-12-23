# output/ — finished deliverables

Each story gets its own folder here, named in lowercase kebab-case from the topic or main input
file, e.g. `output/regional-solar-2025/`.

```text
output/<project-slug>/
├── dashboard.html          ← interactive dashboard: open in any browser (offline, no server)
├── dashboard.pdf           ← static one-page PDF, exact page size, backgrounds on, ready to print/share
├── dashboard-print.html    ← static source of the PDF (HTML + CSS + inline SVG, no JavaScript)
├── dashboard.png           ← optional 300 DPI image (A4 = 2480 × 3508 px)
├── README.md               ← what this is, how to open/edit/print, sources, caveats
├── data/
│   ├── brief.md            ← agreed audience, question, chosen UI style, constraints
│   ├── highlights.md       ← curated 3–5 highlights confirmed with you (for large datasets)
│   ├── story-plan.md       ← story spine: panels, evidence, visuals
│   ├── claims.md           ← every claim → number → source cell/query → where used
│   ├── profile.md          ← data profile, quality flags, metric definitions, cleaning log
│   ├── story.json          ← SINGLE SOURCE OF TRUTH: numbers, copy, chart specs (both outputs use it)
│   └── clean/              ← tidy CSV tables produced by the build script
├── scripts/                ← project build scripts so the outputs can be regenerated
├── assets/                 ← vendored D3, logos, images, simplified GeoJSON
└── build/verify/           ← verification report + review screenshots (after verify_outputs.py)
```

## How to open

- **Interactive dashboard:** double-click `dashboard.html` (Chrome, Edge, Firefox, Safari). No
  internet needed. To share it, zip the whole project folder so `assets/vendor/d3.v7.min.js`
  travels with `dashboard.html`. The PDF button in the dashboard opens `dashboard.pdf`.
- **Static PDF:** send `dashboard.pdf` to the printer, or open `dashboard-print.html` in Chrome →
  Print → paper size = page size → margins **None** → **Background graphics ON** → Scale 100%.

## Regenerating

Ask your agent to “rebuild and re-verify `output/<project>/`”, or run from the studio root:

```bash
python output/<project>/scripts/build_story_data.py
python output/<project>/scripts/build_dashboard.py
python output/<project>/scripts/build_dashboard_print.py
python scripts/export_print.py output/<project>/dashboard-print.html --out-dir output/<project> --name dashboard --png --pdf
python scripts/verify_outputs.py output/<project> --screenshots
```

Old project folders can be deleted or archived freely; each one is self-contained.

## Sample

Project folders in `output/` (such as a worked example built from a Word manuscript) are local
deliverables and are **not tracked in git** — only this guide is. Build your own with the steps
above; `verify_outputs.py` will check it for you.
