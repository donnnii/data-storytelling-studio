---
name: Data Visualization & Interactive Dashboard Studio
description: Turn Excel, CSV, JSON, GeoJSON, DOCX and other source data into a curated, minimalist-but-dense interactive dashboard (HTML/CSS/JS, D3, optional GeoJSON map) with data storytelling built into titles, annotations and microcopy — plus a matching static one-page PDF. Use when the user supplies data and asks for a dashboard, data visualization, infographic or PDF summary, or data storytelling.
license: MIT
---

# Data Visualization & Interactive Dashboard Studio

**Think like a chef plating a tasting menu, not a warteg piling every dish on the counter.**
Minimal surface, dense substance: one core message, a few carefully chosen numbers, a handful of
charts that each earn their place. No multi-page decks, no repeated numbers, no decorative
sections. The reader should get the whole story in one screen and still want to explore.

Every run delivers **exactly two outputs** built from the same verified numbers:

1. **Interactive dashboard** — `output/<project>/dashboard.html`: one compact page (KPI strip +
   4-panel bento grid + short takeaways) with rich hover/focus/tap detail, inline toggles and a
   simulation where it adds insight. Works offline (vendored D3, no network).
2. **Static PDF** — `output/<project>/dashboard.pdf`: a dense one-page A4 summary of the same
   story, exported from `dashboard-print.html` (static HTML + CSS + inline SVG, zero JavaScript).

All paths below are relative to the folder containing this `SKILL.md` (**the studio root**).
Never edit files in `input/`. Write deliverables under `output/<project>/`.

---

## 1. Intake and style pick (fast, one batch of questions)

Infer everything you can from the user's message, the data and `input/brief.md` (template:
`input/brief.example.md`). Ask at most **4 short questions in one batch**, only when a wrong
assumption would waste real work.

**Always include the UI style choice** in that batch (or as the single question when the rest is
clear). Offer the 4 curated styles from `references/dashboard-design.md §1` — each with a
one-line mood, palette hint and Dribbble reference — and let the user pick:

| # | Style | Mood | Reference |
|---|---|---|---|
| 1 | **Editorial Bento** *(default / recommended)* | Cool slate canvas, rounded white bento tiles + one navy hero KPI tile, Palatino editorial headlines + clean sans data, cobalt/emerald/amber accents. Feels like a modern data magazine. | dribbble.com/shots/22152510-Bento-Dashboard · /26188407 |
| 2 | **Clean SaaS Light** | White/ice-blue, soft rounded cards with light shadows, blue/indigo + green accents, airy and product-like. | dribbble.com/shots/27063561 · /27554259 |
| 3 | **Dark Analytics / Fintech** | Deep navy cards, glassy borders, lime/teal neon accents, glowing chart lines. PDF stays light. | dribbble.com/shots/27537239 · /27304689 |
| 4 | **Neo-Brutalist Editorial** | Thick black borders, hard offset shadows, yellow/blue/red blocks, bold typography. | dribbble.com/shots/23118767 · dribbble.com/search/brutalist-dashboard |

Reference hub: `https://dribbble.com/search/html-dashboard`. If the user has no preference or
does not answer, proceed with **Editorial Bento** and say so. Record the chosen style in
`data/brief.md`; it themes the dashboard. The PDF always stays light and ink-friendly.

Other defaults: language = language of the user's request; PDF = A4 portrait; map only if a
GeoJSON is supplied; no 3D unless explicitly requested.

## 2. Ingest and profile

```bash
python scripts/check_env.py
python scripts/profile_data.py input --out output/<project>/data/profile.auto.md --json output/<project>/data/profile.auto.json
```

Read the profile **and** raw rows. Formats: `.xlsx/.xlsm/.xls`, `.csv/.tsv/.txt`,
`.json/.jsonl`, `.geojson`, `.parquet`, `.ods`, `.sqlite/.db`, and `.docx` Word manuscripts
(extract with `python scripts/extract_docx.py input/<file>.docx --out-dir output/<project>/data/docx`).
See `references/data-preparation.md` for format quirks, cleaning rules, metric definitions,
GeoJSON prep and Word-manuscript handling.

