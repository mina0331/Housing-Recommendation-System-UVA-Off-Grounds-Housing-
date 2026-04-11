from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import re
import pandas as pd

def extract_uva_offgrounds_housing():
    links = []
    seen_links = set()
    base_url = "https://offgroundshousing.student.virginia.edu/housing"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        pw_page = browser.new_page()

        page_num = 1

        while True:
            url = base_url if page_num == 1 else f"{base_url}/page-{page_num}"
            print(f"Scraping: {url}")

            try:
                pw_page.goto(url, wait_until="domcontentloaded", timeout=30000)
                pw_page.wait_for_timeout(2000)

                html = pw_page.content()
                soup = BeautifulSoup(html, "lxml")

                listings = soup.select("li.list-result-item")

                # stop if page has no listings
                if not listings:
                    print(f"No listings found on page {page_num}. Stopping.")
                    break

                new_count = 0

                for listing in listings:
                    tag = listing.select_one("h2.property-title a")
                    if tag and tag.get("href"):
                        href = tag["href"]
                        full_link = (
                            href if href.startswith("http")
                            else f"https://offgroundshousing.student.virginia.edu{href}"
                        )

                        if full_link not in seen_links:
                            seen_links.add(full_link)
                            links.append(full_link)
                            new_count += 1
                            print(full_link)

                # if the page only repeated old results, stop
                if new_count == 0:
                    print(f"No new listings on page {page_num}. Stopping.")
                    break

                page_num += 1

            except Exception as e:
                print(f"Stopped at page {page_num}: {e}")
                break

        browser.close()

    return links

def extracting_housing_links(links):
    houses = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        pw_page = browser.new_page()

        for link in links:
            print("\n" + "=" * 80)
            print(f"[DEBUG] Extracting details from: {link}")

            try:
                pw_page.goto(link, wait_until="domcontentloaded", timeout=30000)
                pw_page.wait_for_timeout(2000)

                html = pw_page.content()
                soup = BeautifulSoup(html, "lxml")

                property_address = extract_address(soup)
                if property_address:
                    print(f"[DEBUG] Extracted property address: {property_address}")

                profile_container = soup.select_one("div.profile-container")
                print("[DEBUG] profile-container found:", profile_container is not None)

                property_summary = profile_container.select_one("section.profile-summary-header-container") if profile_container else None
                property_summary_text = extract_housing_info(property_summary) if property_summary else None
                print("[DEBUG] property_summary_text:", property_summary_text)
                container = profile_container.select_one("div.profile-content")
                print("[DEBUG] profile-content found:", container is not None)

                if not container:
                    print("[DEBUG] Skipping because profile-content is missing")
                    continue

                distance = extract_distance(soup)
                print("[DEBUG] distance:", distance)

                promotion = extract_promotion(container)
                print("[DEBUG] promotion:", promotion)

                floor_plan_container = container.select_one("section.floor-plan-container")
                print("[DEBUG] floor_plan_container found:", floor_plan_container is not None)

                floor_plans_extracted = extract_floor_plans(floor_plan_container)
                print("[DEBUG] floor_plans_extracted:", floor_plans_extracted)

                parking_header = soup.find("h2", string=re.compile("Fees and Policies", re.I))
                print("[DEBUG] parking header found:", parking_header is not None)
 
                parking_pet_info = extract_parking_pet_info(parking_header.parent) if parking_header else None
                print("[DEBUG] parking_pet_info:", parking_pet_info)

                amenities_section = container.select_one("section.amenities-container")
                print("[DEBUG] amenities_section found:", amenities_section is not None)

                amenities_extracted = extract_amenities(amenities_section)
                print("[DEBUG] amenities_extracted:", amenities_extracted)

                house = {
                    "link": link,
                    "distance": distance,
                    "address": property_address,
                    "promotion": promotion,
                    "floor_plans": floor_plans_extracted,
                    "parking_pet_info": parking_pet_info,
                    "amenities": amenities_extracted,
                    "property_summary": property_summary_text
                    
                }

                houses.append(house)

            except Exception as e:
                print(f"[ERROR] Error extracting from {link}: {e}")

        browser.close()

    return houses

