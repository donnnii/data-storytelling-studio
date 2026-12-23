# Storytelling & copy for dashboards

In a minimalist dashboard, storytelling is **compression**: a headline that frames the tension,
panel titles that make claims, one "so what" line under each chart, and three takeaways. The
charts are the evidence; the words are the plating.

---

## 1. Curate first: the résumé checkpoint

**Chef, not warteg.** More data does not make a better dashboard. Treat *too much data* (many
sheets/files, dozens of columns, multiple plausible stories, a manuscript with 10+ tables and
20+ figures) as a signal to curate:

1. **Explore everything.** Profile all sheets, compute obvious aggregates, list candidate
   findings. Rank each by: surprising (≠ conventional wisdom), relevant to the audience's
   decision, supported by enough data, explainable in one sentence.
2. **Shortlist 3–5 highlights** — the *résumé* of the dataset. For each: the number, why it
   matters, and which visual would show it.
3. **Say what you are leaving out and why** (low signal, redundant, too granular, unreliable,
   outside the question).
4. **Ask the user to confirm the shortlist before building.** Compact checkpoint:

   ```markdown
   **Proposed highlights (résumé) from `sales_2020–2025.xlsx` (12 sheets, 84k rows):**
   1. Region C's share tripled in 18 months (4% → 12%) — biggest shift in the data. [diverging bars]
   2. Growth stalled only in the two districts where prices rose fastest. [line toggle]
   3. One product drives 61% of margin growth; the other 40 SKUs are flat. [ranking top-10]
   4. Caveat: 2024 covers 10 months only, so comparisons use Jan–Oct.

   Leaving out: per-SKU monthly detail, marketing spend (mostly empty), flat 2015–2019 baseline.
   **Are these the right highlights for the summary, or would you like to swap or add any before
   I build the dashboard and PDF?**
   ```

   Save to `<project>/data/highlights.md`. Lock confirmed highlights into `story-plan.md`,
   `story.json`, `claims.md`. If the user said "use your judgment" or you are unattended, proceed
   and state the assumption.
5. **Serve only the confirmed highlights.** Max 5 KPIs + 4 panels + 3 takeaways. Full tidy data
   stays in `data/clean/` for follow-ups.

What "too much" looks like in output (avoid): 12 charts with no headline; a dashboard scrolling
4 viewports; every category shown; repeated numbers; "Overview / Details / More" sections;
wording that lists findings instead of arguing one.

---

## 2. Know the reader (5 lines)

- **Who**: role, context, what they already know.
- **Question they bring**: "Is my region falling behind?", "Should we fund this?"
- **Stakes**: what changes if the message lands.
- **Objection**: what they would doubt (address it in a caveat or insight line).
- **Action**: what they should know, feel or do afterwards.

Reading paths: executive/policymaker → KPI strip + panel titles + takeaways; curious reader →
charts + tooltips; analyst → tooltips, simulation, `data/clean/`. All three must work in one
screen.

---

## 3. The story spine (in one sentence + four claims)

- **Core message**: one sentence with one number and one tension, e.g. *"Demak is still Central
  Java's fourth-largest rice producer with a rising food-security score, but subsidence and rob
  are eating the rice belt and yield gains only buy a little time."*
- **Headline (H1)**: the tension, not the topic. "Solar outpaces gas in 4 of 6 regions", not
  "Solar Energy Report 2025".
- **Four panel claims**: each panel title proves one beat of the argument — e.g.
  *Skor naik, fondasi turun* → *Tanah turun, rob menekan sawah* → *Desa berisiko tertinggi
  menumpuk di Karangtengah* → *Berapa tahun produktivitas bisa mengejar produksi 2020?*
- **Takeaways (3)**: what to remember, who/what is most exposed, what to do or watch next.

