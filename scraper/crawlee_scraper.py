import asyncio
import os
import re
import shutil
import sys
from typing import List, Dict

# Fix Windows terminal Unicode encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

try:
    from crawlee.crawlers import PlaywrightCrawler, PlaywrightCrawlingContext
    from crawlee.storages import Dataset
    HAS_CRAWLEE = True
except ImportError:
    HAS_CRAWLEE = False


async def _run_crawlee_scraper(query: str, city: str, max_results: int = 20) -> List[Dict]:
    """Internal helper to execute the Crawlee Playwright scraper."""
    
    # 1. Configure unique storage directory for this run to avoid collisions and FileNotFoundError
    run_id = f"{query}_{city}".replace(" ", "_").replace("/", "_").lower()
    storage_dir = os.path.join(os.getcwd(), "storage", f"run_{run_id}")
    
    if os.path.exists(storage_dir):
        try:
            shutil.rmtree(storage_dir)
        except Exception:
            pass
            
    from crawlee.configuration import Configuration
    Configuration.get_global_configuration().storage_dir = storage_dir

    # 2. Define search URL
    search_query = f"{query} in {city}"
    search_url = f"https://www.google.com/maps/search/{search_query.replace(' ', '+')}"
    
    leads = []

    # 3. Configure crawler
    # We set headless=True, but we can set to False to debug.
    crawler = PlaywrightCrawler(
        max_requests_per_crawl=1,
        headless=True,
        browser_type="chromium"
    )

    @crawler.router.default_handler
    async def request_handler(context: PlaywrightCrawlingContext) -> None:
        context.log.info(f"Navigating to: {context.request.url}")
        page = context.page

        # Wait for the results pane or a redirect to a single place page
        try:
            # We wait for either the list (role="feed") or the place details container
            await page.wait_for_selector('div[role="feed"], h1', timeout=15000)
        except Exception:
            context.log.warning("Timeout waiting for search results container.")
            return

        # Check if we got redirected to a single place page
        if "/maps/place/" in page.url or await page.query_selector('button[data-item-id="address"]'):
            # Single business details page
            context.log.info("Redirected directly to single business page.")
            
            name = ""
            h1 = await page.query_selector('h1')
            if h1:
                name = await h1.inner_text()

            phone = ""
            phone_el = await page.query_selector('button[data-item-id^="phone:tel:"]')
            if phone_el:
                phone_id = await phone_el.get_attribute('data-item-id')
                if phone_id:
                    phone = phone_id.replace("phone:tel:", "").strip()

            website = ""
            website_el = await page.query_selector('a[data-item-id="authority"]')
            if website_el:
                website = await website_el.get_attribute('href')

            address = ""
            address_el = await page.query_selector('button[data-item-id="address"]')
            if address_el:
                address = await address_el.inner_text()

            category = ""
            category_el = await page.query_selector('button[jsaction*="category"]')
            if category_el:
                category = await category_el.inner_text()

            rating = ""
            reviews = 0
            rating_container = await page.query_selector('div.F7nice')
            if rating_container:
                spans = await rating_container.query_selector_all('span')
                if spans:
                    rating_str = await spans[0].inner_text()
                    if rating_str:
                        try:
                            rating = float(rating_str.strip())
                        except ValueError:
                            pass
                    if len(spans) > 1:
                        reviews_str = await spans[1].inner_text()
                        try:
                            reviews = int(reviews_str.replace("(", "").replace(")", "").replace(",", "").strip())
                        except ValueError:
                            pass

            if name:
                lead = {
                    "name": name,
                    "phone": phone,
                    "website": website,
                    "address": address,
                    "city": city,
                    "category": category or "Architect/Studio",
                    "rating": rating,
                    "reviews": reviews,
                    "maps_link": page.url
                }
                await context.push_data([lead])
            return

        # List view: Scroll results panel
        feed = await page.query_selector('div[role="feed"]')
        if feed:
            context.log.info("Results list feed found. Scrolling to load items...")
            # We scroll several times to load enough items
            last_height = 0
            scroll_count = 0
            # Scroll until we have enough or can't scroll more
            while scroll_count < 10:
                await page.evaluate('(el) => el.scrollTop = el.scrollHeight', feed)
                await asyncio.sleep(2)
                
                # Check how many cards loaded
                cards = await page.query_selector_all('div.Nv2PK')
                if len(cards) >= max_results:
                    context.log.info(f"Loaded {len(cards)} listings. Stopping scroll.")
                    break
                    
                new_height = await page.evaluate('(el) => el.scrollHeight', feed)
                if new_height == last_height:
                    # Might have reached the end
                    break
                last_height = new_height
                scroll_count += 1

        # Extract data from listing cards
        cards = await page.query_selector_all('div.Nv2PK')
        context.log.info(f"Extracting details from {len(cards)} cards...")
        
        def extract_phone_from_text(text: str) -> str:
            # Look for sequences of digits (length >= 8) with spaces, hyphens, or brackets
            matches = re.findall(r'(?:\+?\d{1,3}[- ]?)?\(?\d{3,5}\)?[- ]?\d{3,5}[- ]?\d{3,5}', text)
            if matches:
                for match in matches:
                    digit_count = sum(c.isdigit() for c in match)
                    if digit_count >= 8:
                        return match.strip()
            return ""

        results = []
        for card in cards[:max_results]:
            text = await card.inner_text()
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            
            # Remove consecutive duplicates
            clean_lines = []
            for line in lines:
                if not clean_lines or line != clean_lines[-1]:
                    clean_lines.append(line)
                    
            if not clean_lines:
                continue
                
            name = clean_lines[0]
            
            # Maps link
            maps_link = f"https://www.google.com/maps/search/?api=1&query={name.replace(' ', '%20')}"
            name_el = await card.query_selector('a.hfpxzc')
            if name_el:
                href = await name_el.get_attribute('href')
                if href:
                    maps_link = href

            # Website
            website = ""
            website_el = await card.query_selector('a[data-item-id="authority"]')
            if website_el:
                website = await website_el.get_attribute('href')
            else:
                links = await card.query_selector_all('a')
                for link in links:
                    href = await link.get_attribute('href')
                    if href and href.startswith('http') and 'google.com' not in href:
                        website = href
                        break

            # Phone: Method 1 (HTML element)
            phone = ""
            phone_el = await card.query_selector('button[data-item-id^="phone:tel:"]')
            if phone_el:
                phone_id = await phone_el.get_attribute('data-item-id')
                if phone_id:
                    phone = phone_id.replace("phone:tel:", "").strip()

            # Phone: Method 2 (Text regex)
            if not phone:
                for line in clean_lines[1:]:
                    if line in ["Website", "Directions"]:
                        continue
                    found_phone = extract_phone_from_text(line)
                    if found_phone:
                        phone = found_phone
                        break

            # Rating
            rating = ""
            rating_idx = 1
            if len(clean_lines) > 1:
                try:
                    rating = float(clean_lines[1])
                    rating_idx = 2
                except ValueError:
                    pass

            # Info line (contains category and address)
            category = "Architect/Studio"
            address = ""
            if len(clean_lines) > rating_idx:
                info_line = clean_lines[rating_idx]
                # Split using common separator characters in Google Maps card details
                parts = [p.strip() for p in re.split(r'\s*[·\ufffd\u2022\u25aa\ue934\u200b\ue80b\ue52e]+\s*', info_line) if p.strip()]
                
                if parts:
                    category = parts[0]
                    if len(parts) > 1:
                        address = ", ".join(parts[1:])
            
            # If address is still empty, let's look for a line containing city name or comma
            if not address:
                for line in clean_lines[rating_idx+1:]:
                    if line in ["Website", "Directions"] or line == phone:
                        continue
                    if "," in line or city.lower() in line.lower():
                        address = line
                        break

            # Reviews
            reviews = 0
            reviews_el = await card.query_selector('span.UY7F9')
            if reviews_el:
                try:
                    rev_text = await reviews_el.inner_text()
                    reviews = int(rev_text.replace("(", "").replace(")", "").replace(",", "").strip())
                except Exception:
                    pass
            
            results.append({
                "name": name,
                "phone": phone,
                "website": website,
                "address": address,
                "city": city,
                "category": category,
                "rating": rating,
                "reviews": reviews,
                "maps_link": maps_link
            })
        
        if results:
            await context.push_data(results)

    # 4. Start the crawl
    await crawler.run([search_url])
    
    # 5. Retrieve items from the dataset
    dataset = await Dataset.open()
    data = await dataset.get_data()
    results = [dict(item) for item in data.items]
    
    # 6. Clean up this specific run's storage directory to save disk space
    if os.path.exists(storage_dir):
        try:
            await asyncio.sleep(0.5)
            shutil.rmtree(storage_dir)
        except Exception:
            pass
            
    return results


def scrape_leads_local(query: str, city: str, max_results: int = 20) -> tuple:
    """External synchronous entrypoint to run Crawlee.
    Returns (success, results).
    """
    if not HAS_CRAWLEE:
        print("\n[ERROR] Crawlee is not installed. Please install it using:")
        print("        pip install \"crawlee[playwright]\"")
        print("        playwright install chromium")
        return False, []

    print(f"   [LOCAL] Launching Crawlee Playwright crawler...")
    try:
        # Run the async loop
        results = asyncio.run(_run_crawlee_scraper(query, city, max_results))
        return True, results
    except Exception as e:
        print(f"   [LOCAL ERROR] Crawlee scraper failed: {e}")
        import traceback
        traceback.print_exc()
        return False, []


if __name__ == "__main__":
    # Test run
    success, leads = scrape_leads_local("architects", "Surat", 5)
    print(f"Success: {success}, Count: {len(leads)}")
    if leads:
        print("Sample:", leads[0])
