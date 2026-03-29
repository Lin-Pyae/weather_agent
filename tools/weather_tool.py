import requests
from langchain_core.tools import tool

# Simple coordinate mapping for Myanmar cities
MYANMAR_CITIES = {
    "yangon": {"lat": 16.8409, "lon": 96.1292},
    "mandalay": {"lat": 21.9588, "lon": 96.0891},
    "naypyidaw": {"lat": 19.745, "lon": 96.1297},
    "taunggyi": {"lat": 20.783, "lon": 97.033},
    "magway": {"lat": 20.15, "lon": 94.916},
    "default": {"lat": 21.0, "lon": 96.0}  # Myanmar-ish fallback if not found
}

@tool
def get_weather(location: str) -> str:
    """Fetches the current weather conditions for a given city in Myanmar.
    Useful for advising farmers if it is a good day to dry or transport crops.
    """
    loc_key = location.lower().strip()
    
    # Simple fallback coordinate selection
    coords = MYANMAR_CITIES.get(loc_key, None)
    
    # Try finding substring gracefully (e.g. if prompt is 'Mandalay Region')
    if not coords:
        for city, c in MYANMAR_CITIES.items():
            if city in loc_key:
                coords = c
                break
                
    if not coords:
        coords = MYANMAR_CITIES["mandalay"] # Default
        
    url = f"https://api.open-meteo.com/v1/forecast?latitude={coords['lat']}&longitude={coords['lon']}&current=temperature_2m,relative_humidity_2m,precipitation,rain,weather_code&timezone=Asia%2FYangon"
    
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()
        current = data.get("current", {})
        
        temp = current.get("temperature_2m", "N/A")
        rain = current.get("rain", 0)
        humidity = current.get("relative_humidity_2m", "N/A")
        
        is_raining = "ရှိပါတယ်" if rain > 0 else "မရှိပါ"
        
        return (
            f"{location} ရဲ့ မိုးလေဝသ: "
            f"အပူချိန် {temp}°C၊ စိုထိုင်းဆ {humidity}%။ "
            f"လက်ရှိ မိုးရွာနေခြင်း {is_raining}။ မိုးရေချိန် {rain}mm။"
        )
    except Exception as e:
        return f"တောင်းပန်ပါသည်။ {location} အတွက် မိုးလေဝသဒေတာ ရယူမရပါ။ ({str(e)})"
