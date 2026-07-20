# SEO Audit Engine
# Audits a website URL and returns SEO metrics + score (0-100)

import sys
import io
import time
import requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

# Fix Windows terminal Unicode encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TIMEOUT = 8  # seconds per request


def fetch_page(url: str):
    """Fetch a URL and return (response, load_time_seconds). Returns (None, None) on failure."""
    try:
        if not url.startswith("http"):
            url = "https://" + url
        start = time.time()
        resp = requests.get(url, timeout=TIMEOUT, headers={
            "User-Agent": "Mozilla/5.0 (compatible; SEOAuditBot/1.0)"
        }, allow_redirects=True)
        load_time = round(time.time() - start, 2)
        return resp, load_time
    except Exception:
        return None, None


def check_url_exists(url: str) -> bool:
    """Check if a URL returns 200."""
    try:
        resp = requests.get(url, timeout=TIMEOUT, headers={
            "User-Agent": "Mozilla/5.0 (compatible; SEOAuditBot/1.0)"
        })
        return resp.status_code == 200
    except Exception:
        return False


def audit_website(url: str) -> dict:
    """
    Run SEO audit on a website URL.
    Returns a dict with all metrics and a 0-100 score.
    """
    if not url:
        return _empty_audit()

    # Normalize URL
    if not url.startswith("http"):
        url = "https://" + url

    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"

    metrics = {
        "seo_score": 0,
        "seo_grade": "Poor",
        "https": False,
        "has_title": False,
        "title_text": "",
        "has_meta_desc": False,
        "meta_desc_text": "",
        "has_h1": False,
        "has_sitemap": False,
        "has_robots": False,
        "load_time": None,
        "mobile_friendly": False,
        "has_canonical": False,
        "has_og_tags": False,
        "has_schema": False,
        "images_with_alt": 0,
        "images_total": 0,
        "word_count": 0,
        "linkedin_url": "",
        "seo_issues": []
    }

    # --- Fetch main page ---
    resp, load_time = fetch_page(url)
    if resp is None:
        metrics["seo_issues"].append("Site unreachable")
        metrics["seo_grade"] = "Poor"
        return metrics

    metrics["load_time"] = load_time
    metrics["https"] = url.startswith("https://")

    # Parse HTML
    soup = BeautifulSoup(resp.text, "lxml")

    # --- Title ---
    title_tag = soup.find("title")
    if title_tag and title_tag.get_text(strip=True):
        metrics["has_title"] = True
        metrics["title_text"] = title_tag.get_text(strip=True)[:80]
    else:
        metrics["seo_issues"].append("No title tag")

    # --- Meta Description ---
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content", "").strip():
        metrics["has_meta_desc"] = True
        metrics["meta_desc_text"] = meta_desc["content"].strip()[:160]
    else:
        metrics["seo_issues"].append("No meta description")

    # --- H1 ---
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        metrics["has_h1"] = True
    else:
        metrics["seo_issues"].append("No H1 tag")

    # --- Mobile viewport ---
    viewport = soup.find("meta", attrs={"name": "viewport"})
    if viewport:
        metrics["mobile_friendly"] = True
    else:
        metrics["seo_issues"].append("No mobile viewport meta tag")

    # --- Canonical ---
    canonical = soup.find("link", attrs={"rel": "canonical"})
    if canonical:
        metrics["has_canonical"] = True

    # --- Open Graph ---
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title:
        metrics["has_og_tags"] = True

    # --- Schema.org ---
    schema = soup.find("script", attrs={"type": "application/ld+json"})
    if schema:
        metrics["has_schema"] = True

    # --- Images alt tags ---
    images = soup.find_all("img")
    metrics["images_total"] = len(images)
    metrics["images_with_alt"] = sum(1 for img in images if img.get("alt", "").strip())

    # --- Word count ---
    body = soup.find("body")
    if body:
        text = body.get_text(separator=" ", strip=True)
        metrics["word_count"] = len(text.split())
    if metrics["word_count"] < 300:
        metrics["seo_issues"].append("Low word count (<300)")

    # --- Load time check ---
    if load_time and load_time > 3:
        metrics["seo_issues"].append(f"Slow load time ({load_time}s)")

    # --- Robots.txt ---
    robots_url = urljoin(base_url, "/robots.txt")
    metrics["has_robots"] = check_url_exists(robots_url)
    if not metrics["has_robots"]:
        metrics["seo_issues"].append("No robots.txt")

    # --- Sitemap ---
    sitemap_url = urljoin(base_url, "/sitemap.xml")
    metrics["has_sitemap"] = check_url_exists(sitemap_url)
    if not metrics["has_sitemap"]:
        metrics["seo_issues"].append("No sitemap.xml")

    # --- HTTPS check ---
    if not metrics["https"]:
        metrics["seo_issues"].append("No HTTPS/SSL")

    # --- LinkedIn check ---
    metrics["linkedin_url"] = ""
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "linkedin.com" in href:
            metrics["linkedin_url"] = href
            break


    # --- Calculate Score ---
    score = 0
    if metrics["https"]:              score += 15
    if metrics["has_title"]:          score += 15
    if metrics["has_meta_desc"]:      score += 15
    if metrics["has_h1"]:             score += 10
    if metrics["mobile_friendly"]:    score += 10
    if metrics["has_robots"]:         score += 5
    if metrics["has_sitemap"]:        score += 5
    if metrics["has_canonical"]:      score += 5
    if metrics["has_og_tags"]:        score += 5
    if metrics["has_schema"]:         score += 5
    if metrics["images_total"] > 0 and metrics["images_with_alt"] == metrics["images_total"]:
        score += 5
    if metrics["word_count"] >= 300:  score += 5
    if load_time and load_time <= 3:  score += 5 - (load_time / 3 * 2)  # Bonus for speed

    score = min(100, max(0, round(score)))
    metrics["seo_score"] = score
    metrics["seo_grade"] = grade_score(score)

    return metrics


