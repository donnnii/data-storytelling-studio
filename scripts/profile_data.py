#!/usr/bin/env python3
"""Profile datasets in any common format and write a Markdown + JSON report.

Usage:
    python scripts/profile_data.py input --out input/_profile.md --json input/_profile.json
    python scripts/profile_data.py sales.xlsx notes.csv region.geojson

Supported: .csv .tsv .txt .xlsx .xlsm .xls .ods .json .jsonl .ndjson .geojson
           .parquet .sqlite .db .docx (Word manuscripts: paragraphs, tables, figures)

The report lists every sheet/table with shape, columns, types, missingness, ranges,
top values, quality flags, and sample rows. GeoJSON files get geometry/CRS/join-key
checks instead of a plain table profile. Nothing in the input is modified.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    print("ERROR: pandas is required. Install it with: pip install pandas openpyxl", file=sys.stderr)
    raise SystemExit(2)

SUPPORTED = {
    ".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".xls", ".ods", ".json", ".jsonl",
    ".ndjson", ".geojson", ".parquet", ".sqlite", ".db", ".docx",
}
EXCEL_EXT = {".xlsx", ".xlsm", ".xls", ".ods"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "output", "_site"}


# ----------------------------------------------------------------------------- helpers
def _to_py(v):
    """Convert numpy / pandas scalars to JSON-serialisable Python values."""
    try:
        if v is None:
            return None
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        if hasattr(v, "item"):
            v = v.item()
        if isinstance(v, (pd.Timestamp, datetime)):
            return v.isoformat()
        if isinstance(v, (str, int, float, bool)):
            return v
        if v is pd.NA or v is pd.NaT:
            return None
        return str(v)
    except Exception:
        return str(v)


def _round(v, nd=3):
    v = _to_py(v)
    if isinstance(v, float):
        return round(v, nd)
    return v


def _cell(v, maxlen: int = 48) -> str:
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except Exception:
        pass
    s = str(_to_py(v) if not isinstance(v, str) else v).replace("\n", " ").replace("|", "\\|").strip()
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= maxlen else s[: maxlen - 1] + "…"


def _md_escape(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def _md_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(_md_escape(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(_md_escape(c) for c in r) + " |")
    return "\n".join(out)


def _decode(raw: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def _guess_delimiter(sample: str) -> str:
    lines = [ln for ln in sample.splitlines() if ln.strip()][:8]
    if not lines:
        return ","
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines), delimiters=",;\t|")
        if dialect.delimiter in ",;\t|":
            return dialect.delimiter
    except Exception:
        pass
    counts = {d: sum(ln.count(d) for ln in lines) for d in [",", ";", "\t", "|"]}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] > 0 else ","


DECIMAL_COMMA_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})*,\d+$")


def _mostly_decimal_comma(series: pd.Series) -> bool:
    vals = series.dropna().astype(str).str.strip()
    vals = vals[vals != ""]
    if len(vals) < 3:
        return False
    hits = vals.str.match(DECIMAL_COMMA_RE).sum()
    return hits / len(vals) >= 0.8


NUM_TEXT_RE = re.compile(r"^[-+]?[\d\s,.\u00a0]+%?$")


def _numeric_from_text(series: pd.Series):
    """Try to parse a text column as numbers. Returns (series_or_None, share_ok)."""
    vals = series.dropna().astype(str).str.strip()
    vals = vals[vals != ""]
    if len(vals) == 0:
        return None, 0.0
    # Avoid treating IDs with leading zeros or very long digit strings as numbers.
    leading_zero = vals.str.match(r"^0\d+$").mean()
    cleaned = vals.str.replace("%", "", regex=False).str.replace(",", "", regex=False).str.replace("\u00a0", "", regex=False).str.strip()
    conv = pd.to_numeric(cleaned, errors="coerce")
    share = float(conv.notna().mean())
    if share >= 0.9 and leading_zero < 0.5:
        return conv, share
    return None, share


def _is_object(s: pd.Series) -> bool:
    return s.dtype == object or str(s.dtype) in ("string", "category")


def _top_values(s: pd.Series, n: int = 6) -> list[dict]:
    vc = s.value_counts(dropna=True).head(n)
    total = int(s.notna().sum()) or 1
    return [{"value": _cell(idx, 40), "count": int(c), "pct": round(100 * c / total, 1)} for idx, c in vc.items()]


# ----------------------------------------------------------------------------- profiling a table
def profile_df(df: pd.DataFrame, name: str, sample_rows: int = 5) -> dict:
    rows, cols = int(df.shape[0]), int(df.shape[1])
    flags: list[str] = []
    columns: list[dict] = []

    try:
        dup = int(df.duplicated().sum())
    except Exception:
        dup = 0
    if dup:
        flags.append(f"{dup} duplicate row(s) ({round(100 * dup / max(rows, 1), 1)}% of rows)")

    # rows that look like totals / subtotals
    if rows:
        total_rows = 0
        for c in df.columns:
            if _is_object(df[c]):
                vals = df[c].astype(str).str.strip()
                total_rows = max(total_rows, int(vals.str.match(r"^(grand\s+)?total\b|^subtotal\b|^sum$|^all$|^jumlah$|^total", case=False, na=False).sum()))
        if total_rows:
            flags.append(f"~{total_rows} row(s) look like totals/subtotals — exclude them from detail data and use for checks")

    for c in df.columns:
        s = df[c]
        non_null = int(s.notna().sum())
        missing = rows - non_null
        missing_pct = round(100 * missing / rows, 1) if rows else 0.0
        try:
            uniq = int(s.nunique(dropna=True))
        except Exception:
            uniq = 0
        info: dict = {
            "name": str(c),
            "dtype": str(s.dtype),
            "non_null": non_null,
            "missing": missing,
            "missing_pct": missing_pct,
            "unique": uniq,
            "examples": [_cell(v, 40) for v in s.dropna().unique()[:3]],
        }

        if pd.api.types.is_bool_dtype(s):
            info["kind"] = "boolean"
            info["top"] = _top_values(s.astype(str))
        elif pd.api.types.is_numeric_dtype(s):
            info["kind"] = "numeric"
            d = s.dropna()
            if len(d):
                q1, q3 = d.quantile(0.25), d.quantile(0.75)
                iqr = q3 - q1
                info.update({
                    "min": _round(d.min()), "max": _round(d.max()), "mean": _round(d.mean()),
                    "median": _round(d.median()), "std": _round(d.std()),
                    "zeros": int((d == 0).sum()), "negatives": int((d < 0).sum()),
                    "outliers_iqr": int(((d < q1 - 1.5 * iqr) | (d > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0,
                })
        elif pd.api.types.is_datetime64_any_dtype(s):
            info["kind"] = "datetime"
            d = s.dropna()
            if len(d):
                info["min"] = _to_py(d.min())
                info["max"] = _to_py(d.max())
        else:
            info["kind"] = "categorical" if uniq <= max(30, rows * 0.2) else "text/id"
            info["top"] = _top_values(s)
            if uniq <= 40:
                info["all_values"] = [_cell(v, 40) for v in sorted(map(str, s.dropna().unique()))]
            # numeric-looking text?
            if rows and non_null:
                conv, share = _numeric_from_text(s)
                if conv is not None:
                    info["kind"] = "text-number"
                    info["numeric_share"] = round(share, 3)
                    info.update({
                        "min": _round(conv.min()), "max": _round(conv.max()),
                        "mean": _round(conv.mean()), "median": _round(conv.median()),
                    })
                    flags.append(f"column '{c}' looks numeric but is stored as text ({round(100 * share)}% parseable)")
                elif re.search(r"date|time|period|month|year|tanggal|tahun|bulan", str(c), re.I) and not any(
                    pd.api.types.is_datetime64_any_dtype(df[x]) for x in df.columns
                ):
                    import warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        parsed = pd.to_datetime(s, errors="coerce")
                    # only flag if the text really looks like dates (contains separators or month names), not bare years/numbers
                    if parsed.notna().mean() >= 0.9 and s.dropna().astype(str).str.contains(r"[-/]|[A-Za-z]{3}", regex=True).mean() >= 0.8:
                        flags.append(f"column '{c}' looks like dates stored as text")
        if rows:
            if missing_pct == 100:
                flags.append(f"column '{c}' is completely empty")
            elif missing_pct >= 30:
                flags.append(f"column '{c}' has {missing_pct}% missing values ({missing}/{rows})")
            if uniq <= 1 and non_null > 0 and rows > 1:
                flags.append(f"column '{c}' is constant ({_cell(info['examples'][0] if info['examples'] else '', 24)})")
            if info["kind"] in ("categorical", "text/id") and non_null and uniq / non_null > 0.9 and uniq > 20 and rows > 20:
                flags.append(f"column '{c}' is likely an identifier ({uniq} unique of {non_null})")
            if info["kind"] == "numeric" and info.get("negatives", 0) and info.get("min", 0) < -900:
                flags.append(f"column '{c}' has very negative values (min {info['min']}) — possible sentinel codes like -999")
        columns.append(info)

    sample_df = pd.concat([df.head(sample_rows), df.tail(2)]).drop_duplicates() if rows else df.head(0)
    sample = [{str(c): _cell(row[c], 60) for c in df.columns} for _, row in sample_df.iterrows()]

    return {
        "name": name, "rows": rows, "cols": cols,
        "memory_kb": round(float(df.memory_usage(deep=True).sum()) / 1024, 1) if cols else 0.0,
        "duplicate_rows": dup, "flags": flags, "columns": columns, "sample": sample,
    }


# ----------------------------------------------------------------------------- readers
def read_csv_smart(path: Path):
    raw = path.read_bytes()[:65536]
    sample, _ = _decode(raw)
    sep = _guess_delimiter(sample)
    last_err: Exception | None = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(path, sep=sep, encoding=enc, low_memory=False)
            note = {"encoding": enc, "delimiter": sep, "decimal_comma": False}
            if df.shape[1] == 1 and sep != ",":
                df = pd.read_csv(path, sep=",", encoding=enc, low_memory=False)
                note["delimiter"] = ","
            if any(_mostly_decimal_comma(df[c]) for c in df.columns[:60] if _is_object(df[c])):
                df = pd.read_csv(path, sep=note["delimiter"], encoding=enc, decimal=",", low_memory=False)
                note["decimal_comma"] = True
            return df, note
        except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as exc:
            last_err = exc
            continue
    raise RuntimeError(f"Could not parse delimited file: {last_err}")


def read_excel_sheets(path: Path, suffix: str):
    """Return list of (sheet_name, df, note, sheet_state). Uses smart header detection."""
    if suffix == ".ods":
        try:
            xl = pd.ExcelFile(path, engine="odf")
        except ImportError as exc:
            raise RuntimeError("Reading .ods needs odfpy (pip install odfpy), or export the file as .xlsx") from exc
    else:
        engine = "xlrd" if suffix == ".xls" else "openpyxl"
        xl = pd.ExcelFile(path, engine=engine)
    states: dict[str, str] = {}
    try:
        book = xl.book
        for s in xl.sheet_names:
            try:
                states[s] = str(book[s].sheet_state)
            except Exception:
                pass
    except Exception:
        pass
    out = []
    for sheet in xl.sheet_names:
        raw = xl.parse(sheet, header=None)
        note = ""
        if raw.empty:
            df = raw
        else:
            counts = raw.head(15).notna().sum(axis=1)
            best = int(counts.idxmax()) if len(counts) else 0
            if counts.max() >= 2 and best > 0:
                df = xl.parse(sheet, header=best)
                note = f"header row auto-detected at row {best + 1} (1-based); {best} leading row(s) treated as title/notes"
            else:
                df = xl.parse(sheet, header=0)
            # remove rows/columns that are completely empty
            df = df.dropna(axis=0, how="all").dropna(axis=1, how="all")
        out.append((sheet, df, note, states.get(sheet, "unknown")))
    return out


def _propagate_note(note: str, meta: dict) -> None:
    if note:
        meta.setdefault("notes", []).append(note)


# ----------------------------------------------------------------------------- GeoJSON
def _iter_positions(obj):
    if isinstance(obj, (list, tuple)):
        if len(obj) >= 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in obj[:2]):
            yield float(obj[0]), float(obj[1])
            # ignore extra dimensions / nested rings beyond the pair
            if isinstance(obj[0], (list, tuple)):
                return
        else:
            for item in obj:
                yield from _iter_positions(item)


def _iter_rings(geom: dict):
    """Yield coordinate rings (lists of positions) from a geometry."""
    if not isinstance(geom, dict):
        return
    t, coords = geom.get("type"), geom.get("coordinates")
    if t == "Polygon" and isinstance(coords, list):
        yield from coords
    elif t == "MultiPolygon" and isinstance(coords, list):
        for poly in coords:
            if isinstance(poly, list):
                yield from poly
    elif t == "GeometryCollection":
        for g in geom.get("geometries") or []:
            yield from _iter_rings(g)


def profile_geojson(path: Path, sample_rows: int = 5) -> dict:
    size = path.stat().st_size
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return {"format": "geojson", "path": str(path), "error": f"Invalid JSON: {exc}", "geo": None}
    top_type = obj.get("type") if isinstance(obj, dict) else type(obj).__name__
    features = obj.get("features", []) if isinstance(obj, dict) and obj.get("type") == "FeatureCollection" else (
        [obj] if isinstance(obj, dict) and obj.get("type") == "Feature" else []
    )
    flags: list[str] = []
    geom_types = Counter()
    keys = Counter()
    empty_geom = 0
    invalid = 0
    has_validity = False
    try:
        from shapely.geometry import shape  # type: ignore
        has_validity = True
    except Exception:
        shape = None  # type: ignore

    xs: list[float] = []
    ys: list[float] = []
    for f in features:
        if not isinstance(f, dict):
            continue
        g = f.get("geometry")
        if not g:
            empty_geom += 1
        else:
            geom_types[str(g.get("type"))] += 1
            for ring in _iter_rings(g):
                for pos in _iter_positions(ring):
                    if len(pos) == 2:
                        xs.append(pos[0]); ys.append(pos[1])
            if shape is not None:
                try:
                    if not shape(g).is_valid:
                        invalid += 1
                except Exception:
                    invalid += 1
        props = f.get("properties") or {}
        if isinstance(props, dict):
            for k in props.keys():
                keys[str(k)] += 1

    props_list = [f.get("properties") if isinstance(f, dict) and isinstance(f.get("properties"), dict) else {} for f in features]
    try:
        props_df = pd.json_normalize(props_list) if props_list else pd.DataFrame()
    except Exception:
        props_df = pd.DataFrame()

    bbox = None
    if xs and ys:
        bbox = [min(xs), min(ys), max(xs), max(ys)]
        if min(xs) < -180 or max(xs) > 180 or min(ys) < -90 or max(ys) > 90:
            flags.append("coordinates fall outside lon/lat range (lon -180..180, lat -90..90) — the file is probably projected, not WGS84")
        if -1 <= min(xs) and max(xs) <= 1 and -1 <= min(ys) and max(ys) <= 1:
            flags.append("coordinates look normalized (0–1) rather than lon/lat degrees")
    else:
        flags.append("no coordinates could be read from the features")
    crs = obj.get("crs") if isinstance(obj, dict) else None
    if crs:
        flags.append(f"file declares a crs member: {json.dumps(crs)[:120]} — ensure it is WGS84 lon/lat (EPSG:4326)")
    if not features:
        flags.append("no features found (expected type FeatureCollection or Feature)")
    if empty_geom:
        flags.append(f"{empty_geom} feature(s) have null/empty geometry")
    if invalid:
        flags.append(f"{invalid} feature(s) have invalid geometry (shapely is_valid=False) — repair before mapping")
    if top_type not in ("FeatureCollection", "Feature"):
        flags.append(f"top-level type is '{top_type}', not FeatureCollection/Feature")
    if size > 1_000_000:
        flags.append(f"file is {round(size / 1e6, 1)} MB — simplify geometry and drop unused properties before embedding in HTML")
    if not props_df.empty:
        ids = []
        for c in props_df.columns:
            non_null = int(props_df[c].notna().sum())
            nun = int(props_df[c].nunique(dropna=True))
            if non_null >= len(features) * 0.95 and nun >= len(features) * 0.95:
                ids.append(c)
        if ids:
            flags.append("candidate join key(s) with unique values: " + ", ".join(f"'{c}'" for c in ids[:6]))
        else:
            flags.append("no single property is unique across all features — check how you will join data (multi-column key?)")
    missing_keys = [k for k, c in keys.items() if c < len(features)]
    if missing_keys and len(missing_keys) <= 8:
        flags.append("properties missing in some features: " + ", ".join(missing_keys))

    table = profile_df(props_df, "properties", sample_rows) if not props_df.empty else None
    return {
        "format": "geojson", "path": str(path), "size_bytes": size,
        "geo": {
            "top_type": top_type, "feature_count": len(features), "geometry_types": dict(geom_types),
            "property_keys": dict(keys), "bbox": [_round(b, 5) for b in bbox] if bbox else None,
            "crs_member": bool(crs), "empty_geometries": empty_geom, "invalid_geometries": invalid,
            "validity_checked": has_validity, "flags": flags,
        },
        "tables": [table] if table else [],
    }


# ----------------------------------------------------------------------------- Word manuscripts
PLACEHOLDER_RE = re.compile(r"\[(?:Nama Penulis|Nama|Author|email@|Instansi|Institusi|Universitas|Departemen|Affiliation|DOI|URL)[^\]]*\]")


def _docx_table_rows(tbl) -> list[list[str]]:
    rows = []
    for r in tbl.rows:
        cells, prev = [], None
        for c in r.cells:
            cells.append("" if c._tc is prev else re.sub(r"\s+", " ", c.text).strip())
            prev = c._tc
        rows.append(cells)
    return rows


def profile_docx(path: Path, sample_rows: int = 5) -> dict:
    """Profile a Word manuscript: body stats, placeholders, captions, and every table as a table."""
    try:
        import docx
        from docx.oxml.ns import qn
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        return {"format": "docx", "notes": [], "tables": [], "error": "python-docx is not installed (pip install python-docx)"}
    try:
        doc = docx.Document(str(path))
    except Exception as exc:
        return {"format": "docx", "notes": [], "tables": [], "error": f"Cannot open DOCX: {exc}"}
    paras = doc.paragraphs
    body_text = "\n".join(p.text for p in paras)
    words = len(re.findall(r"\b\w+\b", body_text))
    styles = Counter(p.style.name for p in paras if p.text.strip())
    notes = [
        f"{len(paras)} paragraphs, {len(doc.tables)} tables, {len(doc.inline_shapes)} inline figures, ~{words:,} words in body paragraphs",
        "paragraph styles: " + ", ".join(f"{k} x {v}" for k, v in styles.most_common(5)),
    ]
    firsts = [re.sub(r"\s+", " ", p.text).strip() for p in paras if p.text.strip()][:3]
    if firsts:
        notes.append("first paragraphs: " + " | ".join(s[:140] for s in firsts))
    ph = sorted(set(PLACEHOLDER_RE.findall(body_text)))
    if ph:
        notes.append("draft placeholders found (authors/affiliations/DOI may be unfinished): " + ", ".join(ph[:8]))
    fig_caps = re.findall(r"^\s*(?:Gambar|Figure|Fig\.?)\s+\d+[^\n]{0,140}", body_text, re.M)
    tab_caps = re.findall(r"^\s*(?:Tabel|Table)\s+\d+[^\n]{0,140}", body_text, re.M)
    if fig_caps:
        notes.append(f"{len(fig_caps)} figure captions found (e.g. {fig_caps[0].strip()[:100]})")
    if tab_caps:
        notes.append(f"{len(tab_caps)} table captions found (e.g. {tab_caps[0].strip()[:100]})")
    if doc.inline_shapes and not fig_caps:
        notes.append("figures have no numbered captions — check what each image shows manually")

    tables = []
    idx = 0
    for t_elm in doc.element.body.iterchildren():
        if t_elm.tag != qn("w:tbl"):
            continue
        idx += 1
        # caption = nearest preceding non-empty paragraph
        cap, sib = "", t_elm.getprevious()
        while sib is not None:
            if sib.tag == qn("w:p"):
                txt = Paragraph(sib, doc).text.strip()
                if txt:
                    cap = txt if re.match(r"^\s*(Tabel|Table)\s+\d+", txt, re.I) else ""
                    break
            sib = sib.getprevious()
        rows = _docx_table_rows(Table(t_elm, doc))
        if not rows:
            continue
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]
        header, data = rows[0], rows[1:]
        names, seen = [], {}
        for j, h in enumerate(header):
            nm = str(h).strip() or f"col_{j + 1}"
            seen[nm] = seen.get(nm, 0) + 1
            names.append(nm if seen[nm] == 1 else f"{nm}_{seen[nm]}")
        df = pd.DataFrame(data, columns=names)
        info = profile_df(df, f"Tabel {idx}", sample_rows)
        info["note"] = (cap[:160] if cap else "caption not detected — check which table this is")
        tables.append(info)
    if not tables:
        notes.append("no tables found — narrative-only document; extract numbers from text manually")
    return {"format": "docx", "notes": notes, "tables": tables,
            "docx": {"figure_captions": len(fig_caps), "table_captions": len(tab_caps), "inline_figures": len(doc.inline_shapes)}}


# ----------------------------------------------------------------------------- top-level dispatcher
def profile_file(path: Path, sample_rows: int = 5) -> dict:
    suffix = path.suffix.lower()
    base: dict = {"path": str(path), "name": path.name, "format": suffix.lstrip("."), "size_bytes": path.stat().st_size, "tables": [], "notes": []}
    try:
        if suffix in (".geojson",):
            info = profile_geojson(path, sample_rows)
            base.update(info)
            return base

        if suffix == ".docx":
            info = profile_docx(path, sample_rows)
            base.update(info)
            return base

        if suffix in (".csv", ".tsv", ".txt"):
            df, note = read_csv_smart(path)
            base["notes"].append(f"delimiter {note['delimiter']!r}, encoding {note['encoding']}" + (", decimal comma" if note["decimal_comma"] else ""))
            base["tables"].append(profile_df(df, path.stem, sample_rows))
            return base

        if suffix in EXCEL_EXT:
            sheets = read_excel_sheets(path, suffix)
            if not sheets:
                base["notes"].append("workbook has no sheets")
            for sheet, df, note, state in sheets:
                t = profile_df(df, sheet, sample_rows)
                t["sheet_state"] = state
                if note:
                    t["note"] = note
                base["tables"].append(t)
                if state not in ("visible", "unknown"):
                    base["notes"].append(f"sheet '{sheet}' is {state}")
            return base

        if suffix in (".json", ".jsonl", ".ndjson"):
            if suffix == ".json":
                obj = json.loads(path.read_text(encoding="utf-8-sig"))
                if isinstance(obj, dict) and obj.get("type") in ("FeatureCollection", "Feature"):
                    info = profile_geojson(path, sample_rows)
                    base.update(info)
                    return base
                if isinstance(obj, list):
                    df = pd.json_normalize(obj)
                    base["notes"].append(f"top-level JSON array with {len(obj)} record(s)")
                elif isinstance(obj, dict):
                    list_candidates = [(k, v) for k, v in obj.items() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:5])]
                    if list_candidates:
                        k, v = max(list_candidates, key=lambda kv: len(kv[1]))
                        df = pd.json_normalize(v)
                        base["notes"].append(f"profiled list '{k}' ({len(v)} records) found inside the top-level object; other keys: {[x for x in obj if x != k][:10]}")
                    else:
                        df = pd.json_normalize([obj])
                        base["notes"].append("top-level JSON object treated as one record")
                else:
                    raise RuntimeError(f"Unsupported JSON top-level type: {type(obj).__name__}")
            else:
                recs = []
                bad = 0
                for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines()):
                    if not line.strip():
                        continue
                    try:
                        recs.append(json.loads(line))
                    except Exception:
                        bad += 1
                if bad:
                    base["notes"].append(f"{bad} malformed JSONL line(s) skipped")
                df = pd.json_normalize(recs)
            base["tables"].append(profile_df(df, path.stem, sample_rows))
            return base

        if suffix == ".parquet":
            df = pd.read_parquet(path)
            base["tables"].append(profile_df(df, path.stem, sample_rows))
            return base

        if suffix in (".sqlite", ".db"):
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")]
                for name in names:
                    qname = name.replace('"', '""')
                    count = con.execute(f'SELECT COUNT(*) FROM "{qname}"').fetchone()[0]
                    df = pd.read_sql_query(f'SELECT * FROM "{qname}" LIMIT 20000', con)
                    t = profile_df(df, name, sample_rows)
                    t["total_rows"] = int(count)
                    if count > len(df):
                        base["notes"].append(f"table '{name}': profiled first {len(df):,} of {count:,} rows")
                    base["tables"].append(t)
            finally:
                con.close()
            return base

        base["notes"].append(f"Unsupported file type '{suffix}' — skipped")
        return base
    except Exception as exc:
        base["error"] = f"{type(exc).__name__}: {exc}"
        return base


# ----------------------------------------------------------------------------- Markdown rendering
def _col_summary(c: dict) -> str:
    k = c.get("kind")
    if k in ("numeric", "text-number"):
        if "min" not in c:
            return "no values"
        s = f"{c['min']} … {c['max']} (mean {c['mean']}, median {c['median']})"
        extras = []
        if c.get("zeros"):
            extras.append(f"{c['zeros']} zero(s)")
        if c.get("negatives"):
            extras.append(f"{c['negatives']} negative(s)")
        if c.get("outliers_iqr"):
            extras.append(f"{c['outliers_iqr']} IQR outlier(s)")
        return s + (" · " + ", ".join(extras) if extras else "")
    if k == "datetime":
        return f"{c.get('min', '?')} → {c.get('max', '?')}"
    top = c.get("top") or []
    if top:
        return "; ".join(f"{t['value']} ({t['count']}, {t['pct']}%)" for t in top[:5])
    return ", ".join(c.get("examples", [])[:3])


def render_markdown(report: dict, sample_rows: int = 5) -> str:
    L: list[str] = []
    L.append("# Data profile\n")
    L.append(f"Generated: {report['generated']}  ")
    L.append(f"Input: `{report['input']}`  ")
    n_files = len(report["files"])
    n_tables = sum(len(f.get("tables", [])) for f in report["files"])
    L.append(f"Files: {n_files} · Tables: {n_tables}\n")
    L.append("> Read this together with the raw rows. Automated profiles catch shape and type issues; "
             "they cannot tell you whether a column means what its name says.\n")

    # summary
    L.append("## Summary\n")
    rows = []
    for f in report["files"]:
        if f.get("error"):
            rows.append([f["name"], "—", "—", "—", f"ERROR: {f['error']}"])
            continue
        if f.get("geo") is not None:
            g = f["geo"]
            rows.append([f["name"], "GeoJSON", "—", "—", f"{g['feature_count']} features · types {g['geometry_types']} · flags {len(g['flags'])}"])
        for t in f.get("tables", []):
            extra = f"{len(t['flags'])} flag(s)" if t["flags"] else "clean"
            if f.get("notes") and not t["flags"]:
                extra += f"; {len(f['notes'])} file note(s)"
            if t.get("note"):
                extra += "; " + t["note"]
            if t.get("sheet_state") not in (None, "visible", "unknown"):
                extra += f"; sheet {t['sheet_state']}"
            rows.append([f["name"], t["name"], f"{t['rows']:,}", t["cols"], extra])
    L.append(_md_table(["File", "Table / sheet", "Rows", "Cols", "Notes"], rows) + "\n")
    L.append("**Flagged items across all files:**\n")
    any_flag = False
    for f in report["files"]:
        for fl in f.get("notes", []):
            L.append(f"- `{f['name']}` · note: {fl}")
            any_flag = True
        if f.get("error"):
            L.append(f"- `{f['name']}` · ERROR: {f['error']}")
            any_flag = True
        for fl in (f.get("geo") or {}).get("flags", []):
            L.append(f"- `{f['name']}` · GeoJSON: {fl}")
            any_flag = True
        for t in f.get("tables", []):
            for fl in t["flags"]:
                L.append(f"- `{f['name']}` › **{t['name']}**: {fl}")
                any_flag = True
    if not any_flag:
        L.append("- None detected. Still verify semantic meaning and units manually.")
    L.append("")

    # details
    for f in report["files"]:
        L.append(f"## {f['name']}\n")
        L.append(f"`{f['path']}` · {f['format']} · {round(f.get('size_bytes', 0) / 1024, 1)} KB\n")
        for n in f.get("notes", []):
            L.append(f"- {n}")
        if f.get("error"):
            L.append(f"- **ERROR:** {f['error']}\n")
            continue
        geo = f.get("geo")
        if geo:
            L.append("### GeoJSON checks\n")
            L.append(f"- Features: **{geo['feature_count']}**, geometry types: `{geo['geometry_types']}`")
            L.append(f"- Property keys (coverage): `{geo['property_keys']}`")
            L.append(f"- Bounding box [min lon, min lat, max lon, max lat]: `{geo['bbox']}`")
            L.append(f"- Declared CRS member: {geo['crs_member']} · empty geometries: {geo['empty_geometries']} · invalid: {geo['invalid_geometries']} (checked: {geo['validity_checked']})")
            for fl in geo["flags"]:
                L.append(f"- ⚑ {fl}")
            L.append("")
        for t in f.get("tables", []):
            L.append(f"### {t['name']}\n")
            meta_bits = [f"{t['rows']:,} rows × {t['cols']} columns", f"{t['memory_kb']} KB in memory"]
            if t.get("total_rows") is not None and t.get("total_rows") != t["rows"]:
                meta_bits.append(f"{t['total_rows']:,} rows in table (sample profiled)")
            if t.get("sheet_state"):
                meta_bits.append(f"sheet state: {t['sheet_state']}")
            L.append(" · ".join(meta_bits) + "\n")
            if t.get("note"):
                L.append(f"> {t['note']}\n")
            crows = []
            for c in t["columns"]:
                dtype = c["dtype"]
                if c.get("kind") == "text-number":
                    dtype += " (numeric as text)"
                crows.append([
                    c["name"], dtype, f"{c['missing_pct']}%" if t["rows"] else "—", c["unique"],
                    _col_summary(c),
                    ", ".join(c.get("examples", [])[:3]),
                ])
            L.append(_md_table(["Column", "Type", "Missing", "Unique", "Range / top values", "Examples"], crows) + "\n")
            if t["flags"]:
                L.append("**Quality flags**\n")
                for fl in t["flags"]:
                    L.append(f"- ⚑ {fl}")
                L.append("")
            if t["sample"]:
                L.append(f"**Sample rows** (first {min(sample_rows, t['rows'])} + last 2)\n")
                cols = [c["name"] for c in t["columns"]]
                L.append(_md_table(cols, [[r.get(c, "") for c in cols] for r in t["sample"]]) + "\n")
        L.append("")
    return "\n".join(L).rstrip() + "\n"


# ----------------------------------------------------------------------------- CLI
def collect_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            print(f"WARNING: path not found: {p}", file=sys.stderr)
            continue
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if not child.is_file():
                    continue
                if any(part in SKIP_DIRS or part.startswith(".") for part in child.relative_to(path).parts):
                    continue
                if child.suffix.lower() in SUPPORTED and not child.name.startswith("~$"):
                    files.append(child)
        elif path.is_file():
            files.append(path)
        else:
            print(f"WARNING: not a file or directory: {p}", file=sys.stderr)
    # de-duplicate, keep order
    seen = set(); out = []
    for f in files:
        key = str(f.resolve())
        if key not in seen:
            seen.add(key); out.append(f)
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Profile datasets → Markdown + JSON report")
    ap.add_argument("paths", nargs="+", help="Files and/or directories (directories are searched recursively)")
    ap.add_argument("--out", "-o", default="profile.md", help="Markdown output path (default: profile.md)")
    ap.add_argument("--json", dest="json_out", default="profile.json", help="JSON output path (default: profile.json)")
    ap.add_argument("--sample", type=int, default=5, help="Sample rows to show (default 5)")
    ap.add_argument("--no-json", action="store_true", help="Skip JSON output")
    args = ap.parse_args()

    files = collect_files(args.paths)
    if not files:
        print("No supported input files found. Supported: " + ", ".join(sorted(SUPPORTED)))
        return 1

    report = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "input": ", ".join(args.paths), "files": []}
    for f in files:
        print(f"Profiling {f} ...")
        report["files"].append(profile_file(f, args.sample))

    md = render_markdown(report, args.sample)
    out_md = Path(args.out)
    if out_md.parent != Path(""):
        out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    print(f"Markdown report: {out_md}")
    if not args.no_json:
        out_json = Path(args.json_out)
        if out_json.parent != Path(""):
            out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"JSON report:     {out_json}")

    # ASCII-safe console summary
    print("\nSummary:")
    for f in report["files"]:
        if f.get("error"):
            print(f"  [ERROR] {f['name']}: {f['error']}")
            continue
        if f.get("geo") is not None:
            g = f["geo"]
            print(f"  [GEO]   {f['name']}: {g['feature_count']} features, types={g['geometry_types']}, flags={len(g['flags'])}")
        for t in f.get("tables", []):
            print(f"  [TABLE] {f['name']} :: {t['name']}: {t['rows']} rows x {t['cols']} cols, flags={len(t['flags'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
