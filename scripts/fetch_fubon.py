#!/usr/bin/env python3
"""Fetch the latest Fubon Life fund overview Excel export via Playwright.

Navigates to https://invest.fubonlife.com.tw/funds/overview, waits for Nuxt/Vue
client-side hydration, opens the ``下載 -> 下載Excel`` menu, validates that the
downloaded file is a valid ``.xlsx`` workbook, and atomically replaces
``data/fubon_funds_raw.xlsx``.
"""

from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

URL = "https://invest.fubonlife.com.tw/funds/overview"
ROOT = Path(__file__).resolve().parent.parent
TARGET_XLSX = ROOT / "data" / "fubon_funds_raw.xlsx"


def validate_xlsx(path: Path) -> None:
    if not path.exists() or path.stat().st_size < 10_000:
        raise ValueError(f"Downloaded file is missing or too small: {path}")
    if not zipfile.is_zipfile(path):
        raise ValueError(f"Downloaded file is not a valid XLSX/ZIP archive: {path}")
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "xl/worksheets/sheet1.xml" not in names:
            raise ValueError("Downloaded XLSX is missing xl/worksheets/sheet1.xml")


def _find_visible_download_button(page):
    candidates = [
        page.locator('button[aria-label="下載"]:visible'),
        page.get_by_role("button", name="下載"),
    ]
    for loc in candidates:
        count = loc.count()
        for i in range(count):
            el = loc.nth(i)
            if el.is_visible():
                return el
    return page.get_by_role("button", name="下載").first


def _find_visible_excel_item(page):
    candidates = [
        page.get_by_role("menuitem", name="下載Excel"),
        page.locator('button:has-text("下載Excel")'),
        page.get_by_text("下載Excel", exact=False),
    ]
    for loc in candidates:
        count = loc.count()
        for i in range(count):
            el = loc.nth(i)
            if el.is_visible():
                return el
    return None


def fetch_latest_excel(target: Path = TARGET_XLSX, retries: int = 3) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None

    for attempt in range(1, retries + 1):
        print(f"[Attempt {attempt}/{retries}] Opening {URL} ...")
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    accept_downloads=True,
                    locale="zh-TW",
                    timezone_id="Asia/Taipei",
                    viewport={"width": 1440, "height": 900},
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    ),
                )
                page = context.new_page()
                page.goto(URL, wait_until="load", timeout=60_000)

                # Wait for Nuxt/Vue client hydration & background requests to settle.
                try:
                    page.wait_for_load_state("networkidle", timeout=20_000)
                except PlaywrightTimeoutError:
                    pass

                # Wait until the rendered fund count summary (e.g. 共601筆) appears.
                page.locator("text=/共\\s*\\d+\\s*筆/").first.wait_for(
                    state="visible", timeout=30_000
                )
                # Give Vue a short moment to bind menu event handlers after SSR render.
                page.wait_for_timeout(2_000)

                # Retry clicking 下載 until the hydrated dropdown menu reveals 下載Excel.
                excel_item = None
                for click_try in range(1, 7):
                    download_btn = _find_visible_download_button(page)
                    download_btn.wait_for(state="visible", timeout=15_000)
                    download_btn.scroll_into_view_if_needed()
                    download_btn.click()
                    page.wait_for_timeout(1_500)
                    excel_item = _find_visible_excel_item(page)
                    if excel_item is not None:
                        print(f"  Dropdown opened on click #{click_try}")
                        break
                    print(f"  Click #{click_try} did not open menu yet; waiting for hydration...")
                    page.wait_for_timeout(2_000)

                if excel_item is None:
                    btn_count = page.get_by_role("button", name="下載").count()
                    raise RuntimeError(
                        f"下載Excel menu item did not appear (url={page.url}, "
                        f"title={page.title()!r}, download_buttons={btn_count})"
                    )

                with page.expect_download(timeout=30_000) as download_info:
                    excel_item.click()
                download = download_info.value

                with tempfile.NamedTemporaryFile(
                    dir=target.parent, prefix=".fubon_dl_", suffix=".xlsx", delete=False
                ) as tmp:
                    tmp_path = Path(tmp.name)

                try:
                    download.save_as(str(tmp_path))
                    validate_xlsx(tmp_path)
                    os.replace(tmp_path, target)
                except Exception:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)
                    raise
                finally:
                    context.close()
                    browser.close()

            print(f"Saved validated Excel export to {target} ({target.stat().st_size:,} bytes)")
            return target
        except (PlaywrightTimeoutError, Exception) as exc:
            last_err = exc
            print(f"[Attempt {attempt}/{retries}] Failed: {exc}", file=sys.stderr)

    raise RuntimeError(f"Failed to download Fubon Excel after {retries} attempts: {last_err}")


if __name__ == "__main__":
    fetch_latest_excel()