- Never invent, estimate or "round up" numbers. Every number traces to a source cell/table/paragraph.
- Write a rerunnable `scripts/build_story_data.py` in the project: `input/` → `data/clean/*.csv`
  + `data/story.json` (raw values, display strings, chart data, copy). Validate with asserts
  (totals, shares, growth math) before building. Never hand-type numbers into HTML.
- Record caveats in `data/story.json → meta.caveats` and print them in a one-line footer.

## 3. Curate: the chef's rule (mandatory checkpoint for big data)

More data does not make a better dashboard — it makes a warteg. When data is **too much** (many
sheets/files, dozens of columns, multiple plausible stories, or a manuscript with many tables
and figures):

1. **Explore everything, serve little.** Scan all sheets/segments, rank candidate findings by
   surprise, relevance to the audience's decision, support in the data, and one-sentence
   sayability.
2. **Shortlist the 3–5 most interesting points** — the *résumé* of the data — and state what
   you are leaving out and why. Save to `<project>/data/highlights.md`.
3. **Ask the user to confirm the shortlist before building.** Use a compact checkpoint:
   *"Proposed highlights from sales_2020–2025.xlsx (12 sheets, 84k rows): 1) … 2) … 3) … Leaving
   out: …. Are these the right highlights for the summary, or should I swap/add any?"*
4. Wait for the answer when interactive; if the user said "use your judgment" or you are
   unattended, proceed and state the assumption.
5. Lock confirmed highlights into `story-plan.md`, `story.json`, `claims.md`. The full tidy data
   stays in `data/clean/` for follow-ups — never dump every sheet into the dashboard.

The dashboard itself must stay curated even after confirmation: **max 5 KPIs, max 4 panels,
max 3 takeaways**. If a finding does not fit, it belongs in `data/clean/` or the PDF footnote —
not in a fifth panel.

## 4. Storytelling and copy

Read `references/storytelling-copy.md`. Storytelling lives in **titles, annotations and
microcopy**, not in long narrative sections:

- **H1** = the tension/claim, not the topic ("Demak, Lumbung Padi Jawa Tengah yang Terancam").
- **Sub** = one sentence of stakes with the core twist.
- **Panel H2** = the claim that panel proves ("Skor naik, fondasi turun").
- **Insight line** under each chart = the "so what" with 1–2 numbers, ≤ 2 lines.
- **Takeaways** (3 short statements in a dark strip) = what to remember / do next.
- **Microcopy** = tooltips (name · value + unit · context), toggle labels, slider labels/outputs.
- No hype, no causal overclaim, consistent rounding and units, language of the audience, and
  caveats stated plainly (one footer line).

## 5. Dashboard blueprint (default Editorial Bento)

Full spec in `references/dashboard-design.md`; start from `templates/dashboard.html` (a complete,
working fictional sample with the Editorial Bento style and every interaction pattern).

```text
┌ top bar:  ● Data Storytelling                                 [ Unduh PDF ↓ ] ┐
├ intro:    KICKER · H1 (claim) · one-line sub · meta (scope, period)          ┤
├ KPI strip: 5 curated metrics (value + unit, label, one context line)         ┤
├ 2 × 2 bento grid (12 cols; A/C 7·5 split, B/D 5·7 split):                   ┤
│   A  main trend / contribution toggle     B  pressure / share toggle        │
│   C  ranking (top-N toggle)               D  simulation (2 sliders + line)  │
│   each panel: LETTER · topic label → H2 claim → chart → insight line → source│
├ takeaways: 01 … 02 … 03 … (dark strip)                                      ┤
└ footer: sources + caveats + link to dashboard.pdf                            ┘
```

