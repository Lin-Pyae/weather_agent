import os
import re
import csv
from urllib.parse import parse_qs, urlparse
import requests
from io import StringIO
from langchain_core.tools import tool

DEFAULT_SHEET_URL = "DUMMY_URL"
GOOGLE_SHEET_CSV_URL = os.getenv("GOOGLE_SHEET_CSV_URL", DEFAULT_SHEET_URL)


def _to_google_sheets_csv_url(url: str) -> str | None:
    """
    Accepts common Google Sheets URLs (share/edit/view) and converts to a CSV export URL.
    Returns None if the URL doesn't look like a Google Sheets document link.
    """
    if not url or "DUMMY_URL" in url:
        return None

    parsed = urlparse(url)
    if "docs.google.com" not in (parsed.netloc or ""):
        return None

    # Case 1: already an export link
    if parsed.path.endswith("/export"):
        return url

    # Case 2: normal share link: /spreadsheets/d/<id>/edit
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", parsed.path or "")
    if not m:
        return None

    sheet_id = m.group(1)
    qs = parse_qs(parsed.query or "")
    gid = (qs.get("gid") or [None])[0]
    if gid:
        return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"

@tool
def get_market_prices(crop_name: str) -> str:
    """Fetches the latest market prices for a specific crop (e.g. onion, chili, garlic) 
    from the central Google Sheet database.
    """
    csv_url = _to_google_sheets_csv_url(GOOGLE_SHEET_CSV_URL)
    if not csv_url:
        # Fallback Mock if the user hasn't provided a valid public CSV link yet
        fake_data = {
            "onion": "Bayint Naung: 2500 Ks/Viss (Trend: UP) | Mandalay: 2300 Ks/Viss (Trend: DOWN)",
            "chili": "Mandalay: 8000 Ks/Viss (Trend: UP)",
            "garlic": "Bayint Naung: 5000 Ks/Viss (Trend: DOWN)"
        }
        
        for key in fake_data:
            if key in crop_name.lower() or crop_name.lower() in key:
                return f"{crop_name} အတွက် စျေးနှုန်း (Mock): {fake_data[key]}"
        
        return f"တောင်းပန်ပါသည်။ {crop_name} အတွက် (Mock) စျေးနှုန်းကို မတွေ့ပါ။"

    # Parse actual Google Sheet CSV if URL is live
    try:
        response = requests.get(csv_url, timeout=15)
        response.raise_for_status()
        
        csv_file = StringIO(response.text)
        reader = csv.DictReader(csv_file)
        
        results = []
        for row in reader:
            # Assumes columns like 'Crop', 'Price', 'Trend', 'Exchange'
            crop = row.get("Crop", "").lower()
            if crop_name.lower() in crop or crop in crop_name.lower():
                exchange = row.get("Exchange", "Market")
                price = row.get("Price", "N/A")
                trend = row.get("Trend", "")
                trend_txt = f" (Trend: {trend})" if trend else ""
                results.append(f"{exchange}: {price}{trend_txt}")
                
        if results:
            return f"{crop_name} အတွက် စျေးနှုန်းတွေကို တွေ့ရှိပါတယ်-\n" + "\n".join(results)
        else:
            return f"တောင်းပန်ပါသည်။ Google Sheet ထဲမှာ {crop_name} အတွက် ဒေတာ မတွေ့ပါ။"
            
    except Exception as e:
        return f"တောင်းပန်ပါသည်။ Google Sheet ကနေ စျေးနှုန်းယူရာမှာ အမှားရှိနေပါတယ်။ ({str(e)})"
