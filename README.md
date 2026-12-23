# Data Visualization & Interactive Dashboard Studio

A portable, self-contained workspace that turns raw data — Excel, CSV, JSON, GeoJSON, a Word
manuscript — into **two finished products** from one verified data bundle:

1. **Interactive dashboard** (`dashboard.html`) — one compact, curated page with data storytelling
   baked into its titles and microcopy: KPI strip, 3–4 panels, inline toggles, hover/focus
   tooltips, a small simulation, and three takeaways. Opens offline in any browser.
2. **Static one-page PDF** (`dashboard.pdf`) — a dense, print-ready A4 summary of the same story
   with the same numbers (exported from `dashboard-print.html`, HTML + CSS + inline SVG, no
   JavaScript).

The design rule is **“chef, not warteg”**: a tasting menu, not every dish on the counter. Minimal
surface, dense substance — a few carefully chosen numbers and charts that each earn their place,
instead of a long deck or an infographic stuffed with everything.

No installation into your coding agent is required: the instructions live in this folder
(`SKILL.md`), and libraries are bundled locally. Open the folder with your agent and point it at
`SKILL.md`.

---

## Quick start (3 steps)

1. **Drop your material into `input/`**
   - Data: `.xlsx / .xlsm / .xls`, `.csv / .tsv`, `.json / .jsonl`, `.geojson`, `.parquet`, `.ods`,
     `.sqlite`, `.docx` (Word manuscript with tables and figures)
   - Optional: `brief.md` (audience, goal, language, tone — see `input/brief.example.md`)
   - Optional: GeoJSON map file (a map is used only if you supply one)
2. **Open this folder in your coding agent** and ask:

   > Read `SKILL.md` in this folder and build the dashboard from the files in `input/`.
   > Audience: local policymakers. Goal: show where solar growth is stalling.
   > Language: English.

   The agent will profile your data, propose **3–5 highlights** to confirm (the “résumé” of the
   data), and **ask you to pick one of four dashboard UI styles** (Editorial Bento, Clean SaaS
   Light, Dark Analytics, Neo-Brutalist Editorial — each with a Dribbble reference). If you have
   no preference, it proceeds with **Editorial Bento** (cool slate canvas, rounded white bento
   tiles, Palatino headlines, cobalt/emerald/amber accents — the PDF mirrors the same palette).
3. **Collect your results in `output/<project-name>/`**
   - `dashboard.html` — open in a browser (double-click; no server needed)
   - `dashboard.pdf` — the static one-page summary, ready to print or share (A4 portrait default)
   - `dashboard-print.html` — static source of the PDF; edit and re-export any time
   - `data/story.json`, `data/claims.md`, `data/highlights.md`, `README.md` — single source of
     truth, audit trail, how-to
   - `build/verify/` — screenshots and the automated verification report

---

## What the studio does

| Stage | What happens |
|---|---|
| **Profile** | Reads every sheet/file (including Word manuscripts with tables, captions and figures), reports types, missingness, ranges, duplicates, GeoJSON validity, join keys |
| **Curate** | Finds the story; for big or messy data it shortlists the 3–5 most interesting points, says what it leaves out, and asks you to confirm before building |
| **Style pick** | Offers 4 curated dashboard styles with Dribbble references; applies your choice consistently (the PDF always stays light/ink-friendly) |
| **Copy** | Headline claim, standfirst, panel claim titles, one-line insight under each chart, takeaways, tooltips, slider labels, caveats |
| **Data bundle** | One verified `data/story.json` (+ tidy CSVs) feeds **both** outputs, so the numbers can never disagree |
| **Dashboard** | KPI strip, 4-panel bento grid, toggles (trend/contribution, classes/shares, top-10/top-5), tooltips on hover/focus/tap, a two-slider scenario simulation, dark takeaways strip; offline D3, responsive, keyboard-accessible |
| **Static PDF** | One dense A4 page: masthead, KPI strip, hero chart + dark insight panel, supporting charts, closing pull-quote, source/caveat footer; exported to exact-size PDF (+ optional 300 DPI PNG) |
| **Verify** | Headless-browser checks: offline, no console errors, charts rendered and labelled, toggles work, no overflow at 1440×900 and 390×844, print page box (1 page, nothing clipped, no text < 7 pt), PDF page count/size, PNG resolution; screenshots for review |

Read `SKILL.md` for the full workflow. Deep-dive references live in `references/`:
`dashboard-design.md` (styles, layout, density budget, chart chooser, interaction patterns),
`storytelling-copy.md` (curation checkpoint, copy slots, microcopy, QA), `delivery-and-qa.md`
(offline HTML/D3 patterns, print CSS, export, verification), `data-preparation.md` (formats,
cleaning, metrics, GeoJSON, Word manuscripts).

---

## The two outputs

| | Interactive dashboard (`dashboard.html`) | Static PDF (`dashboard.pdf`) |
|---|---|---|
| Job | Explore and test “what if” | Read, print, share |
| Surface | One compact page: ≤ 5 KPIs · 4 panels · 3 takeaways · target ≤ ~1.5 desktop viewports | One dense A4 page, mirroring the same story |
| Interaction | Segmented view toggles, top-N toggle, tooltips, two-slider scenario model, PDF download | None — pure HTML + CSS + inline SVG, zero JavaScript |
| Tech | Vanilla JS + D3 v7 (vendored locally), inline JSON, system fonts | Static HTML + CSS + inline SVG (`scripts/chart_svg.py`), exact `.page` box |

**Density budget:** at 1440×900 the dashboard should stay around 1,150–1,450 px tall (~1.5
viewports). One number appears once as a headline. When a confirmed highlight doesn’t fit, it goes
to `data/clean/`, the PDF footnote or the takeaways — never into a fifth panel.