def grade_score(score: int) -> str:
    """Convert numeric score to grade label."""
    if score >= 81:
        return "Excellent"
    elif score >= 61:
        return "Good"
    elif score >= 31:
        return "Average"
    else:
        return "Poor"


def _empty_audit() -> dict:
    """Return empty audit result for leads with no website."""
    return {
        "seo_score": 0,
        "seo_grade": "N/A",
        "https": False,
        "has_title": False,
        "title_text": "",
        "has_meta_desc": False,
        "meta_desc_text": "",
        "has_h1": False,
        "has_sitemap": False,
        "has_robots": False,
        "load_time": None,
        "mobile_friendly": False,
        "has_canonical": False,
        "has_og_tags": False,
        "has_schema": False,
        "images_with_alt": 0,
        "images_total": 0,
        "word_count": 0,
        "linkedin_url": "",
        "seo_issues": ["No website"]
    }


def detect_wordpress(url: str) -> dict:
    """
    Detect if a website is built on WordPress.
    Returns dict with is_wordpress, confidence, version, theme, plugins.
    """
    import re

    result = {
        "is_wordpress": False,
        "wp_confidence": "No",
        "wp_version": "",
        "wp_theme": "",
        "wp_plugins": ""
    }

    if not url:
        return result

    if not url.startswith("http"):
        url = "https://" + url

    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"

    strong_signals = 0
    medium_signals = 0
    weak_signals   = 0

    # --- Fetch main page ---
    try:
        resp = requests.get(url, timeout=TIMEOUT, headers={
            "User-Agent": "Mozilla/5.0 (compatible; SEOAuditBot/1.0)"
        }, allow_redirects=True)
        html = resp.text
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        return result

    # Signal 1: /wp-content/ in page source (STRONG)
    if "/wp-content/" in html:
        strong_signals += 1

    # Signal 2: Generator meta tag (STRONG)
    generator = soup.find("meta", attrs={"name": "generator"})
    if generator and "wordpress" in generator.get("content", "").lower():
        strong_signals += 1
        # Extract version
        version_match = re.search(r"WordPress\s+([\d.]+)", generator.get("content", ""), re.I)
        if version_match:
            result["wp_version"] = version_match.group(1)

    # Signal 3: /wp-json/ REST API (STRONG)
    try:
        wj = requests.get(urljoin(base_url, "/wp-json/"), timeout=5, headers={
            "User-Agent": "Mozilla/5.0"
        })
        if wj.status_code == 200 and "wp/v2" in wj.text:
            strong_signals += 1
    except Exception:
        pass

    # Signal 4: /wp-login.php (MEDIUM)
    try:
        wl = requests.get(urljoin(base_url, "/wp-login.php"), timeout=5, headers={
            "User-Agent": "Mozilla/5.0"
        }, allow_redirects=True)
        if wl.status_code in (200, 302) and ("user_login" in wl.text or "WordPress" in wl.text):
            medium_signals += 1
    except Exception:
        pass

    # Signal 5: /xmlrpc.php (MEDIUM)
    try:
        xr = requests.get(urljoin(base_url, "/xmlrpc.php"), timeout=5, headers={
            "User-Agent": "Mozilla/5.0"
        })
        if xr.status_code == 405 or "XML-RPC" in xr.text:
            medium_signals += 1
    except Exception:
        pass

    # Signal 6: /readme.html (WEAK)
    try:
        rh = requests.get(urljoin(base_url, "/readme.html"), timeout=5, headers={
            "User-Agent": "Mozilla/5.0"
        })
        if rh.status_code == 200 and "wordpress" in rh.text.lower():
            weak_signals += 1
            if not result["wp_version"]:
                v = re.search(r"Version\s+([\d.]+)", rh.text)
                if v:
                    result["wp_version"] = v.group(1)
    except Exception:
        pass

    # Signal 7: Extract WP Theme from source (BONUS)
    theme_match = re.search(r"/wp-content/themes/([^/\"']+)/", html)
    if theme_match:
        result["wp_theme"] = theme_match.group(1)

    # Signal 8: Extract WP Plugins from source (BONUS)
    plugin_matches = re.findall(r"/wp-content/plugins/([^/\"']+)/", html)
    if plugin_matches:
        unique_plugins = list(dict.fromkeys(plugin_matches))[:5]  # max 5
        result["wp_plugins"] = ", ".join(unique_plugins)

    # --- Determine confidence ---
    if strong_signals >= 2:
        result["is_wordpress"] = True
        result["wp_confidence"] = "Confirmed"
    elif strong_signals == 1:
        result["is_wordpress"] = True
        result["wp_confidence"] = "Likely"
    elif medium_signals >= 2:
        result["is_wordpress"] = True
        result["wp_confidence"] = "Possibly"
    elif medium_signals == 1 or weak_signals >= 1:
        result["wp_confidence"] = "Possibly"
    else:
        result["wp_confidence"] = "No"

    return result


if __name__ == "__main__":
    # Quick test
    test_url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    print(f"Auditing: {test_url}")
    result = audit_website(test_url)
    print(f"Score:    {result['seo_score']}/100  ({result['seo_grade']})")
    print(f"HTTPS:    {result['https']}")
    print(f"Title:    {result['has_title']} — {result['title_text']}")
    print(f"Meta:     {result['has_meta_desc']}")
    print(f"H1:       {result['has_h1']}")
    print(f"Sitemap:  {result['has_sitemap']}")
    print(f"Mobile:   {result['mobile_friendly']}")
    print(f"Load:     {result['load_time']}s")
    print(f"Issues:   {', '.join(result['seo_issues']) or 'None'}")
    print()
    wp = detect_wordpress(test_url)
    print(f"WordPress:  {wp['wp_confidence']}")
    print(f"WP Version: {wp['wp_version'] or 'Unknown'}")
    print(f"WP Theme:   {wp['wp_theme'] or 'Unknown'}")
    print(f"WP Plugins: {wp['wp_plugins'] or 'None detected'}")

