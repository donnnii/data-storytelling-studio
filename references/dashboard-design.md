# Dashboard design — style, density, charts, interaction

A dashboard is a plated dish: a few components, each perfect, arranged so the eye knows where to
start. This reference covers **style selection**, the **Editorial Bento layout**, the **density
budget**, **chart choice**, **interactions**, **color/numbers**, and **maps**.

---

## 1. UI style options (ask the user to choose)

Show the user these 4 styles — name, mood, reference links — and let them pick. Default:
**Editorial Bento**. Reference hub: `https://dribbble.com/search/html-dashboard`. The chosen
style sets CSS tokens for `dashboard.html`; the PDF stays light/ink-friendly in every case.

| Style | Mood & when | Reference shots |
|---|---|---|
| **1. Editorial Bento** *(default)* | Cool slate canvas (`#EDF0F4`), rounded white bento tiles, one dark navy hero KPI tile, Palatino editorial headlines + clean sans data, cobalt/emerald/amber accents. Best for policy, research, data journalism. | dribbble.com/shots/22152510-Bento-Dashboard · /26188407-Bento-Grid-UI-Team-Productivity-Dashboard |
| **2. Clean SaaS Light** | White and ice-blue surfaces, soft rounded cards with light shadows, blue/indigo primary + green positive, airy product feel. Best for business/ops audiences. | dribbble.com/shots/27063561-Sales-Analytics-Dashboard · /27554259-Analytics-Dashboard · /27747011 |
| **3. Dark Analytics / Fintech** | Deep navy background/cards, thin glassy borders, lime/teal/violet neon accents, glowing chart lines; high contrast, dense. Best for tech/finance, screens. PDF still light. | dribbble.com/shots/27537239-Minimal-dark-dashboard · /27304689-Investment-Dashboard-Dark-UI · /27171922 |
| **4. Neo-Brutalist Editorial** | Thick black borders, hard offset shadows, yellow/blue/red blocks, oversized bold type. Best for opinionated, youthful or campaign pieces. | dribbble.com/shots/23118767-Neo-Brutalism-Fitness-App-Dashboard · dribbble.com/search/brutalist-dashboard |

Suggested question wording (one option per style, recommended first): *"Gaya UI mana yang Anda
pilih untuk dashboard ini?"* Include the one-line mood + links. If the user does not care, use
Editorial Bento and state it.

### 1.1 Token presets

**1 · Editorial Bento** (implemented in `templates/dashboard.html`)
```css
--bg:#EDF0F4; --surface:#FFFFFF; --surface-2:#F2F4F7; --ink:#0F172A; --ink-2:#334155;
--muted:#64748B; --soft:#94A3B8; --line:#E2E8F0; --line-2:#EEF2F6;
--accent:#1D4ED8; --teal:#0E9384; --gold:#D97706; --good:#15803D; --bad:#DC2626;
--sans:"Segoe UI","Helvetica Neue",Arial,sans-serif;
--serif:"Palatino Linotype","Book Antiqua",Palatino,"Iowan Old Style",Georgia,serif;
--radius:18px; --shadow:0 1px 2px rgba(15,23,42,.04), 0 10px 28px rgba(15,23,42,.07);
```
Serif (Palatino) for H1, KPI numbers and big simulation numbers; sans for labels, charts, body.
Five separate KPI tiles (radius 14 px, gap 12 px): the hero KPI tile is filled with `--ink` navy
with a light-cobalt value (`#93C5FD`), the rest are white. Panels are white tiles with 18 px radius
and a soft shadow. Segment controls are pill-shaped on a `--surface-2` track with the active pill
in `--accent` cobalt and white text. The takeaways strip is navy `--ink` with amber `#FBBF24`
numbers. The one-page PDF uses the same light palette (`--paper:#F6F7F9`, cobalt/emerald/amber)
and Palatino headlines, so dashboard and PDF feel like one family. Do **not** revert to warm paper
+ Georgia + terracotta — that is the retired studio look.

**2 · Clean SaaS Light**
```css
--bg:#F5F8FD; --surface:#FFFFFF; --surface-2:#EEF3FB; --ink:#0F172A; --ink-2:#334155;
--muted:#64748B; --soft:#94A3B8; --line:#E2E8F0; --line-2:#EEF2F7;
--accent:#2563EB; --teal:#0EA5E9; --gold:#F59E0B; --good:#10B981; --bad:#EF4444;
--sans:"Inter","Segoe UI",Arial,sans-serif; --serif:var(--sans);  /* all sans, headings 700 */
--radius:14px; --shadow:0 4px 16px rgba(15,23,42,.06);
```
Segmented controls as soft grey pills, blue primary number, light blue tinted KPI hover. Keep
white space generous; charts use blue + sky + amber, grey context.

