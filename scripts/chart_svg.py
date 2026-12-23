#!/usr/bin/env python3
"""Static SVG/HTML building blocks for the one-page PDF companion (no JavaScript).

Use these helpers from a project build script so the static PDF uses the same
numbers as data/story.json. Everything returns plain markup strings that can be
embedded directly in templates/dashboard-print.html.

    bar_chart(labels, values, ...)            -> horizontal bars, sorted, zero baseline
    line_chart(x_labels, series, ...)         -> multi-series line with direct end labels
    choropleth_map(geojson, values, ...)      -> fitted GeoJSON choropleth with legend
    kpi_strip(items)                          -> HTML grid of KPI cards (inline styles)

Run this file directly for a small self-test that writes an HTML preview:
    python scripts/chart_svg.py [out.html]
"""
from __future__ import annotations

import bisect
import html
import math
import sys
from pathlib import Path

# Default editorial light palette (keep in sync with references/dashboard-design.md)
INK = "#0F172A"
MUTED = "#64748B"
LINE = "#DDE3EA"
PAPER = "#F6F7F9"
SURFACE = "#FFFFFF"
ACCENT = "#1D4ED8"
ACCENT2 = "#0E9384"
GOLD = "#D97706"
GOOD = "#15803D"
BAD = "#DC2626"
NODATA = "#E2E8F0"
CONTEXT = "#CBD5E1"
SEQ = ["#EFF6FF", "#BFDBFE", "#93C5FD", "#60A5FA", "#3B82F6", "#1D4ED8"]
CATEGORICAL = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"]

FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
SERIF = "'Palatino Linotype', 'Book Antiqua', Palatino, Georgia, serif"


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def _num(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def fmt(v, digits: int | None = None, unit: str = "", prefix: str = "", sign: bool = False) -> str:
    """Format a number for display: locale-neutral thousands separators, en-dash friendly."""
    n = _num(v)
    if n is None:
        return "n/a"
    if digits is None:
        digits = 0 if abs(n) >= 100 else (1 if abs(n) >= 10 else 2)
    s = f"{abs(n):,.{digits}f}"
    stem = "-" if n < 0 else ("+" if sign and n > 0 else "")
    return f"{stem}{prefix}{s}{unit}"


def _fmt_tick(v: float) -> str:
    a = abs(v)
    if a >= 1_000_000:
        s = f"{v / 1_000_000:.1f}".rstrip("0").rstrip(".") + "m"
    elif a >= 10_000:
        s = f"{v / 1_000:.0f}k"
    elif a >= 1_000:
        s = f"{v / 1_000:.1f}".rstrip("0").rstrip(".") + "k"
    else:
        s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s.replace("-", "−")


def _text_w(s: str, size: float, bold: bool = False) -> float:
    return len(str(s)) * size * (0.60 if bold else 0.55)


def _truncate(s: str, max_chars: int, size: float = 0, max_width: float = 0) -> str:
    s = str(s)
    if max_width and size:
        max_chars = max(4, int(max_width / (size * 0.55)))
    return s if len(s) <= max_chars else s[: max(1, max_chars - 1)].rstrip() + "…"


def _nice_num(x: float, round_: bool = True) -> float:
    if x <= 0:
        return 1.0
    exp = math.floor(math.log10(x))
    f = x / (10 ** exp)
    if round_:
        nf = 1 if f < 1.5 else 2 if f < 3 else 2.5 if f < 4.5 else 5 if f < 7 else 10
    else:
        nf = 1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10
    return nf * (10 ** exp)


def _nice_bounds(lo: float, hi: float, ticks: int = 4, zero: bool = False):
    if hi < lo:
        lo, hi = hi, lo
    rng = hi - lo
    if rng <= 0:
        rng = abs(hi) if hi != 0 else 1.0
        hi = lo + rng
    if zero:
        lo = min(0.0, lo)
    step = _nice_num(rng / ticks)
    n_lo = 0.0 if zero else math.floor(lo / step) * step
    n_hi = math.ceil(hi / step - 1e-9) * step
    if n_hi <= n_lo:
        n_hi = n_lo + step
    vals, t = [], n_lo
    while t <= n_hi + step * 1e-6:
        vals.append(round(t, 10))
        t += step
    return n_lo, n_hi, vals


def _svg_open(width: float, height: float, label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
        f'width="100%" role="img" aria-label="{esc(label)}" '
        f'style="display:block;width:100%;height:auto;font-family:{FONT}">'
        f'<title>{esc(label)}</title>'
    )


def _wrap_text(text: str, size: float, max_width: float, bold: bool = False, max_lines: int = 2) -> list[str]:
    """Greedy word-wrap by estimated width; truncates with an ellipsis beyond max_lines."""
    text = " ".join(str(text).split())
    if not text:
        return []
    char_w = size * (0.58 if bold else 0.53)
    max_chars = max(8, int(max_width / char_w))
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        cand = (cur + " " + word).strip()
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        tail = " ".join(lines[max_lines - 1:])
        tail = tail if len(tail) <= max_chars else tail[: max_chars - 1].rstrip() + "…"
        lines = lines[: max_lines - 1] + [tail]
    return lines


def _rel_lum(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return 1.0
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(a: str, b: str) -> float:
    la, lb = _rel_lum(a), _rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _heading(title: str | None, subtitle: str | None, width: float, y: float = 0.0) -> tuple[str, float]:
    """Draw chart title + subtitle at the top (wrapping up to 2 lines each); return (svg, y after heading)."""
    out = ""
    if title:
        for line in _wrap_text(title, 13.5, width, bold=True, max_lines=2):
            y += 14
            out += (f'<text x="0" y="{y:g}" font-size="13.5" font-weight="700" fill="{INK}">'
                    f'{esc(line)}</text>')
        y += 2
    if subtitle:
        for line in _wrap_text(subtitle, 10, width, bold=False, max_lines=2):
            y += 13
            out += (f'<text x="0" y="{y:g}" font-size="10" fill="{MUTED}">{esc(line)}</text>')
        y += 2
    return out, y + (6 if (title or subtitle) else 2)


# ----------------------------------------------------------------------------- horizontal bars
def bar_chart(labels, values, *, width: float = 560, height: float | None = None,
              highlight: str | None = None, color: str = ACCENT, context_color: str = CONTEXT,
              unit: str = "", digits: int | None = None, value_fmt=None,
              title: str | None = None, subtitle: str | None = None, source: str | None = None,
              sort: bool = True, max_value: float | None = None,
              label_width: float | None = None, show_track: bool = True,
              fills=None, aria_label: str | None = None) -> str:
    """Sorted horizontal bar chart with direct value labels and a zero baseline.

    values must be non-negative (use diverging_bars for negatives). `highlight` is a
    label string (or list of labels) to color with `color`; all other bars use
    `context_color`. Pass `fills` (dict label→hex, or list aligned with labels) to color
    each bar explicitly (e.g. categorical groups) instead. Bars keep the same order on
    the same labels, so series colors stay consistent across charts.
    """
    labels = list(labels)
    vals = [_num(v) for v in values]
    if len(labels) != len(vals):
        raise ValueError("labels and values must have the same length")
    if not labels:
        raise ValueError("bar_chart needs at least one label")
    if any(v is not None and v < 0 for v in vals):
        raise ValueError("bar_chart expects non-negative values; don't truncate or flip negative bars here")
    n = len(labels)
    hl = {highlight} if isinstance(highlight, str) else set(highlight or [])
    order = sorted(range(n), key=lambda i: (-(vals[i] if vals[i] is not None else -1), str(labels[i]))) if sort else list(range(n))
    vfmt = value_fmt or (lambda v: fmt(v, digits, unit) if v is not None else "n/a")
    top_svg, top = _heading(title, subtitle, width)
    bottom = 6 + (14 if source else 0)

    # label column width
    longest = max(len(str(labels[i])) for i in order)
    lw = label_width if label_width is not None else min(max(78, longest * 6.3 + 8), width * 0.36)
    value_space = 58
    bar_x0 = lw
    bar_x1 = width - value_space
    track_w = max(30.0, bar_x1 - bar_x0)
    row_h = 31.0 if height is None else max(21.0, (height - top - bottom) / n)
    bar_h = min(17.0, row_h * 0.56)
    H = height if height is not None else top + n * row_h + bottom
    vmax = max([v for v in vals if v is not None] + [max_value or 0]) or 1.0

    out = [_svg_open(width, H, aria_label or title or "Bar chart"), top_svg]
    for pos, i in enumerate(order):
        v = vals[i]
        cy = top + pos * row_h + row_h / 2
        is_hl = (not hl) or (str(labels[i]) in hl)
        if fills is not None:
            if isinstance(fills, dict):
                fill = fills.get(str(labels[i]), color)
            else:
                fill = fills[i] if i < len(fills) else color
        else:
            fill = color if (hl and is_hl) or not hl else context_color
        if show_track:
            out.append(f'<rect x="{bar_x0:g}" y="{cy - bar_h / 2:g}" width="{track_w:g}" height="{bar_h:g}" rx="2" fill="#EEF2F6"/>')
        w = 0.0 if v is None else max(1.5, track_w * min(v, vmax) / vmax)
        out.append(f'<rect x="{bar_x0:g}" y="{cy - bar_h / 2:g}" width="{w:.2f}" height="{bar_h:g}" rx="2" fill="{fill}"/>')
        lab = _truncate(str(labels[i]), 0, 11, lw - 8)
        out.append(f'<text x="{bar_x0 - 7:g}" y="{cy:g}" text-anchor="end" dominant-baseline="central" '
                   f'font-size="11" fill="{INK if is_hl else MUTED}" font-weight="{700 if (hl and is_hl) else 400}">{esc(lab)}</text>')
        out.append(f'<text x="{bar_x0 + w + 5:.2f}" y="{cy:g}" dominant-baseline="central" font-size="11" '
                   f'font-weight="700" fill="{INK}">{esc(vfmt(v))}</text>')
    if source:
        out.append(f'<text x="0" y="{H - 2:g}" font-size="9" fill="{MUTED}">{esc(source)}</text>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------------------------------------------------------- diverging bars
def diverging_bars(labels, values, *, width: float = 380, height: float | None = None,
                   colors=None, pos_color: str = ACCENT, neg_color: str = ACCENT2,
                   digits: int | None = 2, unit: str = "", value_fmt=None,
                   title: str | None = None, subtitle: str | None = None, source: str | None = None,
                   value_pad: float = 52.0, show_labels: bool = True, aria_label: str | None = None) -> str:
    """Horizontal diverging bars around a zero line (contributions, +/- changes).

    values may be positive or negative. `colors` optionally maps label→hex (or list aligned
    with input labels); otherwise positive bars use `pos_color` and negative `neg_color`.
    Value labels sit at the bar ends with an explicit +/− sign.
    """
    labels = list(labels)
    vals = [_num(v) for v in values]
    if len(labels) != len(vals):
        raise ValueError("labels and values must have the same length")
    if not labels:
        raise ValueError("diverging_bars needs at least one label")
    n = len(labels)
    vals_nz = [v for v in vals if v is not None]
    max_pos = max([v for v in vals_nz if v > 0] + [0.0])
    max_neg = max([-v for v in vals_nz if v < 0] + [0.0])
    if max_pos == 0 and max_neg == 0:
        max_pos = 1.0

    def default_fmt(v):
        if v is None:
            return "n/a"
        d = 2 if digits is None else digits
        s = f"{abs(v):,.{d}f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
        sign = "+" if v > 0 else ("−" if v < 0 else "")
        return f"{sign}{s}{unit}"

    vfmt = value_fmt or default_fmt
    top_svg, top = _heading(title, subtitle, width)
    bottom = 6 + (14 if source else 0)
    longest = max(len(str(l)) for l in labels)
    lw = min(max(72.0, longest * 6.3 + 8), width * 0.34)
    pad_val = value_pad
    tx0, tx1 = lw + pad_val, width - pad_val
    track = max(40.0, tx1 - tx0)
    zero = tx0 + (track * max_neg / (max_neg + max_pos) if (max_neg + max_pos) > 0 else track * 0.5)
    pos_w, neg_w = max(0.0, tx1 - zero), max(0.0, zero - tx0)
    row_h = 32.0 if height is None else max(22.0, (height - top - bottom) / n)
    bar_h = min(18.0, row_h * 0.58)
    H = height if height is not None else top + n * row_h + bottom

    out = [_svg_open(width, H, aria_label or title or "Diverging bar chart"), top_svg]
    # zero baseline
    out.append(f'<line x1="{zero:.2f}" y1="{top:g}" x2="{zero:.2f}" y2="{top + n * row_h:g}" stroke="{MUTED}" stroke-width="1"/>')
    for i, v in enumerate(vals):
        cy = top + i * row_h + row_h / 2
        lab = _truncate(str(labels[i]), 0, 11, lw - 8)
        out.append(f'<text x="{lw - 7:g}" y="{cy:g}" text-anchor="end" dominant-baseline="central" font-size="11" '
                   f'font-weight="600" fill="{INK}">{esc(lab)}</text>')
        if v is None:
            continue
        if colors is not None:
            col = colors.get(str(labels[i])) if isinstance(colors, dict) else (colors[i] if i < len(colors) else pos_color)
            col = col or pos_color
        else:
            col = pos_color if v >= 0 else neg_color
        if v >= 0:
            span = pos_w * (v / max_pos) if max_pos > 0 else 0.0
            bx, bw = zero, max(span, 0.0)
        else:
            span = neg_w * ((-v) / max_neg) if max_neg > 0 else 0.0
            bx, bw = zero - span, max(span, 0.0)
        if bw > 0:
            out.append(f'<rect x="{bx:.2f}" y="{cy - bar_h / 2:g}" width="{bw:.2f}" height="{bar_h:g}" rx="2" fill="{col}"/>')
        if show_labels:
            if v >= 0:
                out.append(f'<text x="{zero + bw + 6:.2f}" y="{cy:g}" dominant-baseline="central" font-size="11" '
                           f'font-weight="700" fill="{INK}">{esc(vfmt(v))}</text>')
            else:
                out.append(f'<text x="{zero - bw - 6:.2f}" y="{cy:g}" text-anchor="end" dominant-baseline="central" '
                           f'font-size="11" font-weight="700" fill="{INK}">{esc(vfmt(v))}</text>')
    if source:
        out.append(f'<text x="0" y="{H - 2:g}" font-size="9" fill="{MUTED}">{esc(_truncate(source, 0, 9, width))}</text>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------------------------------------------------------- line chart
def line_chart(x_labels, series, *, width: float = 560, height: float = 300,
               title: str | None = None, subtitle: str | None = None, source: str | None = None,
               highlight: str | None = None, colors=None, y_zero: bool = False,
               digits: int | None = None, value_fmt=None, y_ticks: int = 4,
               context_color: str = "#CBD5E1", aria_label: str | None = None) -> str:
    """Multi-series line chart with direct end labels and collision nudging.

    series = [{"name": "Solar", "values": [12.1, 14.0, None, ...]}, ...]
    x_labels is a list of period labels. `highlight` names the series to accent in
    ACCENT (others become muted context lines); without highlight, categorical
    colors are used in order. Y axis starts at zero only when y_zero=True.
    """
    x_labels = [str(x) for x in x_labels]
    series = [{"name": str(s["name"]), "values": list(s["values"]), **({"color": s["color"]} if s.get("color") else {})} for s in series]
    if not x_labels or not series:
        raise ValueError("line_chart needs x_labels and at least one series")
    n = len(x_labels)
    for s in series:
        if len(s["values"]) != n:
            raise ValueError(f"series '{s['name']}' has {len(s['values'])} values but x_labels has {n}")
    top_svg, top = _heading(title, subtitle, width)
    bottom = 28 + (14 if source else 0)
    left = 44
    multi = len(series) > 1
    right = 92 if multi else 26
    x0, x1 = left, width - right
    y0, y1 = top, height - bottom
    all_vals = [v for s in series for v in (_num(x) for x in s["values"]) if v is not None]
    if not all_vals:
        raise ValueError("line_chart has no numeric values")
    lo, hi, ticks = _nice_bounds(min(all_vals), max(all_vals), ticks=y_ticks, zero=y_zero)

    def sx(i: int) -> float:
        return x0 if n == 1 else x0 + (x1 - x0) * i / (n - 1)

    def sy(v: float) -> float:
        return y1 - (v - lo) / (hi - lo) * (y1 - y0)

    vfmt = value_fmt or (lambda v: fmt(v, digits))
    out = [_svg_open(width, height, aria_label or title or "Line chart"), top_svg]

    # gridlines + y ticks
    for t in ticks:
        if t < lo - 1e-9 or t > hi + 1e-9:
            continue
        yy = sy(t)
        out.append(f'<line x1="{x0:g}" y1="{yy:.2f}" x2="{x1:g}" y2="{yy:.2f}" stroke="{LINE}" stroke-width="0.8"/>')
        out.append(f'<text x="{x0 - 7:g}" y="{yy:.2f}" text-anchor="end" dominant-baseline="central" font-size="10" fill="{MUTED}">{esc(_fmt_tick(t))}</text>')

    # x labels (thin out to <= 8)
    stride = max(1, math.ceil(n / 8))
    for i, lab in enumerate(x_labels):
        if i % stride != 0 and i != n - 1:
            continue
        xx = sx(i)
        anchor = "middle"
        if i == 0:
            anchor = "start"
        elif i == n - 1:
            anchor = "end"
        out.append(f'<text x="{xx:.2f}" y="{y1 + 16:g}" text-anchor="{anchor}" font-size="10" fill="{MUTED}">{esc(_truncate(lab, 12))}</text>')

    pal = list(colors) if colors else CATEGORICAL
    end_labels: list[dict] = []
    for si, s in enumerate(series):
        is_hl = highlight is None or s["name"] == highlight
        base = s.get("color") or (ACCENT if highlight and is_hl else pal[si % len(pal)])
        col = base if is_hl else context_color
        lw = 2.7 if (highlight and is_hl) else (2.0 if not highlight else 1.6)
        d, pen_down, last_pt = "", False, None
        for i, raw in enumerate(s["values"]):
            v = _num(raw)
            if v is None:
                pen_down = False
                last_pt = None
                continue
            xx, yy = sx(i), sy(v)
            d += f"{'L' if pen_down else 'M'}{xx:.2f},{yy:.2f} "
            pen_down = True
            last_pt = (xx, yy)
        if d:
            out.append(f'<path d="{d.strip()}" fill="none" stroke="{col}" stroke-width="{lw}" '
                       f'stroke-linecap="round" stroke-linejoin="round" opacity="{1 if is_hl else 0.85}"/>')
        if last_pt:
            out.append(f'<circle cx="{last_pt[0]:.2f}" cy="{last_pt[1]:.2f}" r="{2.9 if is_hl else 2.2}" fill="{col}" stroke="{SURFACE}" stroke-width="1"/>')
            end_labels.append({"y": last_pt[1], "name": s["name"], "color": INK if is_hl else MUTED,
                               "weight": 700 if (highlight and is_hl) else 600})

    # direct end labels with vertical collision avoidance (placed bottom-up so labels never fall off the plot)
    if multi:
        placed: list[float] = []
        for item in sorted(end_labels, key=lambda e: -e["y"]):
            y = min(item["y"], y1 - 2)
            if placed:
                y = min(y, placed[-1] - 12)
            y = max(y, y0 + 5)
            placed.append(y)
            out.append(f'<text x="{x1 + 8:g}" y="{y:.2f}" dominant-baseline="central" font-size="10.5" '
                       f'font-weight="{item["weight"]}" fill="{item["color"]}">{esc(_truncate(item["name"], 16))}</text>')
    else:
        item = end_labels[0]
        out.append(f'<text x="{x1 + 8:g}" y="{min(max(item["y"], y0 + 6), y1 - 2):.2f}" dominant-baseline="central" '
                   f'font-size="10.5" font-weight="700" fill="{INK}">{esc(_truncate(item["name"], 16))}</text>')

    # baseline
    out.append(f'<line x1="{x0:g}" y1="{y1:g}" x2="{x1:g}" y2="{y1:g}" stroke="{MUTED}" stroke-width="0.8"/>')
    if source:
        out.append(f'<text x="0" y="{height - 2:g}" font-size="9" fill="{MUTED}">{esc(_truncate(source, 0, 9, width))}</text>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------------------------------------------------------- GeoJSON choropleth
def _norm_key(k) -> str:
    return str(k).strip().casefold()


def _mercator_raw(lon: float, lat: float):
    lat = max(-85.0, min(85.0, lat))
    x = math.radians(lon)
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def _equal_earth_raw(lon: float, lat: float):
    A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
    lam, phi = math.radians(lon), math.radians(lat)
    theta = math.asin(math.sqrt(3) / 2 * math.sin(phi))
    t2 = theta * theta
    t6 = t2 * t2 * t2
    denom = 3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1)
    x = 2 * math.sqrt(3) * lam * math.cos(theta) / denom
    y = A4 * theta * t2 ** 4 + A3 * theta * t2 ** 3 + A2 * theta * t2 + A1 * theta
    return x, y


def _polygons(geom: dict):
    """Return list of polygons (each a list of rings) for Polygon / MultiPolygon / GeometryCollection."""
    if not isinstance(geom, dict):
        return []
    t, c = geom.get("type"), geom.get("coordinates")
    if t == "Polygon" and isinstance(c, list):
        return [c]
    if t == "MultiPolygon" and isinstance(c, list):
        return [p for p in c if isinstance(p, list)]
    if t == "GeometryCollection":
        out = []
        for g in geom.get("geometries") or []:
            out.extend(_polygons(g))
        return out
    return []


def _ring_area_centroid(ring):
    """Shoelace area + centroid for a ring of [x, y] points (already projected)."""
    if not ring or len(ring) < 3:
        return 0.0, 0.0, 0.0
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        cross = x1 * y2 - x2 * y1
        a += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    a *= 0.5
    if abs(a) < 1e-12:
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        return 0.0, sum(xs) / len(xs), sum(ys) / len(ys)
    return a, cx / (6 * a), cy / (6 * a)


def choropleth_map(geojson, values, *, join_key: str | None = None, value_key: str = "value",
                   key_key: str = "key", label_key: str | None = None,
                   width: float = 560, height: float = 380, classes: int = 5,
                   method: str = "quantile", colors=None, projection: str = "equalEarth",
                   unit: str = "", digits: int | None = None, value_fmt=None,
                   title: str | None = None, subtitle: str | None = None, source: str | None = None,
                   legend_title: str | None = None, no_data_label: str = "No data",
                   region_labels: bool = True, label_min_area: float = 180.0) -> str:
    """Static SVG choropleth fitted to its slot, with classed legend and no-data color.

    values: dict {region_key: number} OR list of dicts [{"key": ..., "value": ...}, ...].
    join_key: GeoJSON property to match (falls back to feature.id). Keys are compared
              case-insensitively with whitespace trimmed.
    method:   "quantile" (default, equal-count classes) or "equal" (equal-width).
    Returns the SVG string. Unmatched features are shaded NODATA and counted in the legend.
    """
    if not isinstance(geojson, dict) or geojson.get("type") not in ("FeatureCollection", "Feature"):
        raise ValueError("choropleth_map expects a GeoJSON FeatureCollection or Feature")
    features = geojson.get("features") or ([geojson] if geojson.get("type") == "Feature" else [])
    if not features:
        raise ValueError("GeoJSON has no features")

    # normalise values to a dict keyed by normalised region key
    vmap: dict[str, float | None] = {}
    if isinstance(values, dict):
        for k, v in values.items():
            vmap[_norm_key(k)] = _num(v)
    else:
        for row in values:
            if not isinstance(row, dict):
                continue
            k = row.get(key_key, row.get(join_key) if join_key else None)
            if k is None:
                continue
            vmap[_norm_key(k)] = _num(row.get(value_key, row.get("value")))
    raw_vals: dict[str, list] = {}

    def feat_key(f):
        props = f.get("properties") or {}
        k = props.get(join_key) if join_key else (props.get("name") or props.get("id") or f.get("id"))
        if k is None:
            k = f.get("id")
        return k, (None if k is None else _norm_key(k))

    for f in features:
        k, nk = feat_key(f)
        raw_vals[str(k)] = vmap.get(nk) if nk is not None else None
    matched = [v for v in raw_vals.values() if v is not None]

    # class edges — quantile method uses linear interpolation (same as numpy / d3.scaleQuantile)
    base_colors = list(colors) if colors else [SEQ[round(i * (len(SEQ) - 1) / max(classes - 1, 1))] for i in range(classes)]
    colors = list(base_colors)
    edges: list[float] = []
    if matched:
        s = sorted(matched)
        if method == "equal":
            mn, mx = s[0], s[-1]
            if mn == mx:
                edges = [mn, mx + 1e-9]
            else:
                edges = [mn + (mx - mn) * i / len(base_colors) for i in range(len(base_colors) + 1)]
            colors = list(base_colors)
        else:  # quantile
            k = max(1, min(len(base_colors), len(set(s))))
            colors = ([base_colors[round(i * (len(base_colors) - 1) / (k - 1))] for i in range(k)]
                      if k > 1 else base_colors[:1])
            if k == 1:
                edges = [s[0], s[0] + 1e-9]
            else:
                n = len(s)
                edges = [s[0]]
                for i in range(1, k):
                    pos = (n - 1) * i / k
                    lo = int(math.floor(pos)); hi = min(lo + 1, n - 1)
                    edges.append(s[lo] + (s[hi] - s[lo]) * (pos - lo))
                edges.append(s[-1])
                eps = max(abs(s[-1] - s[0]), 1.0) * 1e-9
                for i in range(1, len(edges)):
                    if edges[i] <= edges[i - 1] + 1e-12:
                        edges[i] = edges[i - 1] + eps
    classes = len(colors)

    def class_idx(v):
        if v is None or not edges:
            return None
        i = bisect.bisect_left(edges, v) - 1
        return max(0, min(classes - 1, i))

    # legend entries (computed before layout so wrapping rows are accounted for)
    if digits is None:
        span = (edges[-1] - edges[0]) if len(edges) > 1 else 1.0
        step = span / max(len(edges) - 1, 1)
        digits = 0 if step >= 2 else (1 if step >= 0.2 else 2)
    legend_entries = []
    for i in range(len(edges) - 1):
        lab = f"{fmt(edges[i], digits, '')}–{fmt(edges[i + 1], digits, unit)}"
        legend_entries.append((colors[i], lab))
    un = sum(1 for v in raw_vals.values() if v is None)
    if un:
        legend_entries.append((NODATA, f"{no_data_label} ({un})"))
    pad = 8.0
    sw, sh = 15.0, 8.0
    row_step = 14.0
    legend_rows = 1
    cx_test = 0.0
    for _, lab in legend_entries:
        wneed = _text_w(lab, 9) + sw + 6 + 8
        if cx_test + wneed > width - 2 * pad and cx_test > 0:
            legend_rows += 1
            cx_test = 0.0
        cx_test += wneed
    legend_h = (14 if legend_title else 0) + legend_rows * row_step

    # projection fit
    raw_fn = _equal_earth_raw if projection == "equalEarth" else _mercator_raw
    if projection not in ("equalEarth", "mercator"):
        raise ValueError("projection must be 'equalEarth' or 'mercator'")
    top_svg, top = _heading(title, subtitle, width)
    bottom = 14 + (14 if source else 0)
    gap_legend = legend_h + 6
    inner_w, inner_h = width - 2 * pad, height - top - bottom - gap_legend
    if inner_h < 40:
        raise ValueError("choropleth_map height is too small for the heading/legend; increase height")

    feats = []
    for f in features:
        polys = _polygons(f.get("geometry") or {})
        k, nk = feat_key(f)
        v = vmap.get(nk) if nk is not None else None
        v = _num(v)
        projected = []
        for poly in polys:
            rings = []
            for ring in poly:
                pts = []
                for pos in ring or []:
                    if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                        yy = _num(pos[1]); xx = _num(pos[0])
                        if xx is not None and yy is not None:
                            pts.append(raw_fn(xx, yy))
                if len(pts) >= 3:
                    rings.append(pts)
            if rings:
                projected.append(rings)
        feats.append({"f": f, "key": k, "value": v, "polys": projected})
    all_pts = [p for ft in feats for poly in ft["polys"] for ring in poly for p in ring]
    if not all_pts:
        raise ValueError("no valid polygon coordinates found in GeoJSON")
    minx = min(p[0] for p in all_pts); maxx = max(p[0] for p in all_pts)
    miny = min(p[1] for p in all_pts); maxy = max(p[1] for p in all_pts)
    sx = (inner_w) / max(maxx - minx, 1e-9)
    sy = (inner_h) / max(maxy - miny, 1e-9)
    scale = min(sx, sy)
    offx = pad + (inner_w - (maxx - minx) * scale) / 2
    offy = top + (inner_h - (maxy - miny) * scale) / 2

    def prj(p):
        return offx + (p[0] - minx) * scale, offy + (maxy - p[1]) * scale

    vfmt = value_fmt or (lambda v: fmt(v, digits, unit))
    out = [_svg_open(width, height, title or "Choropleth map"), top_svg]
    labels_out = []
    for ft in feats:
        idx = class_idx(ft["value"])
        fill = colors[idx] if idx is not None else NODATA
        d = ""
        best_ring = None
        best_area = 0.0
        for poly in ft["polys"]:
            for ring in poly:
                pts = [prj(p) for p in ring]
                d += "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z "
                a, cx, cy = _ring_area_centroid(pts)
                if abs(a) > abs(best_area):
                    best_area, best_ring = a, (cx, cy)
        props = ft["f"].get("properties") or {}
        name = props.get(label_key) if label_key else None
        name = name if name is not None else (ft["key"] if ft["key"] is not None else "Region")
        tip = f"{name}: {vfmt(ft['value']) if ft['value'] is not None else no_data_label}"
        if d:
            out.append(f'<path d="{d.strip()}" fill="{fill}" stroke="{SURFACE}" stroke-width="0.7" '
                       f'stroke-linejoin="round" fill-rule="evenodd"><title>{esc(tip)}</title></path>')
        if region_labels and best_ring and abs(best_area) >= label_min_area:
            # pick ink or white text, whichever contrasts more with the region fill;
            # the halo uses the opposite colour so a label spilling past its region stays readable
            txt_col = SURFACE if _contrast(SURFACE, fill) > _contrast(INK, fill) else INK
            halo = INK if txt_col == SURFACE else SURFACE
            labels_out.append((best_ring[0], best_ring[1], _truncate(str(name), 14), txt_col, halo))
    for x, y, txt, col, halo in labels_out:
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="central" '
                   f'font-size="9.5" font-weight="600" fill="{col}" stroke="{halo}" stroke-width="2.2" '
                   f'stroke-linejoin="round" paint-order="stroke">{esc(txt)}</text>')

    # legend
    lx = pad
    ly = height - bottom - gap_legend + 12
    if legend_title:
        out.append(f'<text x="{lx:g}" y="{ly - 1:g}" font-size="9.5" font-weight="700" fill="{INK}">{esc(legend_title)}</text>')
        ly += 13
    cx = lx
    for i, (col, lab) in enumerate(legend_entries):
        wneed = _text_w(lab, 9) + sw + 6 + 8
        if cx + wneed > width - pad and cx > lx:
            cx = lx
            ly += row_step
        out.append(f'<rect x="{cx:g}" y="{ly:g}" width="{sw:g}" height="{sh:g}" rx="1" fill="{col}"'
                   + (f' stroke="{LINE}" stroke-width="0.6"' if col == NODATA else "") + "/>")
        out.append(f'<text x="{cx + sw + 4:g}" y="{ly + sh / 2:g}" dominant-baseline="central" font-size="9" fill="{INK}">{esc(lab)}</text>')
        cx += wneed
    if source:
        out.append(f'<text x="0" y="{height - 2:g}" font-size="9" fill="{MUTED}">{esc(_truncate(source, 0, 9, width))}</text>')
    out.append("</svg>")
    return "".join(out)


def map_join_report(geojson: dict, values, *, join_key: str | None = None, key_key: str = "key") -> dict:
    """Convenience audit: which GeoJSON regions matched, which data keys were unused."""
    feats = geojson.get("features", []) if isinstance(geojson, dict) else []
    nd = {}
    if isinstance(values, dict):
        nd = {_norm_key(k): k for k in values}
    else:
        for r in values or []:
            if isinstance(r, dict) and r.get(key_key, r.get(join_key)) is not None:
                nd[_norm_key(r.get(key_key, r.get(join_key)))] = r.get(key_key, r.get(join_key))
    used, missing = [], []
    for f in feats:
        props = f.get("properties") or {}
        k = props.get(join_key) if join_key else (props.get("name") or props.get("id") or f.get("id"))
        nk = _norm_key(k) if k is not None else None
        (used if nk in nd else missing).append(k)
    unused = [orig for nk, orig in nd.items() if nk not in {_norm_key(u) for u in used}]
    return {"features": len(feats), "matched": len(used), "unmatched_features": missing, "unused_data_keys": unused}


# ----------------------------------------------------------------------------- KPI strip (HTML)
def kpi_strip(items, *, columns: int | None = None, accent: str = ACCENT, gap: str = "4mm") -> str:
    """HTML grid of KPI cards with inline styles (safe for print, no external CSS).

    items = [{"display": "38.4%", "label": "Solar share", "caption": "2024, 6 districts", "accent": True}, ...]
    """
    cards = []
    for it in items:
        value = it.get("display")
        if value is None:
            value = fmt(it.get("value"), it.get("digits"), it.get("unit", ""))
        top_color = accent if it.get("accent") else INK
        cap = it.get("caption")
        cards.append(
            '<div style="background:#FFFFFF;border:1px solid #DED8CC;border-top:3px solid ' + top_color + ';'
            'padding:7pt 8pt 6pt;min-width:0;">'
            f'<div style="font:700 21pt/1.05 {SERIF};color:{top_color};letter-spacing:-0.01em;">{esc(value)}</div>'
            f'<div style="font:700 7.5pt/1.25 {FONT};letter-spacing:.08em;text-transform:uppercase;color:{INK};margin-top:4pt;">{esc(it.get("label", ""))}</div>'
            + (f'<div style="font:400 7pt/1.3 {FONT};color:{MUTED};margin-top:2pt;">{esc(cap)}</div>' if cap else "")
            + "</div>"
        )
    n = columns or max(1, len(cards))
    return (f'<div style="display:grid;grid-template-columns:repeat({n},minmax(0,1fr));gap:{gap};">'
            + "".join(cards) + "</div>")


# ----------------------------------------------------------------------------- self-test
if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    demo_geo = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "Northland"}, "geometry": {"type": "Polygon", "coordinates": [[[95, 2], [104, 2], [104, 7], [95, 7], [95, 2]]]}},
            {"type": "Feature", "properties": {"name": "Westreach"}, "geometry": {"type": "Polygon", "coordinates": [[[105, 1], [112, 0], [113, 6], [105, 6], [105, 1]]]}},
            {"type": "Feature", "properties": {"name": "Central"}, "geometry": {"type": "Polygon", "coordinates": [[[113, -1], [121, -1], [121, 5], [113, 5], [113, -1]]]}},
            {"type": "Feature", "properties": {"name": "South Isles"}, "geometry": {"type": "MultiPolygon", "coordinates": [[[[122, -4], [128, -4], [128, 1], [122, 1], [122, -4]]], [[[124, -8], [130, -8], [130, -5.5], [124, -5.5], [124, -8]]]]}},
            {"type": "Feature", "properties": {"name": "East Cape"}, "geometry": {"type": "Polygon", "coordinates": [[[130, 0], [138, 0], [138, 4], [130, 4], [130, 0]]]}},
        ],
    }
    said_vals = {"Northland": 12.4, "Westreach": 27.8, "Central": 41.6, "South Isles": 33.2}
    parts = [
        "<!doctype html><meta charset='utf-8'><body style='background:#F7F4EE;font-family:Segoe UI,Arial,sans-serif;padding:24px;max-width:760px;margin:auto'>",
        kpi_strip([{"display": "38.4%", "label": "Hero share", "caption": "2024 · 6 districts", "accent": True},
                   {"display": "2,140", "label": "Installed units", "caption": "up 12% vs 2023"},
                   {"display": "12 days", "label": "Avg. wait", "caption": "down from 19"}]),
        "<div style='margin-top:24px'>",
        bar_chart(["District A", "District B", "District C", "District D", "District E", "District F"],
                  [42, 36, 29, 18, 11, 3], highlight="District F", unit="%", title="District A leads, but District F is the laggard",
                  subtitle="Share of electricity from solar, 2024", source="Source: Sample data", width=620),
        "</div><div style='margin-top:24px'>",
        line_chart(["2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024"],
                   [{"name": "District A", "values": [8, 10, 13, 15, 19, 23, 28, 32, 37, 42]},
                    {"name": "District B", "values": [7, 8, 10, 12, 15, 18, 22, 27, 31, 36]},
                    {"name": "District F", "values": [1, 1, 1, 2, 2, 2, 2, 3, 3, 3]}],
                   highlight="District A", title="District A has tripled its solar share since 2015",
                   subtitle="Share of electricity from solar, %, 2015–2024", source="Source: Sample data", width=620, height=300),
        "</div><div style='margin-top:24px'>",
        choropleth_map(demo_geo, said_vals, join_key="name", title="The north-east leads on solar share",
                       subtitle="Share of electricity from solar, 2024", unit="%", digits=1, legend_title="Solar share",
                       source="Boundaries: sample data for template preview", width=620, height=400, classes=5),
        "</div></body>",
    ]
    html_out = "".join(parts)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "output" / "_chart_svg_selftest.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html_out, encoding="utf-8")
    print(f"Wrote self-test preview: {target}")
    print(map_join_report(demo_geo, said_vals, join_key="name"))
