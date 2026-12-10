"""Travel tools. Every tool returns {"data": <for the LLM>, "card": <for the UI>}.
Live APIs are used when reachable/keyed; otherwise realistic sample data keeps the UI testable."""
import hashlib
import math
import os
from datetime import date, timedelta
from typing import Any, Optional

import httpx

import database
import places

TIMEOUT = httpx.Timeout(8.0)
WEATHER_TTL = 10 * 60  # live weather is cached for 10 minutes only

KNOWN_PLACES = places.KNOWN_PLACES

DEST_COST_FACTOR = {"goa": 1.25, "mumbai": 1.3, "delhi": 1.1, "leh": 1.35, "udaipur": 1.15,
                    "bali": 1.5, "singapore": 3.0, "bangkok": 1.6, "dubai": 3.2}

FALLBACK_USD_RATES = {"USD": 1.0, "INR": 83.5, "EUR": 0.92, "GBP": 0.79, "AED": 3.67,
                      "SGD": 1.34, "THB": 35.5, "IDR": 15800.0, "JPY": 150.0, "AUD": 1.5}

WMO = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Rime fog",
       51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
       61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
       71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Rain showers",
       81: "Rain showers", 82: "Violent showers", 85: "Snow showers", 86: "Snow showers",
       95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail"}


def _hash_int(text: str, mod: int) -> int:
    return int(hashlib.md5(text.encode()).hexdigest(), 16) % mod


async def _get_json(url: str, params: dict | None = None, headers: dict | None = None,
                    ttl: int = database.CACHE_TTL_SECONDS) -> Any:
    cache_key = url + "?" + "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()) if k != "apiKey")
    hit = database.cache_get(cache_key, ttl)
    if hit is not None:
        return hit
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    database.cache_set(cache_key, data)
    return data


async def geocode(place: str, prefer_country: str = "IN") -> Optional[dict]:
    """Resolve a place name to coordinates. Returns None when the place cannot be found.
    It never invents a location: a wrong guess is what produced 4,000 km "Belgaum to Goa" trips."""
    place = (place or "").strip()
    if not place:
        return None
    known = places.lookup(place)
    if known:
        lat, lon, name, cc = known
        return {"lat": lat, "lon": lon, "name": name, "country": cc, "source": "built-in"}
    try:
        data = await _get_json("https://geocoding-api.open-meteo.com/v1/search",
                               {"name": place, "count": 5, "language": "en"})
        results = data.get("results") or []
        if results:
            # Prefer a match in the home country so "Belgaum" means Belagavi, not a town abroad.
            pick = next((r for r in results if r.get("country_code") == prefer_country), results[0])
            return {"lat": pick["latitude"], "lon": pick["longitude"], "name": pick["name"],
                    "country": pick.get("country_code", ""), "source": "geocoder"}
    except Exception:
        pass
    return None


def _not_found(place: str) -> dict:
    return {"data": {"error": f"PLACE_NOT_FOUND: '{place}'. Ask the user to check the spelling or name a nearby bigger city."},
            "card": None, "not_found": place}


def _haversine_km(a: dict, b: dict) -> float:
    r = 6371.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dphi, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


async def road_distance(a: dict, b: dict) -> tuple[int, str]:
    """Road km between two resolved places, plus how it was computed."""
    air = _haversine_km(a, b)
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{a['lon']},{a['lat']};{b['lon']},{b['lat']}"
        data = await _get_json(url, {"overview": "false"})
        if data.get("code") == "Ok" and data["routes"]:
            return int(round(data["routes"][0]["distance"] / 1000)), "live road routing (OSRM)"
    except Exception:
        pass
    typical = places.road_km_override(a["name"], b["name"])
    if typical:
        return typical, "typical road distance"
    factor = 1.6 if air < 150 else 1.45 if air < 400 else 1.3
    return int(round(max(air * factor, 5))), f"air distance x {factor} road factor"


