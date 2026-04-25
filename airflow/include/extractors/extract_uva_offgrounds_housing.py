from urllib.parse import urljoin

from bs4 import BeautifulSoup
from curl_cffi import requests as curl_requests
import pandas as pd
import re


BASE_URL = "https://offgroundshousing.student.virginia.edu"
LISTINGS_URL = f"{BASE_URL}/housing"
IMPERSONATE_BROWSER = "chrome124"


def fetch_soup(url):
    response = curl_requests.get(url, impersonate=IMPERSONATE_BROWSER, timeout=30)
    response.raise_for_status()

    if "Access Denied" in response.text:
        raise RuntimeError(f"Access denied while fetching {url}")

    return BeautifulSoup(response.text, "lxml")


def extract_uva_offgrounds_housing():
    links = []
    seen_links = set()
    page_num = 1

    while True:
        url = LISTINGS_URL if page_num == 1 else f"{LISTINGS_URL}/page-{page_num}"
        print(f"Scraping: {url}")

        try:
            soup = fetch_soup(url)
            page_links = []

            for tag in soup.select('a.card-anchor[href*="/housing/property/"]'):
                href = tag.get("href")
                if not href:
                    continue

                full_link = href if href.startswith("http") else urljoin(BASE_URL, href)
                if full_link in seen_links:
                    continue

                seen_links.add(full_link)
                links.append(full_link)
                page_links.append(full_link)
                print(full_link)

            if not page_links:
                print(f"No listings found on page {page_num}. Stopping.")
                break

            page_num += 1
        except Exception as e:
            print(f"Stopped at page {page_num}: {e}")
            break

    return links


def extracting_housing_links(links):
    houses = []

    for link in links:
        print("\n" + "=" * 80)
        print(f"[DEBUG] Extracting details from: {link}")

        try:
            soup = fetch_soup(link)

            property_address = extract_address(soup)
            if property_address:
                print(f"[DEBUG] Extracted property address: {property_address}")

            property_summary_text = extract_housing_info(soup)
            print("[DEBUG] property_summary_text:", property_summary_text)

            distance = extract_distance(soup)
            print("[DEBUG] distance:", distance)

            promotion = extract_promotion(soup)
            print("[DEBUG] promotion:", promotion)

            floor_plan_container = soup.select_one("table.floor-plan-table")
            print("[DEBUG] floor_plan_container found:", floor_plan_container is not None)

            floor_plans_extracted = extract_floor_plans(floor_plan_container)
            print("[DEBUG] floor_plans_extracted:", floor_plans_extracted)

            parking_header = soup.find("h2", string=re.compile("Fees and Policies", re.I))
            print("[DEBUG] parking header found:", parking_header is not None)

            parking_pet_info = (
                extract_parking_pet_info(parking_header.parent)
                if parking_header
                else {"summary": None, "charges": []}
            )
            print("[DEBUG] parking_pet_info:", parking_pet_info)

            amenities_extracted = extract_amenities(soup)
            print("[DEBUG] amenities_extracted:", amenities_extracted)

            houses.append(
                {
                    "link": link,
                    "distance": distance,
                    "address": property_address,
                    "promotion": promotion,
                    "floor_plans": floor_plans_extracted,
                    "parking_pet_info": parking_pet_info,
                    "amenities": amenities_extracted,
                    "property_summary": property_summary_text,
                }
            )
        except Exception as e:
            print(f"[ERROR] Error extracting from {link}: {e}")

    return houses


def extract_distance(soup):
    tag = soup.select_one('div[data-qaid="dropdownLabel"] span')
    text = tag.get_text(strip=True) if tag else None

    if not text:
        match = re.search(r"([\d.]+)\s+miles?\s+to\s+UVa", soup.get_text(" ", strip=True), re.I)
        if not match:
            print("[DEBUG] Distance not found")
            return None
        text = match.group(0)

    print("[DEBUG] Raw distance text:", text)

    match = re.search(r"([\d.]+)", text)
    distance = float(match.group(1)) if match else None

    print("[DEBUG] Parsed distance:", distance)
    return distance


def extract_promotion(soup):
    promotion_container = soup.select_one("section.promotions")
    if promotion_container:
        promotion_tag = promotion_container.select_one("p.text.word-wrap")
        return promotion_tag.get_text(strip=True) if promotion_tag else None

    return None


def _normalize_floor_plan_header(text):
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def _floor_plan_header_map(floor_plan_container):
    headers = {}
    for index, header in enumerate(floor_plan_container.select("thead th")):
        label = _normalize_floor_plan_header(header.get_text(" ", strip=True))
        if label:
            headers[label] = index
    return headers


