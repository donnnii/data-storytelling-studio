# Delivery & QA — building the dashboard and the static PDF

Two deliverables from one data bundle: `dashboard.html` (interactive) and `dashboard.pdf`
(static, from `dashboard-print.html`). Both are verified together with `scripts/verify_outputs.py`.

---

## 1. Project pipeline

```text
output/<project>/
├── dashboard.html            interactive dashboard (generated; embeds data/story.json)
├── dashboard.pdf             static one-page PDF (exported)
├── dashboard-print.html      static PDF source (no JavaScript)
├── dashboard.png             optional 300 DPI PNG
├── README.md
├── data/
│   ├── brief.md              audience, goal, chosen UI style, constraints
│   ├── highlights.md         3–5 confirmed highlights + what was left out (large data)
│   ├── story-plan.md         message, panels, evidence
│   ├── claims.md             claim → number → source → where used
│   ├── profile.md            formats, quality flags, definitions, validation checks
│   ├── story.json            SINGLE SOURCE OF TRUTH
│   ├── clean/*.csv           tidy tables
│   └── docx/                 extracted manuscript (if any)
├── scripts/
│   ├── build_story_data.py   input/ → data/story.json + clean CSVs (with asserts)
│   ├── dashboard.src.html    source of dashboard.html (tokens: {{STORY_JSON}}, copy)
│   ├── build_dashboard.py    injects story.json, copies vendor D3 → dashboard.html
│   ├── build_dashboard_print.py  story.json + chart_svg → dashboard-print.html
│   └── extract_*.py          optional manuscript extraction
├── assets/vendor/d3.v7.min.js
└── build/verify/             screenshots + report from verify_outputs.py
```

`data/story.json` should hold raw numeric values **and** preformatted display strings for the
audience locale, plus everything the charts need (series, classes, shares, ranking, simulation
base/target/cap, copy). Both HTML files are generated from it; never hand-edit generated files.

---

## 2. dashboard.html patterns

Start from `templates/dashboard.html` (fictional sample, Editorial Bento). Copy it to the project
(or drive it from `dashboard.src.html` + `build_dashboard.py` like the example project).

**Offline rules**
- Vendor D3 v7 locally: `<script src="assets/vendor/d3.v7.min.js"></script>` (global `d3`).
  Copy `assets/vendor/` from the studio. No CDN, no Google Fonts, no remote images, no analytics.
- Embed the data inline: `<script id="story-data" type="application/json">{…}</script>` then
  `JSON.parse(document.getElementById('story-data').textContent)`. `fetch()` of local JSON fails
  on `file://`.
- Escape `</` inside embedded JSON as `<\/`; escape data-derived strings before inserting HTML
  (prefer `.text()` / `.attr()` / `textContent`).

**Chart engine (vanilla JS + D3, one IIFE)**
- `newSvg(host, H, label)`: measure `host.clientWidth` (min 260), clear host, append
  `<svg viewBox="0 0 W H" role="img" aria-label="…">`; CSS `.chart{height:232px}` `.chart svg{display:block;width:100%;height:100%;overflow:visible}`.
- Re-render the relevant chart(s) on `resize` (debounced 150–200 ms, skip if width unchanged);
  keep chart height fixed so panels do not jump when toggling views.
- Direct labels (no legends where possible); axis ticks 10–10.5 px muted; `font-variant-numeric:
  tabular-nums` on numbers; hit targets: transparent rects/circles over rows/points with
  `tabindex="0"`, `role="img"`, `aria-label` and tooltip binding.
- A shared tooltip `<div class="tooltip" role="tooltip" hidden>` fixed-positioned and clamped to
  the viewport; show on `pointerenter/pointermove` and `focus`, hide on `pointerleave`, `blur`,
  `Escape`, outside `pointerdown` and scroll (unless the owner is the focused element).
- Toggles: `.seg` group of `<button type="button" aria-pressed="true|false">`; on click set
  pressed state, redraw the chart, update the insight line and host `aria-label` (or SVG label).
  Put dynamic insight/result text in `aria-live="polite"` containers.
- Sliders: native `<input type="range">` with `<label for>`, `<output for>`, scale hints and a
  concise model note; recompute results on `input`; handle edge states (0 growth / 0 loss,
  unreachable target, ceiling reached before target) with explicit short messages. Keep the
  maths in a small `model()` returning points + summary; validate the default scenario with an
  assert in the build script.
- Motion: no required animation; if you add any, disable under
  `@media (prefers-reduced-motion: reduce)`.
- Accessibility: skip link, header/main/footer landmarks, one `<h1>`, visible `:focus-visible`
  ring, 4.5:1 contrast for text, `aria-pressed` state, labels on controls, `aria-live` outputs.
- Target page height ≤ ~1.5 viewports at 1440×900; mobile 390 px single column, no horizontal
  overflow (`document.documentElement.scrollWidth <= innerWidth`).

---

## 3. dashboard-print.html (static PDF source)

Start from `templates/dashboard-print.html` (A4 portrait sample: masthead, KPI strip, hero chart
+ dark insight panel, two supporting panels, closing line, footer). It is **HTML + CSS + inline
SVG only — zero JavaScript**.

