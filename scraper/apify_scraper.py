# Google Maps Lead Scraper using Apify / Crawlee Fallback
# Documentation: https://docs.apify.com/platform/actors/running
import requests
import json
import os
import sys
import time
import io

# Fix Windows terminal Unicode encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from config import APIFY_API_KEY, SEARCH_QUERIES, TARGET_CITIES, MAX_RESULTS
from seo_audit import audit_website

try:
    sys.path.insert(0, 'scraper')
    from crawlee_scraper import scrape_leads_local
    HAS_LOCAL_SCRAPER = True
except ImportError:
    HAS_LOCAL_SCRAPER = False

ACTOR_ID = "nwua9Gu5YrADL7ZDj"  # crawler-google-places by Compass
BASE_URL = f"https://api.apify.com/v2/acts/{ACTOR_ID}/runs"

def scrape_leads(query: str, city: str, max_results: int = 20) -> tuple:
    """Scrape Google Maps for businesses matching query in city.
    Returns (success, results) where success is a boolean and results is a list of dicts.
    """
    
    run_input = {
        "searchStringsArray": [f"{query} in {city}"],
        "maxCrawledPlacesPerSearch": max_results,
        "language": "en",
        "includeWebResults": True,
        "includePhone": True,
        "includeWebsite": True,
        "includeOpeningHours": False,
        "includePopularTimes": False
    }
    
    # Start the actor run
    headers = {"Content-Type": "application/json"}
    params = {"token": APIFY_API_KEY}
    
    resp = requests.post(BASE_URL, json=run_input, headers=headers, params=params)
    if resp.status_code != 201:
        print(f"Error starting run: {resp.status_code} {resp.text[:200]}")
        return False, []
    
    run_data = resp.json()
    run_id = run_data["data"]["id"]
    print(f"Run started: {run_id}")
    
    # Poll run status first, then fetch dataset (max 5 min)
    status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_API_KEY}"
    dataset_url = f"https://api.apify.com/v2/actor-runs/{run_id}/dataset/items?token={APIFY_API_KEY}&format=json"

    for attempt in range(60):  # 5 minutes max (60 x 5s)
        time.sleep(5)
        status_resp = requests.get(status_url)
        if status_resp.status_code != 200:
            print(f"  Polling... {attempt * 5}s elapsed")
            continue

        run_status = status_resp.json().get("data", {}).get("status", "")
        print(f"  Status: {run_status} ({attempt * 5}s elapsed)")

        if run_status == "SUCCEEDED":
            resp = requests.get(dataset_url)
            if resp.status_code == 200:
                items = resp.json()
                results = []
                for item in items:
                    results.append({
                        "name": item.get("title", ""),
                        "phone": item.get("phone", ""),
                        "website": item.get("website", ""),
                        "address": item.get("address", ""),
                        "city": item.get("city", city),
                        "category": item.get("categoryName", ""),
                        "rating": item.get("totalScore", ""),
                        "reviews": item.get("reviewsCount", 0),
                        "maps_link": item.get("url", "")
                    })
                return True, results
        elif run_status in ("FAILED", "ABORTED", "TIMED-OUT"):
            print(f"  Run ended with status: {run_status}")
            return False, []
    
    print("Timeout: run did not complete in 5 minutes")
    return False, []

HISTORY_FILE = "scraper/scraped_history.json"

def load_history() -> list:
    """Load list of already completed search tasks."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading history file: {e}")
    return []

def save_history(history: list):
    """Save updated list of completed search tasks."""
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"Error saving history file: {e}")

def save_to_json(leads: list, filename: str = "leads.json"):
    """Save leads to JSON file."""
    with open(filename, "w") as f:
        json.dump(leads, f, indent=2)
    print(f"Saved {len(leads)} leads to {filename}")

if __name__ == "__main__":
    # Load existing leads if they exist
    all_leads = []
    seen = set()
    if os.path.exists("leads.json"):
        try:
            with open("leads.json") as f:
                all_leads = json.load(f)
            print(f"Loaded {len(all_leads)} existing leads from leads.json")
            for lead in all_leads:
                seen.add(lead["name"].strip().lower())
        except Exception as e:
            print(f"Error loading existing leads.json: {e}")

    # Fetch existing names from the Google Sheets CRM to prevent duplicating them in scraper
    existing_crm_names = set()
    try:
        import sys
        sys.path.insert(0, 'sheets')
        from google_sheets import get_service, get_existing_names
        svc = get_service()
        existing_crm_names = get_existing_names(svc)
        print(f"Loaded {len(existing_crm_names)} existing business names from Google Sheets CRM")
    except Exception as e:
        print(f"Note: Could not check Google Sheet CRM for duplicates: {e}")

    # Load scraper history to skip already scraped query/city combinations
    history = load_history()
    history_set = {tuple(item) for item in history if isinstance(item, list) and len(item) == 2}
    print(f"Loaded {len(history)} search records from history file. Skipping completed runs.")

    try:
        for query in SEARCH_QUERIES:
            for city in TARGET_CITIES:
                if (query, city) in history_set:
                    print(f"\n[SKIP] Already scraped: '{query}' in {city}")
                    continue

                print(f"\n[SEARCH] Searching: {query} in {city}")
                success, leads = scrape_leads(query, city, MAX_RESULTS)
                
                if not success:
                    print(f"   [ERROR] Apify scraper run failed for '{query}' in {city}.")
                    if HAS_LOCAL_SCRAPER:
                        print("   [INFO] Falling back to local Crawlee scraper...")
                        success, leads = scrape_leads_local(query, city, MAX_RESULTS)
                    
                    if not success:
                        print(f"   [ERROR] Local Crawlee scraper also failed or not available for '{query}' in {city}. Skipping.")
                        continue

                print(f"   Found: {len(leads)} raw leads")
                
                # Mark search as completed in history
                history.append([query, city])
                history_set.add((query, city))
                save_history(history)

                if leads:
                    filtered_leads = []
                    skipped_dup = 0
                    for lead in leads:
                        name_lower = lead["name"].strip().lower()
                        # Skip if already seen in current session, in leads.json, or in CRM
                        if name_lower in seen or name_lower in existing_crm_names:
                            skipped_dup += 1
                            continue
                        filtered_leads.append(lead)
                        seen.add(name_lower)
                    
                    if skipped_dup > 0:
                        print(f"   Filtered out {skipped_dup} duplicates (already in leads.json or CRM)")
                    
                    if filtered_leads:
                        all_leads.extend(filtered_leads)
                        save_to_json(all_leads, "leads.json")
                    
    except KeyboardInterrupt:
        print("\n[INTERRUPTED] Stopping and saving results...")

    print(f"\n[DONE] Total unique leads: {len(all_leads)}")
    if all_leads:
        save_to_json(all_leads, "leads.json")
    else:
        print("[WARNING] No leads collected. leads.json not saved.")