def _find_row_cell(row, header_map, *header_names):
    cells = row.find_all("td", recursive=False)
    if not cells:
        cells = row.find_all("td")

    for header_name in header_names:
        index = header_map.get(header_name)
        if index is not None and index < len(cells):
            return cells[index]
    return None


def _select_floor_plan_cell(row, header_map, selector, *header_names):
    cell = row.select_one(selector)
    if cell:
        return cell
    return _find_row_cell(row, header_map, *header_names)


def infer_frequency(category, raw_value):
    frequency = extract_frequency(raw_value)
    if frequency:
        return frequency
    if category == "one_time_basics" and extract_amount(raw_value) is not None:
        return "one_time"
    return None


def extract_floor_plans(floor_plan_container):
    floor_plans = []

    if not floor_plan_container:
        print("[DEBUG] No floor plan container found")
        return floor_plans

    header_map = _floor_plan_header_map(floor_plan_container)
    rows = floor_plan_container.select('tr.floor-plan-row[data-qaid="floorPlanRow"]')
    print(f"[DEBUG] Found {len(rows)} desktop floor plan rows")

    for i, row in enumerate(rows, start=1):
        if "left-align" in row.get("class", []):
            continue

        bedrooms = None
        bathrooms = None
        price = None
        sqft = None
        availability = None
        max_occupants = None

        beds_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="beds"]',
            "beds",
            "bedrooms",
        )
        baths_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="baths"]',
            "baths",
            "bathrooms",
        )
        price_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="price"]',
            "price",
        )
        sqft_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="sqFeet"]',
            "sq feet",
            "sq. feet",
            "sqft",
            "square feet",
            "square footage",
        )
        availability_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="availability"]',
            "beginning date",
            "availability",
            "available",
        )
        occupants_tag = _select_floor_plan_cell(
            row,
            header_map,
            'td[data-qaid="maxOccupants"]',
            "max occupants",
            "occupants",
            "max residents",
        )

        if beds_tag:
            bedrooms = beds_tag.get_text(" ", strip=True)

        if baths_tag:
            bathrooms = baths_tag.get_text(" ", strip=True)

        if price_tag:
            price_text = price_tag.get_text(" ", strip=True)
            match = re.search(r"\$[\d,]+(?:\s*-\s*\$?[\d,]+)?", price_text)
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

        has_listing_signal = any(
            value not in (None, "")
            for key, value in plan.items()
            if key != "sqft"
        )
        if not has_listing_signal:
            print(f"[DEBUG] Skipping sparse floor plan {i}: {plan}")
            continue

        print(f"[DEBUG] Floor plan {i}: {plan}")
        floor_plans.append(plan)

    return floor_plans


def extract_parking_pet_info(fees_section):
    summary = {}
    charge_rows = []

    if not fees_section:
        return {"summary": None, "charges": []}

    summary_tag = fees_section.select_one("p.mt-4.whitespace-pre-wrap.break-words")
    if summary_tag:
        summary_text = summary_tag.get_text(" ", strip=True)
        if summary_text:
            lowered = summary_text.lower()
            summary["summary_text"] = summary_text
            summary["parking"] = extract_parking(lowered)
            summary["pets"] = extract_pets(lowered)
            summary["housing_type"] = extract_housing_type(lowered)

    panels = fees_section.select('[data-qaid="tabPanel"]')

    for panel in panels:
        comments_heading = panel.find("h4", string=re.compile(r"comments", re.I))
        if comments_heading:
            comments_tag = comments_heading.find_next("p")
            if comments_tag:
                summary["comments"] = comments_tag.get_text(" ", strip=True)

        for policy in panel.find_all("fr-policy-list"):
            heading_tag = policy.find(["h3", "h4"])
            if not heading_tag:
                continue

            heading = heading_tag.get_text(strip=True)
            category = normalize_category(heading)

            for item in policy.find_all("li"):
                value_tag = item.find("div", class_="text-right")
                raw_value = value_tag.get_text(" ", strip=True) if value_tag else None

                label = None
                for div in item.find_all("div"):
                    txt = div.get_text(" ", strip=True)
                    if not txt or txt == raw_value:
                        continue
                    label = txt
                    break

                if not label:
                    continue

                is_varies = "varies" in raw_value.lower() if raw_value else False
                is_included = "included" in raw_value.lower() if raw_value else False
                is_usage_based = "usage" in raw_value.lower() if raw_value else False
                is_free = (
                    "free" in raw_value.lower() or "no fees" in raw_value.lower()
                ) if raw_value else False

                charge_rows.append(
                    {
                        "category": category,
                        "heading": heading,
                        "label": label,
                        "raw_value": raw_value,
                        "amount": extract_amount(raw_value),
                        "frequency": infer_frequency(category, raw_value),
                        "raw_text": f"{label} {raw_value}".strip() if raw_value else label,
                        "is_varies": is_varies,
                        "is_included": is_included,
                        "is_usage_based": is_usage_based,
                        "is_free": is_free,
                    }
                )

    return {"summary": summary, "charges": charge_rows}