def extract_distance(soup):
    tag = soup.select_one('div[data-qaid="dropdownLabel"] span')

    if not tag:
        print("[DEBUG] Distance not found")
        return None

    text = tag.get_text(strip=True)
    print("[DEBUG] Raw distance text:", text)

    match = re.search(r"([\d.]+)", text)
    distance = float(match.group(1)) if match else None

    print("[DEBUG] Parsed distance:", distance)
    return distance


def extract_promotion(container):
    promotion_container = container.select_one("section.promotions")
    if promotion_container:
        promotion_tag = promotion_container.select_one("p.text.word-wrap")
        return promotion_tag.get_text(strip=True) if promotion_tag else None

    return None

def extract_floor_plans(floor_plan_container):
    floor_plans = []

    if not floor_plan_container:
        print("[DEBUG] No floor plan container found")
        return floor_plans

    rows = floor_plan_container.select('tr[data-qaid="floorPlanRow"].hide-xs')
    print(f"[DEBUG] Found {len(rows)} desktop floor plan rows")

    for i, row in enumerate(rows, start=1):
        bedrooms = None
        bathrooms = None
        price = None
        sqft = None
        availability = None
        max_occupants = None

        beds_tag = row.select_one('td[data-qaid="beds"]')
        baths_tag = row.select_one('td[data-qaid="baths"]')
        price_tag = row.select_one('td[data-qaid="price"]')
        sqft_tag = row.select_one('td[data-qaid="sqFeet"]')
        availability_tag = row.select_one('td[data-qaid="availability"]')
        occupants_tag = row.select_one('td[data-qaid="maxOccupants"]')

        if beds_tag:
            bedrooms = beds_tag.get_text(" ", strip=True)

        if baths_tag:
            bathrooms = baths_tag.get_text(" ", strip=True)

        if price_tag:
            price_text = price_tag.get_text(" ", strip=True)
            match = re.search(r"\$[\d,]+", price_text)
            price = match.group(0) if match else price_text

        if sqft_tag:
            sqft_text = sqft_tag.get_text(" ", strip=True).replace(",", "")
            match = re.search(r"\d+", sqft_text)
            sqft = int(match.group(0)) if match else None

        if availability_tag:
            availability = availability_tag.get_text(" ", strip=True)

        if occupants_tag:
            max_occupants = occupants_tag.get_text(" ", strip=True)

        plan = {
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "price": price,
            "sqft": sqft,
            "availability": availability,
            "max_occupants": max_occupants
        }

        print(f"[DEBUG] Floor plan {i}: {plan}")
        floor_plans.append(plan)

    return floor_plans
##
def extract_parking_pet_info(fees_section):
    information = {}

    if not fees_section:
        print("[DEBUG] No fees/policies section found")
        return None

    summary_tag = fees_section.select_one("p.mt-4.whitespace-pre-wrap.break-words")
    if summary_tag:
        summary_text = summary_tag.get_text(" ", strip=True)
        if summary_text:
            lowered = summary_text.lower()
            information["summary_text"] = summary_text
            information["parking"] = extract_parking(lowered)
            information["pets"] = extract_pets(lowered)
            information["housing_type"] = extract_housing_type(lowered)

    panels = fees_section.select('[data-qaid="tabPanel"]')

    for panel in panels:
        text = panel.get_text(" ", strip=True)

        security_deposit = parse_text_security_deposit(text)
        utilities = parse_text_utilities(text)
        pets = parse_text_pets(text)
        parking = parse_text_parking(text)

        if security_deposit is not None:
            information["security_deposit"] = text
        if utilities is not None:
            information["utilities"] = text
        if pets is not None:
            information["pets"] = text
        if parking is not None:
            information["parking"] = text

        for policy in panel.find_all("fr-policy-list"):
            heading_tag = policy.find(["h3", "h4"])
            if not heading_tag:
                continue

            heading = heading_tag.get_text(strip=True).lower()

            if heading not in information:
                information[heading] = {}

            for item in policy.find_all("li"):
                value_tag = item.find("div", class_="text-right")
                value = value_tag.get_text(" ", strip=True) if value_tag else None

                label = None
                for div in item.find_all("div"):
                    text = div.get_text(" ", strip=True)
                    if not text or text == value:
                        continue
                    label = text
                    break

                if label:
                    value = label.strip() if value else None
                    if value is None or value == "":
                        information[heading] = label
                    else: 
                        information[heading][label] = value

        comments_heading = panel.find("h4", string=re.compile(r"comments", re.I))
        if comments_heading:
            comments_tag = comments_heading.find_next("p")
            if comments_tag:
                information["comments"] = comments_tag.get_text(" ", strip=True)

    return information if information else None

