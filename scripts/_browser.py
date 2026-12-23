"""Shared helpers for finding and launching a local Chromium-based browser.

Used by export_print.py and verify_outputs.py. Works on Windows, macOS and Linux
without requiring Playwright's own browser download when Chrome/Edge/Chromium is
already installed. Set CHROME_PATH to force a specific executable.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def find_browser() -> str | None:
    """Return the path to an installed Chromium-based browser, or None."""
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).is_file():
        return str(Path(env))

    candidates: list[Path] = []
    rel = [
        "Google/Chrome/Application/chrome.exe",
        "Microsoft/Edge/Application/msedge.exe",
        "Chromium/Application/chrome.exe",
        "BraveSoftware/Brave-Browser/Application/brave.exe",
    ]
    bases = [
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("PROGRAMW6432"),
        os.environ.get("LOCALAPPDATA"),
    ]
    for base in bases:
        if base:
            for r in rel:
                candidates.append(Path(base) / r)

    if sys.platform == "darwin":
        candidates += [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
    else:
        for name in (
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "microsoft-edge",
            "microsoft-edge-stable",
            "brave-browser",
        ):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))

    for c in candidates:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            continue
    return None


def launch(pw, headless: bool = True, args: list[str] | None = None):
    """Launch a browser for Playwright (sync API).

    Tries the installed Chrome/Edge first, then Playwright's bundled Chromium.
    Raises the last error with an actionable message if nothing works.
    """
    launch_args = ["--allow-file-access-from-files", "--disable-extensions"]
    if args:
        launch_args += args

    errors: list[str] = []
    exe = find_browser()
    if exe:
        try:
            return pw.chromium.launch(executable_path=exe, headless=headless, args=launch_args)
        except Exception as exc:  # pragma: no cover - depends on local setup
            errors.append(f"installed browser {exe}: {exc}")
    for channel in ("chrome", "msedge"):
        try:
            return pw.chromium.launch(channel=channel, headless=headless, args=launch_args)
        except Exception as exc:  # pragma: no cover
            errors.append(f"channel {channel}: {str(exc).splitlines()[0]}")
    try:
        return pw.chromium.launch(headless=headless, args=launch_args)
    except Exception as exc:  # pragma: no cover
        errors.append(f"bundled chromium: {str(exc).splitlines()[0]}")
    raise RuntimeError(
        "No Chromium-based browser could be launched. Install Google Chrome or Microsoft Edge, "
        "or run `python -m playwright install chromium`, or set CHROME_PATH.\nDetails:\n  "
        + "\n  ".join(errors)
    )


def file_url(path: Path) -> str:
    """Convert a local path to a file:// URL that works on Windows paths with spaces."""
    return path.resolve().as_uri()