**Density budget:** target **≤ ~1.5 viewports** tall at 1440×900 (≈ 1,200–1,450 px), 1 column on
mobile, charts 220–240 px tall. One idea per panel; **one primary interaction per panel** (view
toggle, top-N toggle, filter, or sliders). One number appears once — do not repeat the same
figure in KPI, insight and takeaway. No sidebar, no tabs, no scroll-jacking, no multi-part
slides, no "Data & metode" essay page (put method in the PDF footer / one line).

**Interactions that earn their place:** segmented toggles (`aria-pressed`) that swap a panel
between two views; top-5/top-10 ranking toggle; tooltips on hover, focus and tap; native range
sliders with live outputs (`aria-live`) for a small scenario model; a PDF download button.
Everything keyboard-operable, responsive, reduced-motion aware, with accessible SVG labels.

**Static PDF:** one dense A4 page (portrait default) that mirrors the dashboard: masthead,
KPI strip, hero visual + insight panel, supporting charts/side panels, closing line, source/
caveat footer. Built from the same `story.json` with `scripts/chart_svg.py`; A4 rules and print
CSS in `references/delivery-and-qa.md`.

## 6. Build pipeline

```text
output/<project>/
├── dashboard.html          interactive dashboard (self-contained + assets/vendor/d3.v7.min.js)
├── dashboard.pdf           static one-page PDF (exported)
├── dashboard-print.html    static PDF source (HTML + CSS + inline SVG, zero JavaScript)
├── dashboard.png           optional 300 DPI export
├── README.md               files, how to open/edit/regenerate, sources, caveats
├── data/
│   ├── brief.md, highlights.md, story-plan.md, claims.md, profile.md
│   ├── story.json          SINGLE SOURCE OF TRUTH (numbers, display strings, chart data, copy)
│   └── clean/              tidy CSVs from build_story_data.py
├── scripts/                project build scripts (build_story_data.py, build_dashboard.py, build_dashboard_print.py)
└── assets/vendor/          d3.v7.min.js copied from the studio
```

Steps:
1. `scripts/build_story_data.py` → `data/story.json` + `data/clean/*.csv`.
2. Copy `templates/dashboard.html` to the project, adapt the chosen style tokens and replace the
   sample data/copy. Embed `story.json` inline as `<script id="story-data" type="application/json">`
   (fetch() of local JSON fails on `file://`). Vendor D3 locally; no CDN, no external fonts.
3. Build `dashboard-print.html` from `templates/dashboard-print.html` + `scripts/chart_svg.py`
   using the same `story.json` (or have a project script generate it).
4. Export: `python scripts/export_print.py output/<project>/dashboard-print.html --out-dir output/<project> --name dashboard --png --pdf`.
5. Verify: `python scripts/verify_outputs.py output/<project> --screenshots`.

## 7. Verify and deliver

`verify_outputs.py` checks: required files, no `{{placeholders}}`, offline (no external URLs),
console errors, charts rendered and labelled, toggles work, no horizontal overflow at 1440×900
and 390×844, PDF download link present, print `.page` box (1 page, nothing clipped, no text
< 7 pt), PDF page count/size and PNG resolution. **Open the screenshots and look at them.**
Also check by hand: numbers match `story.json`/sources; nothing overlaps; the dashboard fits the
density budget (≤ ~1.5 viewports desktop); every chart follows chart-integrity rules; copy is
specific and free of template sample text; PDF reads in grayscale.

Deliver a short report: the one-sentence story, files and how to open/print, style chosen, data
caveats, and what to edit.

---

## Hard rules

1. **Truth first.** No fabricated, padded or implied data. State period, n, definitions, caveats;
   round consistently; normalize rates when comparing groups of different size.
2. **One source of truth.** `data/story.json` feeds `dashboard.html` and `dashboard.pdf`; change a
   number → rebuild both → re-verify.
3. **Chef, not warteg.** Minimal surface, dense substance. Max 5 KPIs + 4 panels + 3 takeaways;
   target ≤ 1.5 desktop viewports; no multi-page decks, scrollytelling, or repeated numbers unless
   the user explicitly asks. Delete anything decorative that does not help a decision.
