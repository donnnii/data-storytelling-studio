#!/usr/bin/env python3
"""Export a static A4 dashboard-print HTML page to an exact-size PDF and a 300 DPI PNG.

Usage:
    python scripts/export_print.py output/<project>/dashboard-print.html --out-dir output/<project> --name dashboard --png --pdf
    python scripts/export_print.py dashboard-print.html --dpi 300 --name dashboard

The HTML should define its page box with a `.page` element sized in physical units
(e.g. 210mm x 297mm). The exporter measures that element in print media and writes:
  * <name>.pdf  — page size equal to the .page box, backgrounds printed, no margins
  * <name>.png  — screenshot of the first .page element at the requested DPI

It uses an installed Chrome/Edge/Chromium (or Playwright's bundled browser). Override
the browser with the CHROME_PATH environment variable.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from _browser import file_url, launch
except Exception as exc:  # pragma: no cover
    print(f"ERROR: cannot import browser helper: {exc}", file=sys.stderr)
    raise SystemExit(2)

PX_TO_MM = 25.4 / 96.0
PT_TO_MM = 25.4 / 72.0


def _pdf_info(path: Path) -> tuple[int | None, tuple[float, float] | None]:
    """Return (page_count, (width_mm, height_mm) of page 1)."""
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(path))
        n = len(reader.pages)
        box = reader.pages[0].mediabox
        return n, (float(box.width) * PT_TO_MM, float(box.height) * PT_TO_MM)
    except Exception:
        pass
    data = path.read_bytes()
    n = len(re.findall(rb"/Type\s*/Page[^s]", data))
    m = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", data)
    size = None
    if m:
        x0, y0, x1, y1 = (float(v) for v in m.groups())
        size = ((x1 - x0) * PT_TO_MM, (y1 - y0) * PT_TO_MM)
    return (n or None), size


def _png_size(path: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as im:
            return im.size
    except Exception:
        pass
    try:
        data = path.read_bytes()[:24]
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    except Exception:
        pass
    return None


MEASURE_JS = """
() => {
  const pages = [...document.querySelectorAll('.page')];
  const p = pages[0];
  if (!p) {
    return { count: 0, rect: null, scrollW: document.documentElement.scrollWidth, scrollH: document.documentElement.scrollHeight };
  }
  const r = p.getBoundingClientRect();
  return { count: pages.length, rect: { x: r.x, y: r.y, w: r.width, h: r.height },
           scrollW: p.scrollWidth, scrollH: p.scrollHeight, clientW: p.clientWidth, clientH: p.clientHeight };
}
"""

WAIT_READY_JS = """
async () => {
  try { await document.fonts.ready; } catch (e) {}
  const imgs = [...document.querySelectorAll('img')];
  await Promise.all(imgs.map(img => img.complete ? Promise.resolve() :
    new Promise(res => { img.addEventListener('load', res, { once: true }); img.addEventListener('error', res, { once: true }); })));
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return true;
}
"""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Export dashboard-print HTML to PDF + 300 DPI PNG")
    ap.add_argument("html", help="Path to the static dashboard-print HTML file")
    ap.add_argument("--out-dir", default=None, help="Output directory (default: folder of the HTML)")
    ap.add_argument("--name", default=None, help="Output file stem (default: HTML file stem)")
    ap.add_argument("--png", action="store_true", help="Write PNG (default when neither --png nor --pdf is given)")
    ap.add_argument("--pdf", action="store_true", help="Write PDF (default when neither --png nor --pdf is given)")
    ap.add_argument("--dpi", type=int, default=300, help="PNG resolution (default 300)")
    ap.add_argument("--keep-open-ms", type=int, default=0, help="Extra wait in ms before capture (for slow assets)")
    args = ap.parse_args()

    html_path = Path(args.html)
    if not html_path.is_file():
        print(f"ERROR: HTML file not found: {html_path}", file=sys.stderr)
        return 2
    html_path = html_path.resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else html_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.name or html_path.stem
    want_png = args.png or not (args.png or args.pdf)
    want_pdf = args.pdf or not (args.png or args.pdf)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright is required. Install with: pip install playwright", file=sys.stderr)
        return 2

    warnings: list[str] = []
    pdf_path = out_dir / f"{stem}.pdf"
    png_path = out_dir / f"{stem}.png"

    with sync_playwright() as pw:
        try:
            browser = launch(pw)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        try:
            # ---- PDF (print media, exact .page box) ----
            ctx = browser.new_context(viewport={"width": 1400, "height": 1000}, device_scale_factor=1)
            page = ctx.new_page()
            console_errors: list[str] = []
            page.on("pageerror", lambda e: console_errors.append(str(e)))
            page.goto(file_url(html_path), wait_until="load", timeout=60_000)
            page.evaluate(WAIT_READY_JS)
            if args.keep_open_ms:
                page.wait_for_timeout(args.keep_open_ms)
            page.emulate_media(media="print")
            page.wait_for_timeout(120)
            m = page.evaluate(MEASURE_JS)
            if m["rect"]:
                w_mm = m["rect"]["w"] * PX_TO_MM
                h_mm = m["rect"]["h"] * PX_TO_MM
                if m["count"] > 1:
                    warnings.append(f"{m['count']} .page elements found; PDF will contain multiple pages (PNG captures the first)")
            else:
                w_mm, h_mm = 210.0, 297.0
                warnings.append("No .page element found — falling back to A4 page size for export")
            if console_errors:
                warnings.append("JavaScript errors on the page: " + " | ".join(console_errors[:3]))
            if m["rect"] and (m.get("scrollH", 0) > m.get("clientH", 0) + 1 or m.get("scrollW", 0) > m.get("clientW", 0) + 1):
                warnings.append("The first .page box has overflowing content — check the print layout")

            if want_pdf:
                page.pdf(path=str(pdf_path), width=f"{w_mm:.3f}mm", height=f"{h_mm:.3f}mm",
                         print_background=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                         prefer_css_page_size=False)
                n_pages, pdf_mm = _pdf_info(pdf_path)
                info = f"PDF: {pdf_path.name} — {n_pages if n_pages is not None else '?'} page(s)"
                if pdf_mm:
                    info += f", {pdf_mm[0]:.1f} × {pdf_mm[1]:.1f} mm"
                    if abs(pdf_mm[0] - w_mm) > 0.8 or abs(pdf_mm[1] - h_mm) > 0.8:
                        warnings.append(f"PDF page size ({pdf_mm[0]:.1f} × {pdf_mm[1]:.1f} mm) differs from the .page box ({w_mm:.1f} × {h_mm:.1f} mm)")
                print(info)
                if n_pages is not None and n_pages > m["count"] and m["count"] == 1:
                    warnings.append(f"PDF has {n_pages} pages for a single .page — content is spilling onto another page")
            ctx.close()

            # ---- PNG (first .page at target DPI) ----
            if want_png:
                scale = (args.dpi / 96.0)
                ctx2 = browser.new_context(viewport={"width": max(1200, int(m["rect"]["w"]) + 120 if m["rect"] else 1200),
                                                     "height": max(900, int(m["rect"]["h"]) + 120 if m["rect"] else 900)},
                                           device_scale_factor=scale)
                page2 = ctx2.new_page()
                page2.goto(file_url(html_path), wait_until="load", timeout=60_000)
                page2.evaluate(WAIT_READY_JS)
                if args.keep_open_ms:
                    page2.wait_for_timeout(args.keep_open_ms)
                page2.wait_for_timeout(120)
                target = page2.locator(".page").first if page2.locator(".page").count() else page2
                target.screenshot(path=str(png_path), type="png", animations="disabled")
                dims = _png_size(png_path)
                exp = (round(w_mm / 25.4 * args.dpi), round(h_mm / 25.4 * args.dpi))
                if dims:
                    print(f"PNG: {png_path.name} — {dims[0]} × {dims[1]} px ({args.dpi} DPI target ≈ {exp[0]} × {exp[1]} px)")
                    if abs(dims[0] - exp[0]) > 2 or abs(dims[1] - exp[1]) > 2:
                        warnings.append(f"PNG size {dims[0]} × {dims[1]} px differs from expected {exp[0]} × {exp[1]} px at {args.dpi} DPI")
                else:
                    print(f"PNG: {png_path.name} ({png_path.stat().st_size / 1024:.0f} KB)")
                ctx2.close()
            print(f"Page box: {w_mm:.1f} × {h_mm:.1f} mm")
        finally:
            browser.close()

    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print("  - " + w)
        return 0
    print("Export complete, no warnings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
