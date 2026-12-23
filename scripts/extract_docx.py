#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract a Word manuscript (.docx) into text, tables, figures and a readiness summary.

Usage:
    python scripts/extract_docx.py input/report.docx --out-dir output/<project>/data/docx
    python scripts/extract_docx.py input/report.docx --out-dir build/docx --no-figures

Writes (inside --out-dir):
    manuscript.txt      full text in document order, with [Style] tags and tables inlined
    tables.json         all tables as lists of rows
    clean/tables/*.csv  one CSV per table
    figures.json        embedded image order, dimensions, nearest "Figure/Gambar N" caption
    figures/*           extracted images (unless --no-figures)

The source .docx is only read. Requires: python-docx, pillow (pip install python-docx pillow).
For a quick profile without writing files, use: python scripts/profile_data.py file.docx
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

try:
    import docx
    from docx.document import Document as DocxDocument
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError:  # pragma: no cover
    print("ERROR: python-docx is required. Install with: pip install python-docx", file=sys.stderr)
    raise SystemExit(2)

CAPTION_RE = re.compile(r"^\s*(Gambar|Figure|Fig\.?|Tabel|Table)\s+\d+", re.I)
PLACEHOLDER_RE = re.compile(r"\[(?:Nama Penulis|Nama|Author|email@|Instansi|Institusi|Universitas|Departemen|Affiliation|DOI|URL)[^\]]*\]")


def iter_block_items(doc):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def table_to_rows(tbl: Table) -> list[list[str]]:
    rows = []
    for r in tbl.rows:
        cells, prev = [], None
        for c in r.cells:
            cells.append("" if c._tc is prev else re.sub(r"\s+", " ", c.text).strip())
            prev = c._tc
        rows.append(cells)
    return rows


def extract(path: Path, out_dir: Path, save_figures: bool = True) -> dict:
    doc = docx.Document(str(path))
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir, tab_dir = out_dir / "figures", out_dir / "clean" / "tables"
    tab_dir.mkdir(parents=True, exist_ok=True)
    if save_figures:
        fig_dir.mkdir(parents=True, exist_ok=True)

    # ---- figure references in document order
    paragraphs = list(doc.paragraphs)
    refs = []
    for idx, para in enumerate(paragraphs):
        for rid in para._p.xpath(".//a:blip/@r:embed"):
            try:
                fname = Path(str(doc.part.related_parts[rid].partname)).name
            except Exception:
                fname = f"unknown_{rid}.bin"
            cap = ""
            for j in list(range(idx + 1, min(idx + 5, len(paragraphs)))) + list(range(idx - 1, max(-1, idx - 4), -1)):
                t = paragraphs[j].text.strip()
                if CAPTION_RE.match(t):
                    cap = t
                    break
            refs.append({"para_index": idx, "file": fname, "caption": cap})

    media = {}
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.startswith("word/media/") and not n.endswith("/")]
        for name in names:
            fname = Path(name).name
            data = z.read(name)
            info = {"file": fname, "size_kb": round(len(data) / 1024)}
            try:
                from PIL import Image
                with Image.open(io.BytesIO(data)) as im:
                    info.update({"w": im.width, "h": im.height, "format": im.format})
            except Exception:
                info.update({"w": None, "h": None, "format": "?"})
            media[fname] = info
            if save_figures:
                (fig_dir / fname).write_bytes(data)
    figs, seen = [], set()
    for r in refs:
        figs.append({**r, **media.get(r["file"], {})})
        seen.add(r["file"])
    for fname, info in media.items():
        if fname not in seen:
            figs.append({"para_index": None, "caption": "", **info})
    (out_dir / "figures.json").write_text(json.dumps(figs, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- document-order text + tables
    lines, tables, tbl_idx = [], [], 0
    last_texts: list[str] = []
    for block in iter_block_items(doc):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            has_img = bool(block._p.xpath(".//a:blip"))
            if not text and not has_img:
                continue
            style = block.style.name if block.style is not None else "Normal"
            line = f"[{style}]{' [IMAGE]' if has_img else ''} {text}".rstrip()
            lines.append(line)
            if text:
                last_texts.append(text)
                last_texts = last_texts[-3:]
        elif isinstance(block, Table):
            tbl_idx += 1
            rows = table_to_rows(block)
            cap = next((t for t in reversed(last_texts) if re.match(r"^\s*(Tabel|Table)\s+\d+", t, re.I)), "")
            tables.append({"index": tbl_idx, "caption_guess": cap, "rows": rows})
            lines.append(f"[[TABLE {tbl_idx}]]")
            lines.extend(" | ".join(r) for r in rows)
            lines.append(f"[[/TABLE {tbl_idx}]]")
            last_texts.append(cap or f"Tabel {tbl_idx}")
            last_texts = last_texts[-3:]

    (out_dir / "manuscript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "tables.json").write_text(json.dumps(tables, ensure_ascii=False, indent=2), encoding="utf-8")
    for t in tables:
        with (tab_dir / f"table_{t['index']:02d}.csv").open("w", newline="", encoding="utf-8-sig") as fh:
            csv.writer(fh).writerows(t["rows"])

    all_text = "\n".join(lines)
    headings = [ln for ln in lines if ln.startswith("[Heading")]
    return {
        "paragraphs": len(paragraphs), "tables": tables, "figures": figs,
        "words": len(re.findall(r"\b\w+\b", all_text)),
        "placeholders": sorted(set(PLACEHOLDER_RE.findall(all_text))),
        "headings": [re.sub(r"^\[Heading \d\]\s*", "", h) for h in headings],
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Extract a .docx manuscript to text, tables, figures")
    ap.add_argument("docx", help="Path to the .docx file")
    ap.add_argument("--out-dir", required=True, help="Directory for extracted files")
    ap.add_argument("--no-figures", action="store_true", help="List figures but do not write image files")
    args = ap.parse_args()
    path = Path(args.docx)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 2
    out = Path(args.out_dir)
    res = extract(path, out, save_figures=not args.no_figures)
    print(f"Extracted {path.name}: {res['paragraphs']} paragraphs, {len(res['tables'])} tables, {len(res['figures'])} figures, ~{res['words']:,} words")
    print(f"Output -> {out}")
    for t in res["tables"]:
        ncol = max((len(r) for r in t["rows"]), default=0)
        print(f"  Table {t['index']:>2}: {len(t['rows'])} rows x {ncol} cols | {t['caption_guess'][:90]}")
    if res["placeholders"]:
        print("  NOTE placeholders found (draft metadata): " + ", ".join(res["placeholders"][:6]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
