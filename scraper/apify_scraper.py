# Google Maps Lead Scraper using Apify
# Documentation: https://docs.apify.com/platform/actors/running
import requests
import json
import os
import sys
import time
import io

# Fix Windows terminal Unicode encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)

from config import APIFY_API_KEY, SEARCH_QUERIES, TARGET_CITIES

ACTOR_ID = "nwua9Gu5YrADL7ZDj"  # crawler-google-places by Compass
BASE_URL = f"https://api.apify.com/v2/acts/{ACTOR_ID}/runs"

def scrape_leads(query: str, city: str, max_results: int = 20) -> list:
    """Scrape Google Maps for businesses matching query in city."""
    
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
        return []
    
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
                return results
        elif run_status in ("FAILED", "ABORTED", "TIMED-OUT"):
            print(f"  Run ended with status: {run_status}")
            return []
    
    print("Timeout: run did not complete in 2 minutes")
    return []

def save_to_json(leads: list, filename: str = "leads.json"):
    """Save leads to JSON file."""
    with open(filename, "w") as f:
        json.dump(leads, f, indent=2)
    print(f"Saved {len(leads)} leads to {filename}")

if __name__ == "__main__":
    all_leads = []
    try:
        for query in SEARCH_QUERIES:
            for city in TARGET_CITIES:
                print(f"\n[SEARCH] Searching: {query} in {city}")
                leads = scrape_leads(query, city)
                print(f"   Found: {len(leads)} leads")
                all_leads.extend(leads)
    except KeyboardInterrupt:
        print("\n[INTERRUPTED] Saving partial results...")

    # Deduplicate by name
    seen = set()
    unique = []
    for lead in all_leads:
        if lead["name"] not in seen:
            seen.add(lead["name"])
            unique.append(lead)

    print(f"\n[DONE] Total unique leads: {len(unique)}")
    if unique:
        save_to_json(unique, "leads.json")
    else:
        print("[WARNING] No leads collected. leads.json not saved.")