# ---------------------------------------------------------------- weather
async def get_weather(destination: str) -> dict:
    geo = await geocode(destination)
    if geo is None:
        return _not_found(destination)
    now = None
    try:
        data = await _get_json("https://api.open-meteo.com/v1/forecast", {
            "latitude": geo["lat"], "longitude": geo["lon"], "timezone": "auto", "forecast_days": 5,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"}, ttl=WEATHER_TTL)
        d = data["daily"]
        days = [{"date": d["time"][i], "max": round(d["temperature_2m_max"][i]),
                 "min": round(d["temperature_2m_min"][i]),
                 "rain": d["precipitation_probability_max"][i] or 0,
                 "sky": WMO.get(d["weather_code"][i], "")} for i in range(len(d["time"]))]
        c = data.get("current")
        if c:
            now = {"temp": round(c["temperature_2m"]), "feels": round(c["apparent_temperature"]),
                   "humidity": round(c["relative_humidity_2m"]), "wind": round(c["wind_speed_10m"]),
                   "sky": WMO.get(c["weather_code"], ""), "is_day": bool(c.get("is_day", 1)), "time": c.get("time")}
        estimated = False
    except Exception:
        base = 32 - int(abs(geo["lat"]) / 3)
        days = [{"date": (date.today() + timedelta(days=i)).isoformat(), "max": base + _hash_int(f"{destination}{i}", 3),
                 "min": base - 9, "rain": 10 + _hash_int(f"r{destination}{i}", 40), "sky": ""} for i in range(5)]
        estimated = True
    payload = {"destination": geo["name"], "days": days, "now": now, "estimated": estimated}
    return {"data": payload, "card": {"type": "weather", "data": payload}}


# ---------------------------------------------------------------- currency
async def convert_currency(amount: float, from_currency: str, to_currency: str) -> dict:
    src, dst = from_currency.upper(), to_currency.upper()
    try:
        data = await _get_json(f"https://open.er-api.com/v6/latest/{src}")
        rate = data["rates"][dst]
        estimated = False
    except Exception:
        if src not in FALLBACK_USD_RATES or dst not in FALLBACK_USD_RATES:
            return {"data": {"error": f"No rate available for {src} to {dst}"}, "card": None}
        rate = FALLBACK_USD_RATES[dst] / FALLBACK_USD_RATES[src]
        estimated = True
    payload = {"amount": amount, "from": src, "to": dst, "rate": round(rate, 4),
               "result": round(amount * rate, 2), "estimated": estimated}
    return {"data": payload, "card": {"type": "currency", "data": payload}}


# ---------------------------------------------------------------- hotels
SAMPLE_HOTEL_NAMES = ["Zostel", "The Backpacker's Nest", "Hotel Sunrise Residency", "Lakeview Inn",
                      "Heritage Courtyard Stay", "Green Leaf Homestay", "City Centre Lodge", "Palm Grove Suites"]
SAMPLE_AREAS = ["Old Town", "Main Market", "Station Road", "Lake Side", "Beach Road", "Hill View", "City Centre", "Riverfront"]
AMENITY_POOL = ["Free Wi-Fi", "Breakfast included", "AC rooms", "Hot water", "Free cancellation",
                "Airport pickup", "Rooftop cafe", "Parking", "Laundry"]


def _sample_hotels(destination: str, max_price: int, count: int = 6) -> list[dict]:
    hotels = []
    for i in range(count):
        seed = f"{destination}{i}"
        price = max(600, int(max_price * (0.35 + 0.13 * i) // 50 * 50))
        hotels.append({
            "name": f"{SAMPLE_HOTEL_NAMES[(_hash_int(seed, 97) + i) % len(SAMPLE_HOTEL_NAMES)]} {destination.title()}",
            "area": SAMPLE_AREAS[(_hash_int(seed, 89) + i) % len(SAMPLE_AREAS)],
            "rating": round(3.6 + (_hash_int(seed, 14) / 10), 1),
            "price_per_night": min(price, max_price),
            "currency": "INR",
            "amenities": [AMENITY_POOL[(_hash_int(seed, 31) + k * 3) % len(AMENITY_POOL)] for k in range(3)],
            "estimated": True,
            # Sample names may not exist, so directions go to the area, not to a made-up hotel.
            "lat": None, "lon": None, "location_verified": False,
            "map_query": f"{SAMPLE_AREAS[(_hash_int(seed, 89) + i) % len(SAMPLE_AREAS)]}, {destination.title()}",
        })
    return sorted(hotels, key=lambda h: h["price_per_night"])


async def search_hotels(destination: str, max_price_per_night: int = 3000, nights: int = 2) -> dict:
    if await geocode(destination) is None:
        return _not_found(destination)
    hotels: list[dict] = []
    provider_key, provider_url = os.getenv("HOTEL_API_KEY"), os.getenv("HOTEL_API_URL")
    geo_key = os.getenv("GEOAPIFY_API_KEY")
    try:
        if provider_key and provider_url:
            raw = await _get_json(provider_url, {"city": destination, "max_price": max_price_per_night},
                                  {"Authorization": f"Bearer {provider_key}"})
            for h in (raw.get("hotels", raw) if isinstance(raw, dict) else raw)[:8]:
                hotels.append({"name": h["name"], "area": h.get("area", destination.title()),
                               "rating": h.get("rating", 4.0), "price_per_night": int(h["price"]),
                               "currency": h.get("currency", "INR"), "amenities": h.get("amenities", [])[:3],
                               "estimated": False, "lat": h.get("lat"), "lon": h.get("lon"),
                               "location_verified": h.get("lat") is not None and h.get("lon") is not None,
                               "map_query": f"{h['name']}, {h.get('area', destination.title())}, {destination.title()}"})
        elif geo_key:
            geo = await geocode(destination)
            raw = await _get_json("https://api.geoapify.com/v2/places", {
                "categories": "accommodation.hotel,accommodation.hostel,accommodation.guest_house",
                "filter": f"circle:{geo['lon']},{geo['lat']},9000", "limit": 8, "apiKey": geo_key})
            for f in raw.get("features", []):
                p = f["properties"]
                if not p.get("name"):
                    continue
                price = 600 + _hash_int(p["name"], max(max_price_per_night - 600, 400)) // 50 * 50
                hotels.append({"name": p["name"], "area": p.get("suburb") or p.get("city") or destination.title(),
                               "rating": round(3.7 + _hash_int(p["name"], 12) / 10, 1), "price_per_night": price,
                               "currency": "INR", "amenities": [AMENITY_POOL[(_hash_int(p["name"], 31) + k * 3) % len(AMENITY_POOL)] for k in range(3)],
                               "estimated": True, "lat": p.get("lat"), "lon": p.get("lon"),
                               "location_verified": p.get("lat") is not None and p.get("lon") is not None,
                               "map_query": f"{p['name']}, {p.get('suburb') or p.get('city') or destination.title()}"})
    except Exception:
        hotels = []
    if not hotels:
        hotels = _sample_hotels(destination, max_price_per_night)
    hotels = sorted((h for h in hotels if h["price_per_night"] <= max_price_per_night * 1.15), key=lambda h: h["price_per_night"]) or hotels
    payload = {"destination": destination.title(), "nights": nights, "hotels": hotels[:6]}
    return {"data": payload, "card": {"type": "hotels", "data": payload}}


# ---------------------------------------------------------------- transport
DEPARTURES = ["05:40", "08:15", "11:30", "14:50", "18:20", "21:45"]

DEST_TRANSPORT_NOTES = {
    "goa": {"train": "Nearest stations: Madgaon (Margao), Thivim, Karmali. Take a taxi or bus onward.",
            "bus": "Kadamba and KSRTC run to Panaji, Margao and Mapusa."},
}

# Bali has no passenger trains. Rail runs on Java, so "train + bus" means going overland via Banyuwangi,
# or using buses and shuttles once on the island. Fares are rough INR estimates.
BALI_REGIONAL = [
    {"mode": "train", "operator": "Kereta Api (Java rail)", "class": "Executive: Surabaya to Banyuwangi",
     "duration": "6h 30m", "price": 1500, "leg": "Overland via Java",
     "note": "Bali has no passenger trains. Ride the Java line to Banyuwangi, then ferry + bus to Denpasar."},
    {"mode": "train", "operator": "Kereta Api (Java rail)", "class": "Executive: Yogyakarta to Banyuwangi",
     "duration": "13h 00m", "price": 2200, "leg": "Overland via Java",
     "note": "Long scenic route. Pair it with the Ketapang ferry and a bus to Denpasar."},
    {"mode": "ferry", "operator": "ASDP ferry", "class": "Ketapang to Gilimanuk",
     "duration": "0h 45m", "price": 50, "leg": "Overland via Java", "note": "Crosses the Bali Strait. Runs around the clock."},
    {"mode": "bus", "operator": "Intercity night bus", "class": "Surabaya to Denpasar (incl. ferry)",
     "duration": "12h 00m", "price": 1800, "leg": "Overland via Java", "note": "Direct sleeper buses cross on the ferry."},
    {"mode": "bus", "operator": "Perama tourist shuttle", "class": "Kuta / Sanur / Ubud transfers",
     "duration": "1h 30m", "price": 500, "leg": "Within Bali", "note": "Fixed-fare shuttles between the main tourist towns."},
    {"mode": "bus", "operator": "Trans Metro Dewata", "class": "City bus, Denpasar network",
     "duration": "Varies", "price": 30, "leg": "Within Bali", "note": "Cheapest local option, limited routes."},
]


def _clock(start: str, hours: float) -> str:
    h, m = map(int, start.split(":"))
    total = (h * 60 + m + int(hours * 60)) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def _duration(hours: float) -> str:
    return f"{int(hours)}h {int(round((hours % 1) * 60)):02d}m"


async def search_transport(origin: str, destination: str, mode: str = "all") -> dict:
    a = await geocode(origin) if origin else None
    b = await geocode(destination)
    if origin and a is None:
        return _not_found(origin)
    if b is None:
        return _not_found(destination)
    dest_key = b["name"].lower()
    if a is None and dest_key != "bali":
        return {"data": {"error": "ORIGIN_REQUIRED"}, "card": None}
    if a is None:  # no origin given: only the in-region options for the destination
        a = {**b, "name": ""}
    air_km = _haversine_km(a, b)
    same_country = bool(a["country"]) and a["country"] == b["country"]
    land_ok = bool(a["name"]) and same_country and dest_key != "bali" and air_km < 3500
    road_km, source = (await road_distance(a, b)) if land_ok else (0, "no road link")
    key = f"{a['name']}{b['name']}".lower()
    notes = DEST_TRANSPORT_NOTES.get(dest_key, {})
    options: list[dict] = []

    def add(m, operator, cls, rate, speed, overhead=0.0, floor=0, dist=0.0, note=""):
        hours = dist / speed + overhead
        dep = DEPARTURES[(_hash_int(f"{key}{operator}{cls}", 97)) % len(DEPARTURES)]
        options.append({"mode": m, "operator": operator, "class": cls, "depart": dep,
                        "arrive": _clock(dep, hours), "duration": _duration(hours),
                        "price": int(max(floor, dist * rate) // 10 * 10), "estimated": True,
                        "leg": "Getting there", "note": note})

    if land_ok:
        if mode in ("all", "train") and road_km > 40:
            n = notes.get("train", "")
            add("train", "Express train", "Sleeper (SL)", 0.55, 55, floor=150, dist=road_km, note=n)
            add("train", "Express train", "AC 3-tier (3A)", 1.35, 55, floor=400, dist=road_km, note=n)
            add("train", "Superfast train", "AC 2-tier (2A)", 1.95, 62, floor=550, dist=road_km, note=n)
        if mode in ("all", "bus"):
            n = notes.get("bus", "")
            add("bus", "State transport", "Non-AC seater", 1.0, 42, floor=80, dist=road_km, note=n)
            add("bus", "Private operator", "AC sleeper", 2.0, 48, floor=300, dist=road_km, note=n)
            add("bus", "Premium operator", "Volvo multi-axle", 2.4, 52, floor=380, dist=road_km, note=n)
    if a["name"] and mode in ("all", "flight") and air_km > 250:
        stop = air_km > 3000
        note = "Usually one stop (Singapore or Kuala Lumpur)." if stop else ""
        extra = 3.0 if stop else 0.0
        add("flight", "Low-cost carrier", "Economy", 4.2, 680, overhead=1.6 + extra, floor=2400, dist=air_km, note=note)
        add("flight", "Full-service carrier", "Economy", 5.6, 700, overhead=1.6 + extra, floor=3200, dist=air_km, note=note)
    if dest_key == "bali":
        for o in BALI_REGIONAL:
            if mode in ("all", o["mode"]):
                options.append({**o, "depart": None, "arrive": None, "estimated": True})

    has_origin = bool(a["name"])
    payload = {"origin": a["name"] or None, "destination": b["name"],
               "distance_km": (road_km or int(air_km)) if has_origin else 0, "air_km": int(round(air_km)) if has_origin else 0,
               "distance_kind": "road" if land_ok else "air",
               "source": source if land_ok else ("great-circle (haversine)" if has_origin else "regional options"),
               "options": options}
    return {"data": payload, "card": {"type": "transport", "data": payload}}


# ---------------------------------------------------------------- budget
STYLE_COSTS = {  # per person per day, INR: stay (per room, shared by 2), food, local travel, activities
    "budget": (1200, 600, 300, 300), "mid": (3200, 1400, 700, 800), "luxury": (9000, 3500, 2000, 2500)}


def budget_math(destination: str, days: int, travellers: int = 1, style: str = "budget", transport_cost: int = 0) -> dict:
    days, travellers = max(1, min(int(days), 60)), max(1, min(int(travellers), 30))
    style = style if style in STYLE_COSTS else "budget"
    stay, food, local, fun = STYLE_COSTS[style]
    factor = DEST_COST_FACTOR.get(destination.strip().lower(), 1.0)
    rooms = math.ceil(travellers / 2)
    items = [
        {"label": "Stay", "amount": int(stay * factor * rooms * max(days - 1, 1))},
        {"label": "Food", "amount": int(food * factor * travellers * days)},
        {"label": "Local travel", "amount": int(local * factor * travellers * days)},
        {"label": "Activities", "amount": int(fun * factor * travellers * days)},
    ]
    if transport_cost:
        items.insert(0, {"label": "Getting there", "amount": int(transport_cost * travellers)})
    subtotal = sum(i["amount"] for i in items)
    items.append({"label": "Buffer (10%)", "amount": int(subtotal * 0.1)})
    total = subtotal + items[-1]["amount"]
    return {"destination": destination.title(), "days": days, "travellers": travellers, "style": style,
            "transport_cost": int(transport_cost), "items": items, "total": total,
            "per_person": total // travellers, "per_day": total // days}


async def plan_budget(destination: str, days: int, travellers: int = 1, style: str = "budget",
                      transport_cost: int = 0) -> dict:
    payload = budget_math(destination, days, travellers, style, transport_cost)
    return {"data": payload, "card": {"type": "budget", "data": payload}}


# ---------------------------------------------------------------- registry
TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "search_hotels", "description": "Find budget-friendly hotels, hostels and guest houses in a destination.",
        "parameters": {"type": "object", "properties": {
            "destination": {"type": "string"},
            "max_price_per_night": {"type": "integer", "description": "INR per night"},
            "nights": {"type": "integer"}}, "required": ["destination"]}}},
    {"type": "function", "function": {
        "name": "search_transport", "description": "Compare trains, buses and flights between two places with estimated fares and timings.",
        "parameters": {"type": "object", "properties": {
            "origin": {"type": "string"}, "destination": {"type": "string"},
            "mode": {"type": "string", "enum": ["all", "train", "bus", "flight"]}}, "required": ["origin", "destination"]}}},
    {"type": "function", "function": {
        "name": "plan_budget", "description": "Build a trip budget breakdown in INR.",
        "parameters": {"type": "object", "properties": {
            "destination": {"type": "string"}, "days": {"type": "integer"}, "travellers": {"type": "integer"},
            "style": {"type": "string", "enum": ["budget", "mid", "luxury"]},
            "transport_cost": {"type": "integer", "description": "Round-trip transport cost per person in INR"}},
            "required": ["destination", "days"]}}},
    {"type": "function", "function": {
        "name": "get_weather", "description": "5-day weather forecast for a destination.",
        "parameters": {"type": "object", "properties": {"destination": {"type": "string"}}, "required": ["destination"]}}},
    {"type": "function", "function": {
        "name": "convert_currency", "description": "Convert an amount between currencies.",
        "parameters": {"type": "object", "properties": {
            "amount": {"type": "number"}, "from_currency": {"type": "string"}, "to_currency": {"type": "string"}},
            "required": ["amount", "from_currency", "to_currency"]}}},
]

TOOL_SCHEMAS.append({"type": "function", "function": {
    "name": "ask_user",
    "description": "Ask the traveller ONE short question with tappable answers. Use when a key detail is missing. "
                   "For origin questions list popular nearby cities. An 'other' option is added automatically.",
    "parameters": {"type": "object", "properties": {
        "field": {"type": "string", "enum": ["origin", "destination", "days", "travellers", "style"]},
        "question": {"type": "string"},
        "options": {"type": "array", "items": {"type": "string"}, "description": "2-7 short answers"}},
        "required": ["field", "question", "options"]}}})

_REGISTRY = {"search_hotels": search_hotels, "search_transport": search_transport, "plan_budget": plan_budget,
             "get_weather": get_weather, "convert_currency": convert_currency}


async def run_tool(name: str, args: dict) -> dict:
    fn = _REGISTRY.get(name)
    if fn is None:
        return {"data": {"error": f"Unknown tool {name}"}, "card": None}
    try:
        return await fn(**args)
    except TypeError as exc:
        return {"data": {"error": f"Bad arguments: {exc}"}, "card": None}
    except Exception as exc:
        return {"data": {"error": f"Tool failed: {exc}"}, "card": None}