Headline formulas (choose honestly): number + change + subject + time; contrast ("Fastest
growth, smallest base"); question the data answers; status-quo challenge ("The bottleneck is
not rooftops"); stakes/consequence. Avoid clickbait the evidence cannot cash, "revolutionary",
"ultimate", "game-changing".

---

## 4. Copy slots & length guide

| Slot | Job | Length | Example |
|---|---|---|---|
| Kicker (optional) | Series / scope | 3–7 words | `ESW DEMAK · RINGKASAN VISUAL · 2026` |
| H1 | Tension + subject | 6–14 words, ≤ 2 lines | `Demak, Lumbung Padi Jawa Tengah yang Terancam` |
| Sub | One sentence of stakes/twist | ≤ 28 words | `Skor ketahanan pangan tinggi dan produksi padi peringkat 4 — tetapi tanah turun, rob menekan sawah, dan produktivitas menurun.` |
| Meta | Scope, area, period | ≤ 6 tokens | `4 kecamatan · 78 desa · 358,7 km² · Data 2017–2026` |
| KPI label | What is measured | 3–6 words, uppercase | `MEDIAN PENURUNAN TANAH` |
| KPI note | Period/base/context | ≤ 6 words | `69,1% area valid turun ≥3 cm/th` |
| Panel label | Letter + topic | 2–4 words | `A · SKOR & PILAR` |
| Panel H2 | Claim the panel proves | 4–10 words | `Skor naik, fondasi turun` |
| Toggle labels | The two views | 1–3 words each | `Tren IKP & pilar` / `Kontribusi pilar` |
| Insight line | "So what" with 1–2 numbers | ≤ 2 lines | `+3,06 dari +3,10 poin kenaikan IKP dari pilar pemanfaatan non-lahan; ketersediaan turun 0,34 poin.` |
| Source | Source + caveat | ≤ 1 line | `Tabel 10 & 12 · IKP 9 indikator FSVA, 2021–2024` |
| Takeaway | Conclusion / action | 1–2 sentences | `01 Kabar baiknya rapuh. …` |
| Tooltip | Name · value+unit · context | 3 short lines | `Karangtengah · 21,1% · 11,90 dari 56,36 km²` |
| Footer caveat | Limits readers must know | 1 line | `Penurunan tanah estimasi InSAR, belum tervalidasi GNSS; Wedung 0% = artefak masker.` |

When a slider or toggle changes a panel, rewrite the **insight line** dynamically so it always
describes what is on screen (e.g., "Target 2020 tercapai dalam 2 tahun — sebelum plafon Sragen."
vs "Belum tercapai dalam 30 tahun: plafon Sragen tercapai tahun ke-4,1, lalu produksi turun.").

---

## 5. Writing rules

1. One idea per sentence; average ≤ 18 words; active voice; present tense for findings.
2. Concrete over abstract: "7 dari 10 desa", not "a significant share"; "2.619 ha", not "a lot of land".
3. Round consistently (one decimal for shares; whole numbers ≥ 1,000 with locale separators).
   Use "poin" / "percentage points" for differences between percentages.
4. Numbers behave: bold the 1–2 numbers that carry the insight line; units in a lighter span
   (`7,9 cm/th`), not repeated in full in the label.
5. Plain-language gloss for jargon at first use ("land subsidence — penurunan muka tanah").
6. No causal claims from correlation; no claims the data cannot carry. Write "data satelit
   menunjukkan tekanan yang searah", not "membuktikan penyebabnya".
7. Caveats are part of the dish, not hidden: one footer line + tooltip/source notes where they
   qualify a number (e.g., "p90 23 cm/th belum tervalidasi GNSS", "0% = artefak masker").
8. Audience language, local number/date format; keep source names in original language.
9. Interactive-only wording never goes in the PDF: no "klik", "hover", "coba slider" in print.
   Print copy stands alone.

Before → after

| Weak | Strong |
|---|---|
| "This chart shows the renewable share by region over time." | "Skor naik, fondasi turun" |
| "There was a significant decline in the availability pillar." | "Pilar ketersediaan turun 0,34 poin — satu-satunya pilar produksi pangan." |
| "Leveraging data-driven insights to unlock growth." | "Tiga prioritas: amankan lahan, lindungi sawah, jangan bertumpu pada produktivitas." |
| "Hover over a bar to see the value." (print) | "Desa teratas: Wonokerto 0,241; Dukun 0,209; Sumberejo 0,204." |

---

## 6. Microcopy for dashboard controls

| Element | Good examples |
|---|---|
| Toggle group labels (aria-label) | "Tampilan panel A", "Tampilan panel B" |
| Toggle options | "Tren IKP & pilar" / "Kontribusi pilar"; "Top 10" / "Top 5"; "Kelas penurunan" / "Rob per kecamatan" |
| Slider labels | "Pertumbuhan produktivitas", "Kehilangan luas panen"; outputs `+3,0%`, `−1,0%`; scale ends `0%` … `+8% per tahun` |
| Tooltip hint (optional, tiny) | only if the interaction is not obvious; e.g., "Arahkan kursor atau tab ke grafik untuk detail" — keep out of print |
| Model disclaimer | "Model ilustratif: 634.373 × (1 − L)^t × min((1 + g)^t, 1,128) · bukan proyeksi" |
| Download button | "Unduh PDF ↓" (one primary action in the top bar + footer link) |
| Empty / impossible state | "Tidak tercapai dalam 30 tahun" + reason, never a blank chart |
| Footer | "Sumber: … · Catatan: … · Versi cetak: dashboard.pdf (A4, 1 halaman)" |

Avoid "Click here", "Welcome to our interactive dashboard", "Data is beautiful", "Explore more"
without saying what.

---

## 7. Alt text, ARIA summaries, QA

- **Static / SVG**: `role="img"` + `aria-label` = the claim + key values (e.g., "Grafik batang
  kontribusi pilar terhadap kenaikan IKP 2022–2024: pemanfaatan +3,06; keterjangkauan +0,38;
  ketersediaan −0,34 poin."). Give the host container an updated `aria-label` when a toggle or
  slider changes the chart.
- **Interactive marks**: focusable marks (`tabindex="0"`, `role="img"`, `aria-label` with name and
  value) on bars/points/regions; tooltips show on focus.
- **Live regions**: insight lines / result tiles that change with toggles or sliders sit in an
  `aria-live="polite"` container.
- **Copy QA checklist**:
  - [ ] H1 + sub alone tell the true, specific tension.
  - [ ] Every KPI/panel/takeaway maps to a claim in `data/claims.md` with source location.
  - [ ] Every number matches `story.json` (same rounding, unit, period); no headline number appears twice as a headline.
  - [ ] Large data: 3–5 highlights were proposed in `highlights.md` and confirmed (or assumption stated).
  - [ ] Insight lines change correctly with every toggle/slider state; none describe a value not on screen.
  - [ ] No hype, no unsupported superlatives, no causal language for correlations; caveats printed.
  - [ ] PDF copy contains no interactive-only verbs; dashboard microcopy is short and specific.
