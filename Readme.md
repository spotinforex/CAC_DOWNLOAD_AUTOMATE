# CAC Portal Downloader

Automates bulk downloading of **Business Name certificates** and **status reports**
from the CAC ICRP portal (`icrp.cac.gov.ng`), date by date, for all approved
registrations under your accredited agent account.

---

## What it does

For each date from April 10 2025 to today:

1. Filters table by **Status = APPROVED** and **Classification = Business Name**
2. Resets to page 1
3. For each row on the page:
   - Opens the **Action** dropdown
   - Downloads the **Certificate**
   - Downloads the **Status Report**
   - Opens **View / Generate TIN**
4. Moves to the next page until no more Action buttons exist
5. Moves to the next date
6. Skips dates already completed (resume support)

---

## Setup

**Install dependencies:**

```bash
pip install playwright
playwright install chromium
```

**Project files:**

```
cac-downloader/
├── downloader.py      # core automation
├── config.py          # all settings and selectors
├── state.py           # logging and resume tracker
├── cookies.json       # your session cookies (you create this)
└── downloads/         # all downloaded files land here (auto-created)
```

---

## Cookie setup (required — 2FA site)

The portal uses 2FA so the script does not log in automatically.
Instead you log in once manually, export your session cookie, and the
script reuses it.

**Steps:**

1. Open Chrome and log into `https://icrp.cac.gov.ng` normally (complete 2FA)
2. Open DevTools → **Application** tab → **Cookies** → click the portal domain
3. Find the cookie with a long JWT value (starts with `eyJ...`)
   — it will be named something like `token` or `access_token`
4. Click it and copy the full value from the bottom panel
5. Create `cookies.json` in the project folder:

```json
[
  {
    "name": "token",
    "value": "eyJhbGci...your full JWT here...",
    "domain": "icrp.cac.gov.ng",
    "path": "/",
    "httpOnly": false,
    "secure": true,
    "sameSite": "Lax"
  }
]
```

> **Never share this file or commit it to Git.** The JWT gives full access
> to your portal account until it expires (typically 24 hours).

**When cookies expire:**
Log in again, re-export the JWT, overwrite `cookies.json`, and re-run.
The script resumes from where it left off — completed dates are skipped.

---

## Configuration

All settings are in `config.py`. The defaults are correct for the live portal
based on the confirmed DOM — you should only need to change:

| Setting | Default | Change if... |
|---|---|---|
| `START_DATE` | `2025-04-10` | You want a different start date |
| `END_DATE` | `date.today()` | You want to stop at a specific date |
| `DOWNLOAD_DIR` | `./downloads` | You want files elsewhere |
| `COOKIES_FILE` | `cookies.json` | You rename the cookie file |

**Timing values** (in seconds) can be increased if the portal is slow:

| Setting | Default | Purpose |
|---|---|---|
| `AFTER_STATIC_FILTER_WAIT` | `2.0` | After setting Status/Classification filter |
| `AFTER_DATE_CHANGE_WAIT` | `2.0` | After setting date filter |
| `AFTER_PAGE_CHANGE_WAIT` | `1.5` | After clicking a page number |
| `AFTER_DROPDOWN_OPEN_WAIT` | `0.4` | After clicking Action to let menu render |
| `AFTER_CERT_DOWNLOAD_WAIT` | `3.0` | After cert download starts |
| `AFTER_STATUS_WAIT` | `1.5` | After status report download |
| `BETWEEN_ROWS_WAIT` | `0.8` | Between rows on the same page |

---

## Running

```bash
python downloader.py
```

The browser opens visibly so you can watch it work. Once you have confirmed
it runs correctly end-to-end, set `headless=True` in `downloader.py` to run
it in the background.

---

## Resume support

Progress is saved to `state.json` after each completed date.
If the script crashes or you stop it mid-run, just re-run it —
it will skip all completed dates and pick up from where it stopped.

To start completely fresh, delete `state.json`.

---

## Output files

All downloads land in `./downloads/` with the filenames suggested by the portal.
Two files per approved registration:

- Certificate (PDF)
- Status Report (PDF)

---

## Logs

A full run log is written to `downloader.log` in the project folder.
Each completed date, skipped date, download success, and error is recorded there.

---

## Troubleshooting

**Script opens browser but redirects to login page**
→ Your cookies have expired. Log in again and re-export `cookies.json`.

**Action buttons not found / wrong rows selected**
→ Confirm the STATUS and CLASSIFICATION filters are still applied.
The script sets them once at startup. If the page refreshed unexpectedly
they may have reset.

**Download starts but file is corrupted / empty**
→ Increase `AFTER_CERT_DOWNLOAD_WAIT` in `config.py`.
The portal has a loading delay before the file is ready.

**Date filter not applying correctly**
→ The `ngbdatepicker` input expects a specific format. If dates are not
filtering, check what format the portal accepts by typing a date manually
and noting what it displays. Update `d.strftime(...)` in `set_date_filter()`
in `downloader.py` to match.

**Script errors on a specific date and skips it**
→ Check `downloader.log` for the error detail. Failed dates are recorded
in `state.json` under `"failed"` — they are not marked done, so re-running
will retry them.