def extract_pets(text): 
    if "pets allowed" in text:
        return True
    elif "no pets" in text:
        return False
    else:
        return None
def extract_parking(text):
    if not text:
        return None
    if "no parking" in text:
        return "none"
    elif "parking" in text:
        if "fee" in text or "paid" in text or "rentable" in text:
            return "paid"
        elif "included" in text or "free" in text:
            return "free"
        else:
            return "available"

    return None
def extract_housing_type(text):
    if not text:
        return None
    text = text.lower()
    if "apartment" in text:
        return "apartment"
    elif "townhome" in text or "townhouse" in text:
        return "townhome"
    elif "condo" in text:
        return "condo"
    elif "house" in text:
        return "house"
    elif "duplex" in text:
        return "duplex"
    else:
        return None
def extract_amenities(section):
    if not section:
        print("[DEBUG] No amenities section found")
        return []

    print("[DEBUG] Amenities section found:")

    items = []
    spans = section.select("li span")

    print(f"[DEBUG] Found {len(spans)} amenity spans")

    for i, span in enumerate(spans, start=1):
        text = span.get_text(strip=True)
        print(f"[DEBUG] Amenity {i}: {text}")
        items.append(text)

    return items


def extract_housing_info(property_summary): 
    housing_info = {}
    if not property_summary:
        print("[DEBUG] No property summary found")
        return None

    print("[DEBUG] Property summary found:")  # print first 1000 chars only
    property_info = property_summary.select_one("div.property-name-and-rating-stars-container")
    if property_info: 
        property_name = property_info.select_one("h1.property-name").get_text(strip=True) if property_info.select_one("h1.property-name") else None
        if property_name:
            housing_info["property_name"] = property_name
            print(f"[DEBUG] Extracted property name: {property_name}")
        property_address = property_summary.select_one("div.address-row")
        property_address_text = property_address.select_one("a.preferred-geo-link").get_text(strip=True) if property_address and property_address.select_one("a.preferred-geo-link") else None
        if property_address_text:
            housing_info["property_address"] = property_address_text
            print(f"[DEBUG] Extracted property address: {property_address_text}")
    return housing_info

import json
import re

def extract_address(soup):
    address= None
    address_tag = soup.select_one('[data-qaid="address"]')
    if address_tag:
        address = address_tag.get_text(strip=True) if address_tag else None
    return address

def parse_text_security_deposit(text): 
    if "security deposit" in text.lower():
        match = re.search(r"security deposit[:\s]*\$?([\d,]+)", text, re.I)
        if match:
            return int(match.group(1).replace(",", ""))
    return None

def parse_text_utilities(text):
    if "utilities" in text.lower():
        return text
    return None

def parse_text_parking(text): 
    if "parking" in text.lower():
        return text
    return None
def parse_text_pets(text): 
    if "pets" in text.lower() or "dogs" in text.lower() or "cats" in text.lower():
        return text
    return None

def main(): 
    link_list = extract_uva_offgrounds_housing()
    housing = extracting_housing_links(link_list)
    df = pd.DataFrame(housing)
    df.to_csv("uva_offgrounds_housing.csv", index=False)
    return df
if __name__ == "__main__":
    main()
                              