---

## Example prompts

- “Read SKILL.md. Use `input/sales_2019-2025.xlsx`. Audience: regional managers. Make the dashboard and the A4 PDF.”
- “Read SKILL.md and use the files in input/. The data is big — first show me the most interesting points you’d feature, then build after I confirm.”
- “Use my GeoJSON in `input/regions.geojson` for one map panel.”
- “Make it in Bahasa Indonesia, with our brand colors (attached `input/brand/`), PDF size A4 portrait.”
- “Give me style option 3 (Dark Analytics) for the dashboard; keep the PDF light.”
- “Update the dashboard: 2025 data is now in `input/data_v2.xlsx`; rebuild and re-verify.”

---

## Folder map

```text
00 DATA STORYTELLING/
├── README.md                  ← you are here (human quickstart)
├── SKILL.md                   ← the agent playbook (read this first in any agent)
├── requirements.txt           ← optional Python packages for a fresh machine
├── input/                     ← YOUR DATA GOES HERE (read-only for the agent)
│   ├── README.md
│   └── brief.example.md       ← copy to brief.md and fill in (optional)
├── output/                    ← finished projects appear here, one folder per story
│   └── README.md              ← (local input/output materials are git-ignored; only these guides are committed)
├── references/                ← detailed guidance the agent loads as needed
│   ├── dashboard-design.md        4 UI styles + tokens, Editorial Bento layout, density budget, charts, interactions, colour, maps, a11y
│   ├── storytelling-copy.md       résumé checkpoint, story spine, copy slots, microcopy, alt text/ARIA, QA
│   ├── delivery-and-qa.md         project pipeline, D3 patterns, A4 print CSS, chart_svg helpers, export, verification
│   └── data-preparation.md        formats (incl. .docx), profiling, cleaning, metric definitions, GeoJSON prep
├── templates/
│   ├── dashboard.html             working fictional sample: Editorial Bento dashboard with every interaction pattern
│   └── dashboard-print.html       working fictional sample: A4 static one-page PDF source (HTML + CSS + inline SVG, no JS)
├── scripts/
│   ├── check_env.py               verify this machine is ready
│   ├── profile_data.py            profile any supported input (incl. .docx) → Markdown + JSON
│   ├── extract_docx.py            Word manuscript → text, tables (JSON/CSV), figures
│   ├── chart_svg.py               static SVG bar/line/diverging/choropleth + KPI helpers for the PDF
│   ├── export_print.py            dashboard-print.html → exact-size dashboard.pdf + 300 DPI PNG
│   ├── verify_outputs.py          automated checks + review screenshots
│   └── _browser.py                shared Chrome/Edge launcher
└── assets/vendor/             ← bundled D3 v7 (offline-safe)
```

---

## Requirements

The studio works best with **Python 3.10+** and a local **Chrome, Edge, or Chromium** browser.
Everything else is bundled.

```bash
python scripts/check_env.py          # shows what is installed and what is missing
pip install -r requirements.txt      # only if the check reports missing packages
```

- **Data profiling/cleaning:** `pandas`, `numpy`, `openpyxl` (xlsx), `xlrd` (xls), `pyarrow` (parquet),
  optional `python-docx` (Word manuscripts), optional `geopandas` + `shapely` (GeoJSON validation/simplification).
- **PDF export & verification:** `playwright` (Python package), `pillow`, `pypdf`, and a local
  Chrome/Edge. If no browser is installed: `python -m playwright install chromium`, or set
  `CHROME_PATH` to a browser executable.
- **Interactive dashboard:** nothing to install — `d3.v7.min.js` is bundled in `assets/vendor/` and
  copied into each project.

If Python is not available, the agent can still hand-write HTML/CSS/SVG and print via a browser,
but the profiling, export, and verification scripts will not run — install Python for the full
experience.

---

## Printing & sharing tips

- **Share the dashboard** as a folder (`dashboard.html` + `assets/vendor/d3.v7.min.js`), zipped; it
  needs no internet. It also has an **Unduh PDF / Download PDF** button that opens `dashboard.pdf`.
- **Print the PDF** directly — it is already the exact page size with backgrounds on.
- To print from a browser instead: open `dashboard-print.html` → Print → paper size = A4 portrait →
  margins **None** → **Background graphics ON** → Scale 100%.
- To change the PDF page size (A3, Letter, landscape), update `@page` and `.page` in
  `dashboard-print.html` (and the chart widths), then re-run `export_print.py` and
  `verify_outputs.py` — the exporter measures the `.page` box automatically.

## Notes on data & privacy

- The studio is offline by design: generated HTML makes no network requests. Input files stay on
  your machine; nothing is uploaded by these scripts. Your agent’s own data policy still applies
  to what you share in chat.
- The agent never edits files in `input/`. Source files are read/copied into
  `output/<project>/data/` and tidy intermediate datasets are written to `data/clean/`.
- Sample content in `templates/` is **fictional** (a coffee cooperative, “Koperasi Kopi Aruna”) and
  only exists to demonstrate layout and code patterns. The agent replaces it, removes sample
  markers, and `verify_outputs.py` flags leftover `{{placeholders}}` or sample text.
- Your own input files and generated project folders under `output/` are **git-ignored** by
  default (only `input/README.md`, `input/brief.example.md`, and `output/README.md` are tracked),
  so cloned copies start clean and you can keep client data and deliverables out of version control.

## Optional: make the playbook globally available

Not needed for this portable folder. If your agent auto-discovers instruction files from a global
folder, copy (or symlink) this folder to e.g. `~/.config/opencode/skills/data-viz-dashboard/`,
`~/.claude/skills/data-viz-dashboard/` or `~/.agents/skills/data-viz-dashboard/`.