**Page CSS (A4 portrait 210 × 297 mm)**
```css
@page { size: 210mm 297mm; margin: 0; }
.page { width:210mm; height:297mm; overflow:hidden; box-sizing:border-box; padding:10mm 12mm;
        display:flex; flex-direction:column; justify-content:space-between; background:#F7F4EE;
        -webkit-print-color-adjust:exact; print-color-adjust:exact; }
.page > * { flex:1 0 auto; }         /* prevent flex shrinking; overflow shows up in verification */
@media screen { body{background:#CFC9BD;padding:24px;display:flex;justify-content:center} .page{flex:0 0 auto;box-shadow:0 14px 44px rgba(0,0,0,.25)} }
@media print { body{background:none;padding:0} .page{box-shadow:none;margin:0} }
```
- Sizes: change `@page` and `.page` together for A3/Letter/landscape; re-export and re-verify.
- Layout budget: masthead ~36–40 mm, KPI strip ~20 mm, two chart rows ~55–64 mm each, closing
  ~15 mm, footer ~11–12 mm, gaps via `justify-content: space-between` (~2–3 mm). Keep safe margins
  ≥ 10 mm; whitespace ≥ 25 %.
- Typography: serif headlines (28–30 pt), KPI numbers 21–23 pt with small unit spans, panel/chart
  titles 11–14 pt, body 8–10 pt, captions/sources **≥ 7 pt** (never below; verifier fails < 6.95 pt).
- Charts: static inline SVG from `scripts/chart_svg.py`:
  `bar_chart(labels, values, width=…, height=…, highlight=…, fills=…, sort=…, title=…, subtitle=…, unit=…, digits=…)`,
  `diverging_bars(labels, values, …, unit=…)`, `line_chart(x_labels, series, …, y_zero=…, colors=…)`,
  `choropleth_map(geojson, values, join_key=…, …)`, `kpi_strip(items)`, `fmt()`. Build at a width
  close to the physical slot (e.g. 118 mm slot ≈ 440 SVG units) so 10–12 unit labels print ≥ 7–8 pt.
  Direct labels, zero baselines, sorted bars, no 3-D, no dual axes; every chart has a claim title,
  unit subtitle, source line. Keep the same insight panel / takeaway language as the dashboard.
- Print-safe: backgrounds print, grayscale-legible (vary lightness across classes; never encode
  only by hue), vector marks, no dark heavy fills over large areas, captions explain caveats.

**Build & export**
```bash
python output/<project>/scripts/build_dashboard_print.py         # story.json + chart_svg → dashboard-print.html
python scripts/export_print.py output/<project>/dashboard-print.html \
       --out-dir output/<project> --name dashboard --png --pdf
```
`export_print.py` measures the `.page` box in print media, writes a PDF of exactly that size
(backgrounds on, margins 0) and a PNG at 300 DPI (A4 → ~2480 × 3508 px). It warns if the PDF is
more than one page, has the wrong size, or `.page` content overflows. Fix layout, not the warning.

---

## 4. Verification

```bash
python scripts/verify_outputs.py output/<project> --screenshots
```

It checks: required files (`dashboard.html`, `dashboard.pdf`); recommended files
(`dashboard-print.html`, `dashboard.png`, `data/story.json`, `README.md`); no `{{placeholders}}`
or external URLs; no console/page errors or external requests in the dashboard; charts rendered
and labelled; no empty chart containers; toggles work; no horizontal overflow at 1440×900 and
390×844; PDF download link present; print page count/clipping/overflow/font ≥ 7 pt/no scripts;
PDF page count + size; PNG resolution. Screenshots land in `build/verify/` — **open them**.

Manual QA (cannot be automated):
- [ ] Numbers match `story.json` and sources; units, periods, rounding consistent across
      dashboard, tooltips and PDF.
- [ ] Page height ≤ ~1.5 viewports desktop; 5 KPIs / 4 panels / 3 takeaways max; no duplicated
      headline numbers; no dead space or overlapping labels at 1440, 1024, 768 and 390 px.
- [ ] Every toggle/slider state gives a correct chart + insight line (test min/max/0 boundaries);
      tooltips appear on hover, focus and tap.
- [ ] Style matches the user's choice (or Editorial Bento by default); PDF stays light.
- [ ] Copy has no template/sample text, no hype, no causal overreach; caveats in footer.
- [ ] PDF: 1 page, A4, grayscale legible, nothing clipped, sources present.

## 5. Notes on optional things

- **GeoJSON map**: only if a file is supplied; see `dashboard-design.md §6`. D3 expects clockwise
  exterior rings; unmatched regions get no-data colour and a note.
- **3D**: out of scope for the dashboard + PDF. Only explore a 3D view if the user explicitly
  asks for it and accepts that the static PDF will not contain it; vendor any library locally.
- **PNG**: optional convenience export from `export_print.py --png`; not required by the skill.
- **Word manuscripts**: `.docx` is profiled by `profile_data.py` and extracted with
  `extract_docx.py`; see `data-preparation.md` for handling draft placeholders, duplicate lists
  of figures/tables, text-formatted numbers, and raster figures.
- **Regenerate everything** after changing numbers/copy: `build_story_data.py` →
  `build_dashboard.py` → `build_dashboard_print.py` → `export_print.py` → `verify_outputs.py`.