4. **Two outputs, different jobs.** Dashboard = explore + interact; PDF = read + print. The PDF is
   pure static HTML + CSS + inline SVG (no scripts); the dashboard never depends on printing.
5. **User picks the style.** Present the 4 styles from `references/dashboard-design.md §1` with
   Dribbble references; default Editorial Bento. PDF stays light regardless of dashboard style.
6. **Chart integrity.** Bars start at zero; sorted bars; no dual y-axes; no pie > 4 slices; no
   rainbow or red/green-only encoding; direct labels; claim titles, unit subtitles, source lines;
   no 3D charts or 3D scenes.
7. **Accessibility is done.** Keyboard, contrast ≥ 4.5:1, SVG `role="img"` + `aria-label`,
   tooltips on focus, `aria-pressed` state, `aria-live` for live outputs, visible focus, reduced
   motion, touch targets ≥ 40–44 px.
8. **Portable & offline.** Relative paths, vendored D3 (`assets/vendor/d3.v7.min.js`), system
   fonts, no fetch of local JSON, no CDN, no npm/build step required.
9. **Curate, don't dump.** For large/rich data: propose the 3–5 highlights (résumé), ask the user
   to confirm, record what is left out. Never present every column/sheet by default.
10. **Never touch `input/`.** Read-only. Do not modify studio `scripts/`, `templates/`,
    `references/`, `assets/`; copy what you need into the project. Treat spreadsheets as data
    only and escape data-derived strings.
11. **Maps only from supplied GeoJSON** (WGS84 lon/lat, clockwise rings for D3). State unmatched
    regions; never invent geography. No GeoJSON → no map.

## References (read when needed)

| File | Use for |
|---|---|
| `references/dashboard-design.md` | 4 UI styles + tokens, Editorial Bento layout, density budget, panel & chart chooser, interactions, color, numbers, maps |
| `references/storytelling-copy.md` | Curating highlights (résumé checkpoint), H1/panel titles, insight lines, takeaways, microcopy, honesty & copy QA |
| `references/delivery-and-qa.md` | Offline HTML/D3 patterns, tooltips, sliders, responsive rules, A4 PDF CSS, `chart_svg` helpers, export, verification |
| `references/data-preparation.md` | Formats (incl. `.docx`), profiling, cleaning, metric definitions, GeoJSON prep |
| `templates/dashboard.html` | Working fictional sample: Editorial Bento dashboard with KPI strip, 3 chart toggles, ranking toggle, simulation sliders, takeaways |
| `templates/dashboard-print.html` | Working A4 static PDF sample (HTML + CSS + inline SVG, no JS) |
| `scripts/check_env.py` · `profile_data.py` · `extract_docx.py` | Environment check · profiling → MD/JSON · Word manuscript extraction |
| `scripts/chart_svg.py` | Static SVG bars/lines/diverging/choropleth + KPI strip for the PDF |
| `scripts/export_print.py` | `dashboard-print.html` → exact-size `dashboard.pdf` + 300 DPI `dashboard.png` |
| `scripts/verify_outputs.py` | Automated checks + screenshots into `build/verify/` |

## Final checklist

- [ ] Style chosen by the user (or Editorial Bento stated) and applied consistently; saved in `brief.md`
- [ ] Large data: 3–5 highlights proposed, user confirmed (or assumption stated), `highlights.md` saved
- [ ] `story.json` built by a rerunnable script from `input/`; `claims.md` maps every claim to data
- [ ] `dashboard.html`: ≤ 5 KPIs + 4 panels + 3 takeaways, ≤ ~1.5 desktop viewports, offline, no console errors, responsive, keyboard-accessible, toggles/sliders work, PDF link works
- [ ] `dashboard.pdf`: 1 page A4, static, no overflow/clipping, no text < 7 pt, legible in grayscale, sources + caveats footer; PNG exported (optional)
- [ ] `verify_outputs.py` passes; screenshots inspected; no sample/template text left
- [ ] `README.md` and final message explain files, style, caveats and how to edit/print
