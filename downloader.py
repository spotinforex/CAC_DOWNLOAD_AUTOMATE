import time
import json
import asyncio
from pathlib import Path
from datetime import date, timedelta
from playwright.async_api import async_playwright, Page, Download

from config import (
    PORTAL_URL, COOKIES_FILE,
    START_DATE, END_DATE, DOWNLOAD_DIR, SELECTORS,
    AFTER_DATE_CHANGE_WAIT, AFTER_PAGE_CHANGE_WAIT,
    AFTER_CERT_DOWNLOAD_WAIT, AFTER_STATUS_WAIT, BETWEEN_ROWS_WAIT,
)
from state import log, State

# ── Helpers ──────────────────────────────────────────────────────────────────

def date_range(start: date, end: date):
    """Yield each date from start to end inclusive."""
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


async def wait_seconds(seconds: float):
    await asyncio.sleep(seconds)


async def safe_download(page: Page, trigger_fn, download_dir: Path, label: str) -> Path | None:
    """
    Trigger a download and wait for it to complete.
    Returns the saved file path, or None on failure.
    """
    try:
        # Use the page's context to catch downloads triggered by navigation/new pages
        async with page.context.expect_download(timeout=30_000) as dl_info:
            await trigger_fn()
        download: Download = await dl_info.value
        save_path = download_dir / download.suggested_filename
        await download.save_as(save_path)
        log.info(f"  ↓ {label}: {save_path.name}")
        return save_path
    except Exception as e:
        log.error(f"  ✗ Download failed [{label}]: {e}")
        return None


# ── Login ─────────────────────────────────────────────────────────────────────


async def load_cookies(context):
    """
    Load cookies from COOKIES_FILE into the context.
    Export these from your browser after completing any 2FA.
    """
    cookies_path = Path(COOKIES_FILE)
    if not cookies_path.exists():
        raise FileNotFoundError(
            f"cookies.json not found at '{COOKIES_FILE}'.\n"
            "Log into the portal manually, export cookies, and save them there."
        )

    with open(cookies_path) as f:
        cookies = json.load(f)

    for cookie in cookies:
        # Normalize sameSite
        same_site = cookie.get("sameSite", "Lax")
        if same_site not in ("Strict", "Lax", "None"):
            cookie["sameSite"] = "Lax"
        # Remove fields Playwright doesn't expect
        cookie.pop("session", None)
        cookie.pop("id", None)
        cookie.pop("storeId", None)
        cookie.pop("expirationDate", None)

    await context.add_cookies(cookies)
    log.info(f"Loaded {len(cookies)} cookie(s) from {COOKIES_FILE}")


async def verify_session(page: Page) -> bool:
    """
    Navigate to the portal and confirm we're logged in (not redirected to login).
    """
    await page.goto(PORTAL_URL)
    await page.wait_for_load_state("networkidle")

    current_url = page.url
    if "login" in current_url.lower() or "signin" in current_url.lower():
        log.error("Session invalid — redirected to login page. Re-export your cookies.")
        return False

    log.info("Session valid — portal loaded successfully")
    return True


# ── Date filter ───────────────────────────────────────────────────────────────

async def set_date_filter(page: Page, d: date):
    """Set the date filter and wait for the table to reload."""
    log.info(f"Setting date filter: {d.isoformat()}")
    await page.fill(SELECTORS["date_input"], d.strftime("%Y-%m-%d"))
    # Press Enter on the date input to apply the filter (more robust than relying on a separate button)
    try:
        await page.press(SELECTORS["date_input"], "Enter")
    except Exception:
        # Some date pickers apply on blur — give a short pause instead
        await wait_seconds(AFTER_DATE_CHANGE_WAIT)
    await wait_seconds(AFTER_DATE_CHANGE_WAIT)
    await page.wait_for_load_state("networkidle")


async def go_to_page_1(page: Page):
    """Always explicitly click page 1 after a date change."""
    try:
        btn = page.locator(SELECTORS["page_1_button"])
        if await btn.is_visible():
            await btn.click()
            await wait_seconds(AFTER_PAGE_CHANGE_WAIT)
            await page.wait_for_load_state("networkidle")
    except Exception:
        pass  # Only one page exists, no pagination rendered — that's fine


async def go_to_next_page(page: Page) -> bool:
    """
    Click the next page button if it exists.
    Returns True if navigation happened, False if no next page.
    """
    try:
        btn = page.locator(SELECTORS["next_page_button"])
        if await btn.is_visible() and await btn.is_enabled():
            await btn.click()
            await wait_seconds(AFTER_PAGE_CHANGE_WAIT)
            await page.wait_for_load_state("networkidle")
            return True
    except Exception:
        pass
    return False


# ── Per-row processing ────────────────────────────────────────────────────────

