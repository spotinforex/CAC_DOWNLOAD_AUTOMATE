from datetime import date

# --- Portal ---
PORTAL_URL   = "https://icrp.cac.gov.ng/business-registration"
COOKIES_FILE = "cookies.json"

# --- Date range ---
START_DATE = date(2025, 4, 10)
END_DATE   = date.today()

# --- Downloads ---
DOWNLOAD_DIR = "./downloads"

# --- Selectors ---
SELECTORS = {
    # Static filters — native <select> elements, use select_option()
    "status_select":         "select[formcontrolname='status']",
    "status_approved_value": "APPROVED",

    "classification_select":        "select[formcontrolname='classification']",
    "classification_bn_value":      "1",  # Business Name = value "1"

    # Date input — Angular ngbdatepicker, type the date as text
    "date_input":            "input[formcontrolname='dateCreated']",

    # Table action button — only renders on approved rows
    "action_button":         "table tbody tr td:last-child button",

    # Action menu options (text-based, likely fine as-is)
    # The site renders "View / Generate TIN" (spaces around slash)
    "view_tin_option":       "text=View / Generate TIN",
    "status_report_option":  "text=Status Report",

    # TIN page
    "download_cert_button":  "button:has-text('Download Certificate')",

    # Pagination — ngb-pagination with <a class="page-link">
    # Locate the page-1 link by text to be robust across attribute variations
    "page_1_button":         "ngb-pagination ul.pagination a.page-link:has-text('1')",
    "next_page_button":      "ngb-pagination ul.pagination li.page-item:last-child:not(.disabled) a.page-link",
}

# --- Timing (seconds) ---
AFTER_STATIC_FILTER_WAIT = 2.0
AFTER_DATE_CHANGE_WAIT   = 2.0
AFTER_PAGE_CHANGE_WAIT   = 1.5
AFTER_CERT_DOWNLOAD_WAIT = 3.0
AFTER_STATUS_WAIT        = 1.5
BETWEEN_ROWS_WAIT        = 0.8