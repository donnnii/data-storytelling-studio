#!/usr/bin/env python3
"""Check that this portable dashboard studio can run on this machine.

Usage:
    python scripts/check_env.py [--verbose]

Exit code 0 = core workflow ready; 1 = something essential is missing.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

OK, WARN, FAIL = "OK", "WARN", "FAIL"


def _pkg(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    core_fail = False
    rows: list[tuple[str, str, str]] = []

    def add(status: str, item: str, detail: str = "") -> None:
        rows.append((status, item, detail))

    # Python
    py_ok = sys.version_info >= (3, 10)
    add(OK if py_ok else FAIL, "Python >= 3.10", sys.version.split()[0])
    core_fail |= not py_ok

    # Python packages: (import name, pip name, required?)
    packages = [
        ("pandas", "pandas", True),
        ("numpy", "numpy", True),
        ("openpyxl", "openpyxl", True),
        ("xlrd", "xlrd", False),
        ("pyarrow", "pyarrow", False),
        ("docx", "python-docx", False),
        ("PIL", "pillow", False),
        ("playwright", "playwright", True),
        ("pypdf", "pypdf", False),
        ("geopandas", "geopandas", False),
        ("shapely", "shapely", False),
    ]
    for mod, pip_name, required in packages:
        present = _pkg(mod)
        if present:
            add(OK, f"  {pip_name}", "installed")
        elif required:
            add(FAIL, f"  {pip_name}", f"missing — run: pip install {pip_name}")
            core_fail = True
        else:
            add(WARN, f"  {pip_name}", f"optional, missing — install with: pip install {pip_name}")

    # Vendor libraries
    for rel, label in [
        ("assets/vendor/d3.v7.min.js", "D3 v7 (interactive charts/maps)"),
    ]:
        p = ROOT / rel
        if p.is_file() and p.stat().st_size > 10_000:
            add(OK, f"Vendor: {label}", f"{p.stat().st_size // 1024} KB")
        else:
            add(FAIL, f"Vendor: {label}", f"missing or damaged: {rel}")
            core_fail = True

    # Studio files
    needed = [
        "SKILL.md",
        "templates/dashboard.html",
        "templates/dashboard-print.html",
        "scripts/profile_data.py",
        "scripts/extract_docx.py",
        "scripts/chart_svg.py",
        "scripts/export_print.py",
        "scripts/verify_outputs.py",
    ]
    missing = [n for n in needed if not (ROOT / n).is_file()]
    add(OK if not missing else FAIL, "Studio files", "all present" if not missing else "missing: " + ", ".join(missing))
    core_fail |= bool(missing)

    # Folders
    for folder in ("input", "output"):
        p = ROOT / folder
        if not p.is_dir():
            add(FAIL, f"Folder {folder}/", "missing — create it next to SKILL.md")  # studio root
            core_fail = True
            continue
        try:
            probe = p / ".__write_test__"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            n = sum(1 for x in p.iterdir() if not x.name.startswith("."))
            add(OK, f"Folder {folder}/", f"writable, {n} item(s)")
        except OSError as exc:
            add(FAIL, f"Folder {folder}/", f"not writable: {exc}")
            core_fail = True

    # Browser for export/verify
    browser_path = None
    try:
        from _browser import find_browser
        browser_path = find_browser()
    except Exception as exc:  # pragma: no cover
        add(WARN, "Browser lookup", str(exc))
    if browser_path:
        add(OK, "Browser", browser_path)
    elif _pkg("playwright"):
        add(WARN, "Browser", "no system Chrome/Edge found; will try Playwright's bundled Chromium "
                              "(run: python -m playwright install chromium) or set CHROME_PATH")
    else:
        add(FAIL, "Browser", "no Chrome/Edge and no Playwright — print export/verification unavailable")
        core_fail = True

    # Print report
    width = max(len(r[1]) for r in rows) + 2
    print("\nData Visualization & Interactive Dashboard Studio — environment check")
    print(f"Studio root: {ROOT}\n")
    for status, item, detail in rows:
        print(f"[{status:4}] {item:<{width}} {detail}")
    print()
    if core_fail:
        print("RESULT: NOT READY — fix the FAIL items above. (WARN items are optional.)")
    else:
        print("RESULT: READY — core workflow available. WARN items only limit optional features.")
    return 1 if core_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
