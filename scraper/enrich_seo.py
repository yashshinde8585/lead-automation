# SEO Enrichment Script
# Audits all leads in leads.json and adds SEO scores, then pushes to Google Sheets

import sys
import io
import json
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, 'scraper')

from seo_audit import audit_website, detect_wordpress

INPUT_FILE = "leads.json"
OUTPUT_FILE = "leads.json"  # Overwrite with enriched data

if not os.path.exists(INPUT_FILE):
    print("[ERROR] leads.json not found.")
    sys.exit(1)

with open(INPUT_FILE) as f:
    leads = json.load(f)

# Count how many leads actually need processing
to_enrich = [l for l in leads if "seo_score" not in l or (l.get("seo_score") == "" and l.get("seo_grade") != "N/A" and l.get("seo_issues") != "No website")]
print(f"[INFO] {len(leads)} total leads. {len(leads) - len(to_enrich)} already enriched. {len(to_enrich)} new leads to process.\n")

for i, lead in enumerate(leads, 1):
    # Skip if already enriched
    if "seo_score" in lead and (lead["seo_score"] != "" or lead.get("seo_grade") == "N/A" or lead.get("seo_issues") == "No website"):
        continue

    if lead.get("website"):
        print(f"[{i}/{len(leads)}] Auditing: {lead['website']}")
        try:
            seo = audit_website(lead["website"])
        except Exception as e:
            print(f"         ERROR: {e}")
            seo = {"seo_score": 0, "seo_grade": "Error", "https": False,
                   "has_title": False, "has_meta_desc": False, "has_h1": False,
                   "has_sitemap": False, "load_time": None, "mobile_friendly": False,
                   "seo_issues": [str(e)]}

        lead["seo_score"]   = seo["seo_score"]
        lead["seo_grade"]   = seo["seo_grade"]
        lead["https"]       = "Yes" if seo["https"] else "No"
        lead["has_title"]   = "Yes" if seo["has_title"] else "No"
        lead["has_meta"]    = "Yes" if seo["has_meta_desc"] else "No"
        lead["has_h1"]      = "Yes" if seo["has_h1"] else "No"
        lead["has_sitemap"] = "Yes" if seo["has_sitemap"] else "No"
        lead["load_time"]   = seo["load_time"]
        lead["mobile"]      = "Yes" if seo["mobile_friendly"] else "No"
        lead["linkedin_url"] = seo["linkedin_url"]
        lead["seo_issues"]  = ", ".join(seo["seo_issues"]) if seo["seo_issues"] else "None"
        print(f"         SEO: {seo['seo_score']}/100 ({seo['seo_grade']})  |  Issues: {lead['seo_issues'][:50]}")
        if seo["linkedin_url"]:
            print(f"         LinkedIn: {seo['linkedin_url']}")

        # WordPress Detection
        try:
            wp = detect_wordpress(lead["website"])
        except Exception as e:
            wp = {"is_wordpress": False, "wp_confidence": "Error",
                  "wp_version": "", "wp_theme": "", "wp_plugins": ""}

        lead["is_wordpress"]   = "Yes" if wp["is_wordpress"] else "No"
        lead["wp_confidence"]  = wp["wp_confidence"]
        lead["wp_version"]     = wp["wp_version"]
        lead["wp_theme"]       = wp["wp_theme"]
        lead["wp_plugins"]     = wp["wp_plugins"]
        if wp["is_wordpress"]:
            print(f"         WP:  {wp['wp_confidence']}  Theme: {wp['wp_theme'] or 'Unknown'}  Plugins: {wp['wp_plugins'][:40] or 'None'}")
    else:
        lead["seo_score"]    = ""
        lead["seo_grade"]    = "N/A"
        lead["https"]        = "No"
        lead["has_title"]    = ""
        lead["has_meta"]     = ""
        lead["has_h1"]       = ""
        lead["has_sitemap"]  = ""
        lead["load_time"]    = ""
        lead["mobile"]       = ""
        lead["linkedin_url"] = ""
        lead["seo_issues"]   = "No website"
        lead["is_wordpress"] = "No"
        lead["wp_confidence"]= ""
        lead["wp_version"]   = ""
        lead["wp_theme"]     = ""
        lead["wp_plugins"]   = ""

    # Auto-save progress after each lead is processed
    try:
        with open(OUTPUT_FILE, "w") as f:
            json.dump(leads, f, indent=2)
    except Exception as e:
        print(f"Error auto-saving progress: {e}")

print(f"\n[DONE] Enriched {len(leads)} leads saved to {OUTPUT_FILE}")
print("Now run:  py -W ignore sheets/google_sheets.py --clear")