def extract_amount(text):
    if not text:
        return None
    match = re.search(r"\$([\d,]+(?:\.\d{1,2})?)", text)
    if match:
        return float(match.group(1).replace(",", ""))
    return None


def extract_frequency(text):
    if not text:
        return None

    text = text.lower()

    patterns = {
        "monthly": r"/\s*mo\b",
        "yearly": r"/\s*yr\b",
        "daily": r"/\s*day\b",
        "one_time": r"one[-\s]?time",
        "occurrence": r"/\s*occurrence\b",
        "lease": r"/\s*lease\b"
    }

    for freq, pattern in patterns.items():
        if re.search(pattern, text):
            return freq

    return None


def normalize_category(heading):
    h = heading.strip().lower()
    mapping = {
        "dogs": "dogs",
        "cats": "cats",
        "other pets": "other_pets",
        "pet fees": "pet_fees",
        "surface lot": "parking",
        "garage": "parking",
        "garage detached": "parking",
        "covered": "parking",
        "street": "parking",
        "utilities & essentials": "utilities",
        "one-time basics": "one_time_basics",
        "situational": "situational",
        "personalized add-ons": "personalized_addons",
        "bike storage": "storage",
        "small storage": "storage",
        "medium storage": "storage",
        "large storage": "storage",
        "storage unit": "storage",
    }
    return mapping.get(h, h.replace(" ", "_").replace("-", "_"))


def extract_pets(text):
    if "pets allowed" in text:
        return True
    if "no pets" in text:
        return False
    return None


def extract_parking(text):
    if not text:
        return None
    if "no parking" in text:
        return "none"
    if "parking" in text:
        if "fee" in text or "paid" in text or "rentable" in text:
            return "paid"
        if "included" in text or "free" in text:
            return "free"
        return "available"

    return None


def extract_housing_type(text):
    if not text:
        return None
    text = text.lower()
    if "apartment" in text:
        return "apartment"
    if "townhome" in text or "townhouse" in text:
        return "townhome"
    if "condo" in text:
        return "condo"
    if "house" in text:
        return "house"
    if "duplex" in text:
        return "duplex"
    return None


def extract_amenities(soup):
    items = []
    seen = set()

    amenities_heading = soup.find(["h1", "h2", "h3"], string=re.compile(r"^Amenities$", re.I))
    if not amenities_heading:
        return items

    section_headings: list[str] = []
    amenity_tags = []

    for sibling in amenities_heading.find_next_siblings():
        sibling_name = getattr(sibling, "name", None)
        if sibling_name in {"h1", "h2"}:
            break

        if sibling_name == "h3":
            heading_text = sibling.get_text(" ", strip=True)
            if heading_text:
                section_headings.append(heading_text)

        amenity_tags.extend(sibling.select("li"))

    if section_headings:
        print(f"[DEBUG] Amenity subsections: {section_headings}")
    print(f"[DEBUG] Found {len(amenity_tags)} amenity items under Amenities")

    for amenity_tag in amenity_tags:
        text = amenity_tag.get_text(" ", strip=True)
        if text and text not in seen:
            seen.add(text)
            items.append(text)

    return items


def extract_housing_info(soup):
    housing_info = {}

    property_name = soup.find("h1")
    if property_name:
        property_name_text = property_name.get_text(strip=True)
        housing_info["property_name"] = property_name_text
        print(f"[DEBUG] Extracted property name: {property_name_text}")

    property_address_text = extract_address(soup)
    if property_address_text:
        housing_info["property_address"] = property_address_text
        print(f"[DEBUG] Extracted property address: {property_address_text}")

    return housing_info


def extract_address(soup):
    address_tag = soup.select_one('[data-qaid="address"], p.address')
    if address_tag:
        return address_tag.get_text(strip=True)
    return None


def main():
    link_list = extract_uva_offgrounds_housing()
    housing = extracting_housing_links(link_list)
    df = pd.DataFrame(housing)
    df.to_csv("uva_offgrounds_housing.csv", index=False)
    return df


if __name__ == "__main__":
    main()
