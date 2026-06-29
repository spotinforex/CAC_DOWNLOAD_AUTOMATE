# CAC Portal Downloader

Automates downloading certificates and status reports from the CAC portal, date by date.

## Setup

```bash
pip install playwright
playwright install chromium
```

## Configure

Edit `config.py`:

1. Set `LOGIN_URL` to the portal login page
2. Set `USERNAME` and `PASSWORD`
3. Set `START_DATE` (default: April 10 2025)
4. Update `SELECTORS` to match the actual portal DOM (inspect with DevTools)

## Run

```bash
python downloader.py
```

Files land in `./downloads/`. Progress is saved to `state.json` — if the script
crashes, re-run it and it resumes from where it left off.

## Selectors

The most important thing to get right. Open the portal in Chrome, right-click
each element → Inspect, and find a reliable CSS selector or text match for:

- The date input field
- The apply/filter button
- The Action button on each row
- The "View/Generate TIN" menu option
- The "Status Report" menu option
- The "Download Certificate" button on the TIN page
- The page 1 button and next page button

## Files

| File | Purpose |
|---|---|
| `config.py` | All settings, selectors, and timing |
| `downloader.py` | Core automation logic |
| `state.py` | Resume support and logging |
| `downloader.log` | Full run log (created on first run) |
| `state.json` | Completed dates tracker (created on first run) |

## Headless mode

Once confirmed working, set `headless=True` in `downloader.py` to run in the background.