**3 · Dark Analytics / Fintech**
```css
--bg:#080E1A; --surface:#0F1729; --surface-2:#172136; --ink:#E8EEF9; --ink-2:#C7D2E4;
--muted:#8A99B3; --soft:#64748B; --line:rgba(255,255,255,.09); --line-2:rgba(255,255,255,.06);
--accent:#B6F36A; --teal:#2DD4BF; --gold:#FBBF24; --good:#34D399; --bad:#FB7185;
--sans:"Inter","Segoe UI",Arial,sans-serif; --serif:var(--sans);
--radius:14px; --shadow:0 12px 32px rgba(0,0,0,.35);
```
Cards slightly lighter than page, subtle top highlight border, accent used sparingly (one
highlight series / active toggle). Charts: neon accent + muted blue-grey context; gridlines
`rgba(255,255,255,.07)`. Ensure text contrast ≥ 4.5:1; never rely on glow alone.

**4 · Neo-Brutalist Editorial**
```css
--bg:#FFF8E7; --surface:#FFFFFF; --surface-2:#FFE9A8; --ink:#111111; --ink-2:#222222;
--muted:#444444; --soft:#666666; --line:#111111; --line-2:#111111;
--accent:#FF5A5F; --teal:#3B82F6; --gold:#FFD43B; --good:#16A34A; --bad:#DC2626;
--sans:"Archivo","Segoe UI",Arial,sans-serif; --serif:Georgia,serif;
--radius:2px; --shadow:4px 4px 0 #111111;
```
2 px solid black borders, hard offset shadows, bold uppercase labels, yellow tag blocks; keep
data labels black on white for readability.

**Charts under any style:** use the style's accent/teal/gold tokens consistently (same meaning =
same colour across panels), keep gridlines subtle, tooltips dark ink on paper (or inverted in
dark style), and preserve the integrity rules in §4.

---

## 2. Dashboard anatomy & density budget

Target at **1440×900**: page height **≈ 1,150–1,450 px (≤ ~1.5 viewports)**. If you exceed it,
cut a component or tighten copy — never add another section.

| Zone | Height guide | Content |
|---|---|---|
| Top bar | 40–48 px | Brand mark (left) + one pill action **Unduh PDF ↓** (right) |
| Intro | 90–120 px | Kicker (optional, 1 line), **H1 claim** (2 lines max, 30–44 px serif), one-line sub, meta inline right or below |
| KPI tiles | 70–86 px | **5 KPI tiles max** in one row (gap 12 px; collapse to 3 then 2 columns): white rounded tiles, hero tile filled navy; label (9.5–10 px uppercase), value (24–28 px serif) + unit, one context line (11–12 px) |
| Bento grid | 2 rows × 380–440 px | **4 panels max**, 12-col grid: A 7 cols / B 5 cols, then C 5 cols / D 7 cols (alternate to create rhythm) |
| Panel | padding 14–18 px | Row 1: letter · topic label + **H2 claim** (16–19 px) + inline segmented toggle. Row 2: chart 220–240 px tall. Row 3: **insight line** (12 px, 1–2 lines, bold key numbers). Row 4: source (10.5–11 px). |
| Takeaways | 80–100 px | Dark strip with **3 numbered statements** (01–03), 12–13 px, one or two sentences each |
| Footer | 36–48 px | One line sources + caveats + link to `dashboard.pdf`; date/style credit right |

Rules:
- **One number appears once** as a headline; reuse elsewhere only as part of an insight sentence.
- One chart per panel; one interaction per panel (see §5).
- No sidebar navigation, no tabs, no hero illustration, no "about/method" essay, no multi-part
  slides. Method details belong in the PDF footer and `README.md`.
- Desktop-first grid with 12–16 px gutters; at ≤ ~1040 px collapse all panels to one column
  (or two for KPI strip), at ≤ 640 px one column, KPI strip two columns with the fifth spanning.
- KPI strip: no KPI is decoration — each answers "how much / how many / which direction".

Panel ideas (pick 4 that carry the story): **A** main trend or contribution view with toggle;
**B** pressure/hazard or share view with toggle; **C** ranking (top-N toggle) or small multiple;
**D** scenario simulation (2 sliders + trajectory) or a decision matrix. If a map is required
(GeoJSON supplied), it can replace one panel.

---

## 3. What to cut (warteg → chef)

Remove: duplicate numbers, "total" cards that repeat the obvious, charts with one bar, doughnut
charts of 2 slices, 3D, gradients behind data, legends that repeat direct labels, paragraphs of
method, extra tabs, secondary colour schemes, animated intros, generic "insights" that restate
the KPI. Keep: one hero KPI accent, one highlighted series per chart, one accent colour per
meaning, one honest caveat line.

If a confirmed highlight does not fit the 4 panels, it goes into the PDF footnote, the takeaways
or `data/clean/` — not a fifth panel.

---

## 4. Chart chooser (dashboard panels)