async def download_certificate(page: Page, row_index: int, download_dir: Path) -> bool:
    """
    Click Action → View/Generate TIN → wait for TIN page →
    click Download Certificate → wait for button to disappear → go back.
    """
    log.info(f"  Row {row_index}: downloading certificate...")

    # Re-fetch action buttons fresh (table may have re-rendered)
    action_buttons = page.locator(SELECTORS["action_button"])
    btn = action_buttons.nth(row_index)

    try:
        await btn.click()
        # Wait for the View / Generate TIN menu item to appear, then click
        await page.wait_for_selector(SELECTORS["view_tin_option"], state="visible", timeout=7_000)
        await page.click(SELECTORS["view_tin_option"])
        await page.wait_for_load_state("networkidle")

        # Wait for Download Certificate button to appear and be ready
        dl_btn = page.locator(SELECTORS["download_cert_button"])
        await dl_btn.wait_for(state="visible", timeout=15_000)

        # Click and wait for the loading state → button disappears
        saved = await safe_download(
            page,
            trigger_fn=dl_btn.click,
            download_dir=download_dir,
            label=f"cert-row-{row_index}",
        )

        # Wait for button to disappear (loading complete signal)
        try:
            await dl_btn.wait_for(state="hidden", timeout=15_000)
        except Exception:
            pass  # Already gone or never showed hidden state

        await wait_seconds(AFTER_CERT_DOWNLOAD_WAIT)
        await page.go_back()
        await page.wait_for_load_state("networkidle")

        return saved is not None

    except Exception as e:
        log.error(f"  ✗ Certificate error on row {row_index}: {e}")
        # Try to get back to the table
        try:
            await page.go_back()
            await page.wait_for_load_state("networkidle")
        except Exception:
            pass
        return False


async def download_status_report(page: Page, row_index: int, download_dir: Path) -> bool:
    """
    Click Action → Status Report → file downloads immediately.
    """
    log.info(f"  Row {row_index}: downloading status report...")

    action_buttons = page.locator(SELECTORS["action_button"])
    btn = action_buttons.nth(row_index)

    async def click_action_then_status():
        await btn.click()
        # Wait for the Status Report menu item to appear, then click
        await page.wait_for_selector(SELECTORS["status_report_option"], state="visible", timeout=7_000)
        await page.click(SELECTORS["status_report_option"])

    try:
        saved = await safe_download(
            page,
            trigger_fn=click_action_then_status,
            download_dir=download_dir,
            label=f"status-row-{row_index}",
        )
        await wait_seconds(AFTER_STATUS_WAIT)
        return saved is not None

    except Exception as e:
        log.error(f"  ✗ Status report error on row {row_index}: {e}")
        return False


async def process_row(page: Page, row_index: int, download_dir: Path):
    """Process one approved row: cert + status report."""
    cert_ok = await download_certificate(page, row_index, download_dir)
    if cert_ok:
        await download_status_report(page, row_index, download_dir)
    await wait_seconds(BETWEEN_ROWS_WAIT)


# ── Per-page processing ───────────────────────────────────────────────────────

async def process_current_page(page: Page, download_dir: Path) -> bool:
    """
    Find all Action buttons on the current page and process each row.
    Returns False if no Action buttons found (signal to move to next date).
    """
    action_buttons = page.locator(SELECTORS["action_button"])
    count = await action_buttons.count()

    if count == 0:
        log.info("  No Action buttons on this page → moving to next date")
        return False

    log.info(f"  Found {count} approved row(s) on this page")

    for i in range(count):
        await process_row(page, i, download_dir)

    return True


# ── Per-date processing ───────────────────────────────────────────────────────

async def process_date(page: Page, d: date, download_dir: Path):
    """Full flow for one date: set filter → page 1 → loop pages."""
    log.info(f"\n{'─'*50}")
    log.info(f"Processing date: {d.isoformat()}")

    await set_date_filter(page, d)
    await go_to_page_1(page)

    page_num = 1
    while True:
        log.info(f"  Page {page_num}")
        has_rows = await process_current_page(page, download_dir)

        if not has_rows:
            break  # No Action buttons → done with this date

        moved = await go_to_next_page(page)
        if not moved:
            break  # No next page → done with this date

        page_num += 1


# ── Main entry point ──────────────────────────────────────────────────────────

async def run():
    download_dir = Path(DOWNLOAD_DIR)
    download_dir.mkdir(parents=True, exist_ok=True)

    state = State()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,  # Set True once you've confirmed it works
        )
        # Provide downloads_path to the context so Playwright stores downloads there
        context = await browser.new_context(accept_downloads=True)
        # Load cookies into the context so the session is authenticated
        await load_cookies(context)
        page = await context.new_page()

        # Verify session before proceeding
        if not await verify_session(page):
            await browser.close()
            return

        for d in date_range(START_DATE, END_DATE):
            if state.is_date_done(d):
                log.info(f"Skipping {d.isoformat()} (already done)")
                continue

            try:
                await process_date(page, d, download_dir)
                state.mark_date_done(d)
            except Exception as e:
                state.log_failure(d, str(e))
                log.error(f"Unhandled error on {d.isoformat()}: {e}")
                # Attempt to recover by reloading the page
                try:
                    await page.reload()
                    await page.wait_for_load_state("networkidle")
                except Exception:
                    pass

        await browser.close()
        log.info("\nAll dates processed.")


if __name__ == "__main__":
    asyncio.run(run())