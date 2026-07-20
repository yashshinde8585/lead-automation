# Google Sheets Integration
# Writes leads to Google Sheets as CRM database
import json
import os
import sys
import io

# Fix Windows terminal Unicode encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# IMPORTANT: google packages may be installed outside your venv.
# Add the system dist-packages path if needed:
# sys.path.insert(0, '/usr/local/lib/python3.13/dist-packages')

try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
except ImportError:
    print("❌ google-auth and google-api-python-client required.")
    print("   pip install google-auth google-api-python-client")
    sys.exit(1)

# CONFIGURATION — Edit these
SHEET_ID = "10dFKeBcbggq7gdC7ChLRtXzeiiCrXnAMOZm5yxcDFXA"
CREDENTIALS_FILE = "sheets/lead-automation-503005-2a3a6943f527.json"  # Service account JSON key
SHEET_NAME = "Sheet1"  # Or your custom sheet name
SERVICE_ACCOUNT_EMAIL = "sheets-bot@lead-automation-503005.iam.gserviceaccount.com"  # Share your Google Sheet with this email

HEADERS = [
    "#", "Date", "Business Name", "Category", "Phone",
    "Email", "Address", "Maps Link", "Rating", "Reviews",
    "Has Website", "Website", "City", "Demo URL", "WhatsApp Link",
    "SEO Score", "SEO Grade", "HTTPS", "Has Title", "Has Meta Desc",
    "Has H1", "Has Sitemap", "Load Time (s)", "Mobile Friendly", "SEO Issues",
    "Is WordPress", "WP Confidence", "WP Version", "WP Theme", "WP Plugins",
    "LinkedIn URL"
]

def get_service():
    """Get authenticated Google Sheets service."""
    creds = service_account.Credentials.from_service_account_file(
        CREDENTIALS_FILE,
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    return build("sheets", "v4", credentials=creds)

def col_letter(n: int) -> str:
    """Convert column number to letter (1=A, 26=Z, 27=AA...)."""
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result

HEADER_RANGE = f"{SHEET_NAME}!A1:{col_letter(len(HEADERS))}1"

def clear_sheet(svc):
    """Clear all data from sheet and re-add headers."""
    svc.spreadsheets().values().clear(
        spreadsheetId=SHEET_ID, range=SHEET_NAME
    ).execute()
    svc.spreadsheets().values().update(
        spreadsheetId=SHEET_ID, range=HEADER_RANGE,
        body={"values": [HEADERS]}, valueInputOption="RAW"
    ).execute()
    print(f"Sheet cleared and headers restored ({len(HEADERS)} columns).")

def setup_headers(svc):
    """Initialize sheet with headers if empty."""
    try:
        result = svc.spreadsheets().values().get(
            spreadsheetId=SHEET_ID, range=HEADER_RANGE
        ).execute()
        if "values" not in result:
            svc.spreadsheets().values().update(
                spreadsheetId=SHEET_ID, range=HEADER_RANGE,
                body={"values": [HEADERS]}, valueInputOption="RAW"
            ).execute()
            print("Headers added")
    except Exception as e:
        print(f"Header setup error: {e}")


def get_existing_names(svc=None):
    """Fetch existing business names from Column C of the Google Sheet."""
    if svc is None:
        svc = get_service()
    existing_names = set()
    try:
        c_col = svc.spreadsheets().values().get(
            spreadsheetId=SHEET_ID, range=f"{SHEET_NAME}!C:C"
        ).execute()
        for row in c_col.get("values", []):
            if row:
                existing_names.add(row[0].strip().lower())
    except Exception as e:
        print(f"Warning: Could not fetch existing names: {e}")
    return existing_names


def append_leads(svc, leads: list):
    """Append new leads to the sheet."""
    from datetime import date
    
    # Find next empty row
    result = svc.spreadsheets().values().get(
        spreadsheetId=SHEET_ID, range=f"{SHEET_NAME}!A:A"
    ).execute()
    next_row = len(result.get("values", [])) + 1
    
    # Find existing business names in Column C to prevent duplicates
    existing_names = get_existing_names(svc)

    rows = []
    skipped_no_website = 0
    skipped_non_wp = 0
    skipped_duplicate = 0
    skipped_no_linkedin = 0
    skipped_high_seo = 0
    for i, lead in enumerate(leads, 1):
        # Skip duplicates if name already exists in Column C
        if lead.get("name", "").strip().lower() in existing_names:
            skipped_duplicate += 1
            continue

        # Skip leads with no website
        if not lead.get("website"):
            skipped_no_website += 1
            continue

        # Skip leads that are not WordPress
        if lead.get("is_wordpress") != "Yes":
            skipped_non_wp += 1
            continue

        # Skip leads without LinkedIn URL
        if not lead.get("linkedin_url"):
            skipped_no_linkedin += 1
            continue

        # Skip leads with SEO Score >= 80 or empty/invalid score
        seo_score = lead.get("seo_score")
        try:
            if seo_score == "" or seo_score is None or int(seo_score) >= 80:
                skipped_high_seo += 1
                continue
        except (ValueError, TypeError):
            skipped_high_seo += 1
            continue


        rows.append([
            next_row + len(rows),
            str(date.today()),
            lead.get("name", ""),
            lead.get("category", ""),
            lead.get("phone", ""),
            lead.get("email", ""),
            lead.get("address", ""),
            lead.get("maps_link", ""),
            lead.get("rating", ""),
            lead.get("reviews", 0),
            "Yes" if lead.get("website") else "No",
            lead.get("website", ""),
            lead.get("city", ""),
            "",  # Demo URL
            "",  # WhatsApp Link
            # SEO columns
            lead.get("seo_score", ""),
            lead.get("seo_grade", ""),
            lead.get("https", ""),
            lead.get("has_title", ""),
            lead.get("has_meta", ""),
            lead.get("has_h1", ""),
            lead.get("has_sitemap", ""),
            lead.get("load_time", ""),
            lead.get("mobile", ""),
            lead.get("seo_issues", ""),
            lead.get("is_wordpress", ""),
            lead.get("wp_confidence", ""),
            lead.get("wp_version", ""),
            lead.get("wp_theme", ""),
            lead.get("wp_plugins", ""),
            lead.get("linkedin_url", ""),
        ])
    
    if rows:
        end_col = col_letter(len(HEADERS))
        range_str = f"{SHEET_NAME}!A{next_row}:{end_col}{next_row + len(rows) - 1}"
        svc.spreadsheets().values().update(
            spreadsheetId=SHEET_ID, range=range_str,
            body={"values": rows}, valueInputOption="RAW"
        ).execute()
        print(f"Appended {len(rows)} leads to sheet (skipped: {skipped_no_website} no-website, {skipped_non_wp} non-WP, {skipped_duplicate} duplicate, {skipped_no_linkedin} no-linkedin, {skipped_high_seo} high-seo)")
    else:
        print(f"No WordPress leads to append (skipped: {skipped_no_website} no-website, {skipped_non_wp} non-WP, {skipped_duplicate} duplicate, {skipped_no_linkedin} no-linkedin, {skipped_high_seo} high-seo)")

if __name__ == "__main__":
    # Load leads
    if not os.path.exists("leads.json"):
        print("[ERROR] leads.json not found. Run scraper first.")
        sys.exit(1)

    with open("leads.json") as f:
        leads = json.load(f)

    svc = get_service()

    # --clear flag: wipe sheet and re-push
    if "--clear" in sys.argv:
        print("Clearing sheet...")
        clear_sheet(svc)
    else:
        setup_headers(svc)

    append_leads(svc, leads)