| Panel message | Chart | Rules |
|---|---|---|
| Level & direction over time | Line chart, 2–4 directly labelled series | Direct labels at line ends; highlight the story series, grey context; no dual axes; y need not start at zero (label range) |
| What drove a change | Diverging horizontal bars of contributions (+/−) around zero | Sorted or logical order; explicit +/− value labels; zero line |
| Distribution across classes | Horizontal bars, fixed logical order (severity) or sorted | Zero baseline; highlight the key class; values at bar ends |
| Share across places/groups | Horizontal bars (0–100% or domain max) | Direct % labels; grey for context/caveat ("0%* = mask artefact") |
| Ranking | Sorted horizontal bars or ranked list with mini bars | Top 5/10 toggle; colour by group; value labels; highlight leader and laggard |
| Trade-off of two rates | Line chart over years vs dashed target line + ceiling line + catch marker | Annotate catch year; caption model formula in one line |
| Comparison of units/sizes | KPI strip or small multiples | Units explicit; no 2nd y-axis |

Integrity rules (always): bars from zero; categorical bars sorted (or natural order); ≤ 5–7
series; no pie > 4 slices; no rainbow palettes; no red/green-only encoding; direct labels over
legends; claim title (H2), unit/period in label or source, tiny source line. Axis ticks "nice"
(0 / 5.000 / 10.000). Percentages state the base. Show uncertainty/small samples in the source
line. If a number is derived, say how (footer / README).

---

## 5. Interaction patterns (one per panel, max)

| Pattern | Use when | Implementation notes |
|---|---|---|
| **Segmented view toggle** | One panel has two complementary views (trend vs contributions; classes vs shares) | Two `<button>`s in `.seg` with `aria-pressed`; swap chart + insight line + source text in place; chart height must not jump |
| **Top-N toggle** | Ranking panel | `Top 10` / `Top 5`; redraw with thicker bars; update insight line ("7 of 10 …" → "4 of 5 …") |
| **Tooltip** | Every chart | Hover/focus/tap; one shared fixed tooltip with title · value+unit · context; also on keyboard focus (`tabindex="0"`, `role="img"`, `aria-label`); hide on Esc, blur, outside tap, scroll |
| **Range sliders** | Scenario simulation | Native `<input type="range">` (keyboard/touch free); `<output for=…>` live values; `aria-live="polite"` on the result; compute in closed form or a 30-step loop; state boundary outcomes ("tidak tercapai", "sebelum plafon") |
| **Filter chips** | Only if categories matter (3–5) | `aria-pressed`, update aria-live summary, visible reset/all |

Avoid: hover-only info, scroll-jacking, animated counters that break reduced-motion, custom
dropdowns, multi-step wizards, modals. Redraw on `resize` (debounced 150–200 ms); charts use
measured host width and fixed 220–240 px height. Keep charts legible at 390 px wide: direct
labels inside margins, fewer x ticks, no rotated labels.

---

## 6. Colour, numbers, maps

**Colour semantics:** accent/cobalt (`#1D4ED8`) = the story's focus or negative pressure; emerald
(`#0E9384`) = second positive/institutional series; amber (`#D97706`, text on dark `#FBBF24`)
= third/caution or target/ceiling; grey (`#CBD5E1`) = context; good/bad (`#15803D` / `#DC2626`)
only with +/− or arrows. Categorical palette (Okabe–Ito subset, if > 3 categories):
`#0072B2 #E69F00 #009E73 #CC79A7 #56B4E9 #D55E00`. Sequential light→dark:
`#EFF6FF #BFDBFE #93C5FD #60A5FA #3B82F6 #1D4ED8`. Check contrast ≥ 4.5:1 for text; in dark
styles test against the card surface.

**Numbers:** format once in `build_story_data.py` with the audience's locale (Indonesian:
`1.234,5`; minus `−`; plus `+3,06`). Units in the KPI unit span (`cm/th`, `ha`, `ton`, `%`).
Percentages: one decimal for shares, two for small contributions. Keep precision consistent
between text, chart labels, tooltip and PDF.

**GeoJSON maps** (only when a GeoJSON is supplied): project with `d3.geoEqualEarth()` or
`geoMercator()`, `fitSize` to the panel; WGS84 lon/lat; **clockwise exterior rings for D3**
(counter-clockwise renders the globe complement). Choropleth only for normalized rates (not raw
counts); 4–6 classes with legend ranges; no-data grey + count; tooltips/keyboard focus per
region; source/boundary credit. If no GeoJSON: no map (do not fetch or invent boundaries).

**Accessibility checklist:** semantic header/main/footer, one H1, form labels, `aria-pressed` on
toggles, `aria-live` on dynamic results, focus-visible rings, text contrast, SVG role/label,
keyboard-operable tooltips, reduced-motion media query, no colour-only encoding, touch targets
≥ 40–44 px.
