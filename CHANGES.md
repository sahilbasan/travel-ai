# What changed

## Fixed: wrong distances (Belgaum to Goa = 4567 km)
Unknown cities used to fall back to a point in the middle of India. Now:
- `backend/places.py` has about 100 cities with aliases (Belgaum/Belagavi, Bengaluru/Bangalore, Goa/Panaji, Bali/Ubud...).
- Unknown names go to the live geocoder; if that also fails, Nomad says "location not found" instead of guessing.
- Road distance: live routing (OSRM) first, then a table of known routes, then straight-line x road factor.
- No train/bus is shown between countries or across the sea (Mumbai to Bali = flights only).

## New
- Robot voice: short labelled lines (ROUTE, DISTANCE, COST, NEXT) in `backend/main.py` and the LLM system prompt.
- Questions: say "Goa" and Nomad asks departure city (popular cities + Other city), days, travellers, style. "Just plan it" skips.
- Bali: flights, Java trains (to Banyuwangi), ferry, intercity bus, and on-island buses/shuttles. Bali has no passenger trains, and the app says so.
- Live weather: current temperature, feels-like, humidity, wind, sky, plus 5 days. Cached 10 minutes, not 24 hours.
- Budget calculator: sidebar page, plus "Adjust budget" inside any budget card.
- PDF trip plan: "Download trip plan (PDF)" under any plan (backend: `pdf_maker.py`, `POST /api/plan-pdf`).
- Voice: mic button (speak a request) and voice mode (replies read aloud, then it listens again). Uses the browser, no key needed. Chrome, Edge or Safari.

## Run
    cd backend && pip install -r requirements.txt && uvicorn main:app --reload
    cd frontend && npm install && npm run dev

## Notes
- Fares, hotel prices and Bali ferry/train/bus fares are estimates (marked in the UI). Only weather, distances (when routing is reachable) and currency are live.
- Hotel names are sample data until you add HOTEL_API_KEY or GEOAPIFY_API_KEY.
