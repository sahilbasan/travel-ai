"""Nomad API: JWT-verified trip sync, the /api/chat agentic loop, budget calculator and PDF plan export."""
import asyncio
import json
import os
import re
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

import database  # noqa: E402
import pdf_maker  # noqa: E402
import places  # noqa: E402
import tools  # noqa: E402

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None
MAX_TOOL_ROUNDS = 5

llm = None
if LLM_API_KEY:
    from openai import AsyncOpenAI

    llm = AsyncOpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)

SYSTEM_PROMPT = (
    "You are NOMAD, a trip-planning machine for budget travellers, mostly in India. "
    "Speak like a precise machine, not a chatty human: short labelled lines such as 'ROUTE:', 'DISTANCE:', 'COST:', 'NEXT:'. "
    "No small talk, no filler, no exclamation marks. Every number must come from a tool result: never guess distances, "
    "fares, prices or weather. Distances are computed by tools from coordinates, so quote them exactly. "
    "If a tool returns PLACE_NOT_FOUND, say so in one line and ask for a nearby bigger city. "
    "All prices are in INR unless asked otherwise. Say 'estimate' when a tool marks a value as estimated. "
    "Rich cards for tool results are shown automatically, so do not repeat tables or full lists. "
    "Gather missing details ONE question at a time with the ask_user tool (origin first, then days, travellers, style), "
    "offering tappable options; for an origin list popular nearby cities. If the destination is Bali, also cover "
    "train and bus options (rail only on Java; buses and shuttles on the island). End with one NEXT: line."
)

app = FastAPI(title="Nomad API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


class TripPayload(BaseModel):
    id: str
    title: str = "New trip"
    messages: list = []
    updated_at: Optional[str] = None


class PlanPdfRequest(BaseModel):
    title: str = "Trip plan"
    cards: list = []
    summary: str = ""


async def optional_user(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return await database.verify_token(authorization[7:].strip())


async def required_user(user: Optional[dict] = Depends(optional_user)) -> dict:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to sync trips.")
    return user


# ------------------------------------------------------------------ offline planner (machine voice)
STYLE_LABEL = {"budget": "budget", "mid": "mid-range", "luxury": "luxury"}

EXAMPLES = (
    "- Plan 3 days in Goa from Belgaum for 4 friends under ₹20,000\n"
    "- Cheapest way from Mysuru to Munnar\n"
    "- Bali (I will ask the basics and show train and bus options)\n"
    "- Weather in Manali\n"
    "- Convert 100 USD to INR"
)
INTRO = ("**NOMAD ONLINE.** Modules: route and distance calculator, stays, live weather, budget calculator, "
         "PDF plan export, voice in and out.")

RE_GREETING = re.compile(r"^\s*(hi+|hello+|hey+|hola|namaste|yo|good (morning|afternoon|evening))\b")
RE_THANKS = re.compile(r"\b(thanks|thank you|thx|ty)\b")
RE_HELP = re.compile(r"\b(help|what can you do|how does this work|who are you|what are you)\b")
RE_WEATHER = re.compile(r"\b(weather|temperature|forecast|rain|climate)\b")
RE_TRANSPORT = re.compile(r"\b(trains?|bus|buses|flights?|fly|route|reach|how to get|cheapest way|tickets?|distance|how far)\b")
RE_HOTEL = re.compile(r"\b(hotels?|hostels?|stays?|accommodation|rooms?|lodges?|homestays?)\b")
RE_SUGGEST = re.compile(r"\b(suggest|recommend|ideas?|where should|where to go|best places?|places to visit|getaway|honeymoon)\b")
RE_PLAN = re.compile(r"\b(plan|trip|itinerary|tour|visit|holiday|vacation|days?|nights?|budget|cost|how much|expense)\b")
RE_CURRENCY = re.compile(r"(\d[\d,]*\.?\d*)\s*([a-z]{3})\s*(?:to|in|into)\s*([a-z]{3})\b")
RE_SKIP = re.compile(r"\b(just plan it|plan it|skip|use defaults)\b")
# single words / short phrases that are answers or chatter, never place names
RE_NONPLACE = re.compile(
    r"^(hi+|hello+|hey+|hola|namaste|yo|ok(ay)?|yes|no|yep|nope|cool|fine|hmm|sure|nice|great|lol|bye|thanks?|thank you|thx|ty|"
    r"help|solo|alone|couple|more|less|cheaper|start|menu|budget|luxury|mid-?range|stop|cancel|continue|next|go|done|good|bad|"
    r"what|why|how|who|weather|hotels?|trains?|buses|flights?)$")
FIELDS = ("days", "travellers", "style", "origin", "destination", "amount", "mode", "skip")
ANSWER_FIELDS = ("origin", "days", "travellers", "style", "amount", "skip")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" .,!?").title()


def find_places(lower: str) -> list:
    hits = []
    for key in sorted(places.KNOWN_PLACES, key=len, reverse=True):
        for m in re.finditer(rf"\b{re.escape(key)}\b", lower):
            hits.append((m.start(), m.end(), places.KNOWN_PLACES[key][2]))
    hits.sort()
    found, last_end = [], -1
    for start, end, name in hits:
        if start >= last_end and name not in found:
            found.append(name)
            last_end = end
    return found


def parse_request(text: str) -> dict:
    lower = text.lower()
    out = {k: None for k in FIELDS}
    place_hits = find_places(lower)
    stops = r" for| in| with| under| by| on| this| next| and|,|\.|\?|$"
    end = rf"(?:{stops})"
    if m := re.search(rf"from ([a-z ]+?) to ([a-z ]+?){end}", lower):
        out["origin"], out["destination"] = _clean(m.group(1)), _clean(m.group(2))
    else:
        if o := re.search(rf"from ([a-z ]+?)(?: to|{stops})", lower):
            out["origin"] = _clean(o.group(1))
        if place_hits:
            out["destination"] = next((p for p in place_hits if p != out["origin"]), None)
        elif d := re.search(rf"(?:trip to|going to|go to|travel to|reach|visit|explore|weather in|hotels? in|stays? in|days? in|nights? in|(?:train|bus|flight|fly) to) ([a-z ]+?)(?: from|{stops})", lower):
            if len(d.group(1).split()) <= 3:
                out["destination"] = _clean(d.group(1))
    if out["origin"] and out["destination"] == out["origin"]:
        out["destination"] = None
    if m := re.search(r"(\d+)\s*-?\s*(?:day|night|d\b)", lower):
        out["days"] = max(1, min(int(m.group(1)), 30))
    if m := re.search(r"(\d+)\s*(?:people|persons|travellers|travelers|friends|adults|pax|of us)", lower):
        out["travellers"] = max(1, min(int(m.group(1)), 12))
    elif re.search(r"\b(couple|honeymoon)\b", lower):
        out["travellers"] = 2
    elif re.search(r"\b(solo|alone)\b", lower):
        out["travellers"] = 1
    for m in re.finditer(r"(?:₹|rs\.?|inr|under|below|within|budget of|budget)\s*(?:of\s*)?₹?\s*([\d,]+)\s*(k)?", lower):
        amount = int((m.group(1).replace(",", "") or "0")) * (1000 if m.group(2) else 1)
        if amount >= 500:
            out["amount"] = amount
            break
    if "luxury" in lower:
        out["style"] = "luxury"
    elif re.search(r"mid-?range", lower):
        out["style"] = "mid"
    elif re.search(r"\b(budget (style|trip|stay)|cheap|backpack\w*)\b", lower):
        out["style"] = "budget"
    for mode in ("train", "bus", "flight"):
        if mode in lower or (mode == "flight" and "fly" in lower):
            out["mode"] = mode
    if RE_SKIP.search(lower):
        out["skip"] = True
    # An unknown 1-3 word message such as "coorg trip" is treated as a destination to be looked up,
    # never as a reason to guess coordinates.
    if (not out["destination"] and not any(out[k] for k in ANSWER_FIELDS) and not RE_NONPLACE.match(lower.strip())
            and not RE_CURRENCY.search(lower) and re.fullmatch(r"[a-z ]{3,30}", lower.strip())
            and len(lower.split()) <= 3 and not any(r.search(lower) for r in (RE_WEATHER, RE_HELP, RE_THANKS, RE_GREETING))):
        out["destination"] = _clean(lower)
    return out


def merged_request(messages: list) -> dict:
    merged = {k: None for k in FIELDS}
    for msg in messages:
        if msg.role != "user":
            continue
        parsed = parse_request(msg.content)
        if parsed["destination"] and parsed["destination"] != merged["destination"]:
            for k in ANSWER_FIELDS:  # a different destination starts a new trip
                if parsed[k] is None:
                    merged[k] = None
        for key, value in parsed.items():
            if value is not None:
                merged[key] = value
    return merged


def effective_intent(messages: list) -> str:
    """Which question is the user answering? Walk back over pure answers such as 'From Pune'."""
    for msg in reversed([m for m in messages if m.role == "user"]):
        lower = msg.content.lower()
        for name, rx in (("weather", RE_WEATHER), ("transport", RE_TRANSPORT), ("hotel", RE_HOTEL)):
            if rx.search(lower):
                return name
        parsed = parse_request(msg.content)
        if parsed["destination"] or not any(parsed[k] for k in ANSWER_FIELDS):
            return "plan"
    return "plan"


def finalize(req: dict, hotel_mode: bool = False) -> dict:
    days, travellers = req["days"] or 3, req["travellers"] or 1
    style, per_night = req["style"] or "budget", None
    if req["amount"]:
        if hotel_mode:
            per_night = req["amount"]
        else:
            per_day = req["amount"] / (days * travellers)
            style = req["style"] or ("budget" if per_day < 3000 else "mid" if per_day < 8000 else "luxury")
            per_night = int(min(max(per_day * 0.45 * min(travellers, 2), 700), 12000))
    per_night = per_night or {"budget": 1500, "mid": 4000, "luxury": 10000}[style]
    return {"days": days, "travellers": travellers, "style": style, "per_night": per_night}


def _cards(results: list) -> list:
    return [r["card"] for r in results if r.get("card")]


# ---- tappable questions
def _opt(label: str, send: Optional[str] = None) -> dict:
    return {"label": label, "send": send or label}


def make_ask(field: str, question: str, options: list, dest: str = "") -> dict:
    other = {
        "origin": {"label": "Other city", "prefill": "From ", "placeholder": "Type your city"},
        "destination": {"label": "Other place", "prefill": "Trip to ", "placeholder": "Type a destination"},
        "days": {"label": "Other", "prefill": "", "placeholder": "e.g. 10 days"},
        "travellers": {"label": "Other", "prefill": "", "placeholder": "e.g. 6 people"},
        "style": {"label": "Other", "prefill": "", "placeholder": "e.g. under 30000"},
    }[field]
    return {"field": field, "question": question, "options": options, "other": other, "skip": field != "destination"}


def ask_origin(dest: str, prefix: str = "") -> dict:
    pops = places.POPULAR_ORIGINS.get(dest.lower(), places.POPULAR_ORIGINS["default"])
    pops = [p for p in pops if p.lower() != dest.lower()][:6]
    return make_ask("origin", f"{prefix}INPUT 1/4: Departure city for {dest}?", [_opt(p, f"From {p}") for p in pops])


def ask_destination(prefix: str = "") -> dict:
    return make_ask("destination", f"{prefix}INPUT: Destination?", [_opt(p, f"Trip to {p}") for p in places.POPULAR_DESTINATIONS])


def next_question(req: dict, dest: str) -> Optional[dict]:
    if req["skip"]:
        return None
    if not req["origin"]:
        return ask_origin(dest)
    if not req["days"]:
        return make_ask("days", "INPUT 2/4: Trip length?", [_opt(f"{n} days") for n in (2, 3, 4, 5, 7)])
    if not req["travellers"]:
        return make_ask("travellers", "INPUT 3/4: Number of travellers?",
                        [_opt("Solo"), _opt("2 people"), _opt("3 people"), _opt("4 people"), _opt("6 people")])
    if not req["style"] and not req["amount"]:
        return make_ask("style", "INPUT 4/4: Travel style?",
                        [_opt("Budget style"), _opt("Mid-range style"), _opt("Luxury style")])
    return None


def ask_from_llm(args: dict) -> dict:
    field = args.get("field") if args.get("field") in ("origin", "destination", "days", "travellers", "style") else "origin"
    fmt = {
        "origin": lambda x: f"From {x}", "destination": lambda x: f"Trip to {x}",
        "days": lambda x: x if "day" in x.lower() else f"{x} days",
        "travellers": lambda x: x if re.search(r"people|solo|alone|couple", x, re.I) else f"{x} people",
        "style": lambda x: x if "style" in x.lower() else f"{x} style",
    }[field]
    options = [_opt(str(o), fmt(str(o))) for o in (args.get("options") or [])[:7]]
    return make_ask(field, str(args.get("question") or "Input required."), options)


def _not_found_reply(place: str, as_origin: bool = False) -> tuple:
    ask = ask_origin("your trip") if as_origin else ask_destination()
    return (f"**ERROR:** location '{place}' not found. Check the spelling or enter a bigger nearby city.", [], ask)


# ---- reply composers
def _cheapest_by_mode(options: list) -> list:
    best = {}
    for o in sorted(options, key=lambda o: o["price"]):
        best.setdefault(o["mode"], o)
    return list(best.values())


def transport_lines(data: dict) -> list:
    lines = []
    if data.get("origin"):
        kind = "road" if data["distance_kind"] == "road" else "air (no road link)"
        lines.append(f"**ROUTE:** {data['origin']} → {data['destination']}")
        lines.append(f"**DISTANCE:** {data['distance_km']} km {kind} · computed by {data['source']}"
                     + (f" · straight line {data['air_km']} km" if data["distance_kind"] == "road" else ""))
    else:
        lines.append(f"**REGION:** getting around {data['destination']}")
    for o in _cheapest_by_mode(data["options"]):
        lines.append(f"**{o['mode'].upper()}:** {o['operator']}, {o['class']} · ₹{o['price']:,} · {o['duration']}")
    if data["destination"] == "Bali":
        lines.append("**NOTE:** Bali has no passenger trains. Rail runs on Java; use buses and shuttles on the island.")
    return lines


def weather_line(data: dict) -> str:
    days, now = data["days"], data.get("now")
    peak = max(d["rain"] for d in days)
    live = f"NOW {now['temp']}°C (feels {now['feels']}°C), {now['sky'].lower()}, humidity {now['humidity']}%, wind {now['wind']} km/h · " if now else ""
    return f"**WEATHER {data['destination'].upper()}:** {live}5-day high {max(d['max'] for d in days)}°C, peak rain chance {peak}%" + (" · estimate" if data["estimated"] else " · live")


async def offline_plan(messages: list) -> tuple:
    """Returns (reply, cards, ask)."""
    last = next((m.content for m in reversed(messages) if m.role == "user"), "")
    lower = last.lower().strip()
    words = len(lower.split())
    places_here = find_places(lower)
    req = merged_request(messages)
    dest, origin = req["destination"], req["origin"]
    last_parsed = parse_request(last)
    answering = any(last_parsed[k] for k in ANSWER_FIELDS)
    intent = effective_intent(messages)

    if m := RE_CURRENCY.search(lower):
        src, dst = m.group(2).upper(), m.group(3).upper()
        if src in tools.FALLBACK_USD_RATES and dst in tools.FALLBACK_USD_RATES:
            res = await tools.convert_currency(float(m.group(1).replace(",", "")), src, dst)
            d = res["data"]
            fmt = lambda v: f"{v:,.2f}".rstrip("0").rstrip(".")
            return f"**CONVERT:** {fmt(d['amount'])} {src} = {fmt(d['result'])} {dst} · rate 1 {src} = {d['rate']} {dst}" + (" · estimate" if d["estimated"] else " · live"), _cards([res]), None

    if RE_GREETING.search(lower) and words <= 4 and not places_here:
        return f"{INTRO}\nInput a destination to begin, or try:\n{EXAMPLES}", [], ask_destination()
    if RE_THANKS.search(lower) and words <= 6:
        return "**ACKNOWLEDGED.** Ready for the next query. Adjust this trip (days, people, budget) or input a new destination.", [], None
    if RE_HELP.search(lower) and not places_here:
        return f"{INTRO}\nTry:\n{EXAMPLES}", [], ask_destination()

    if intent == "weather":
        if not dest:
            return "**INPUT REQUIRED:** location for the weather check.", [], make_ask("destination", "INPUT: Which place?", [_opt(p, f"Weather in {p}") for p in places.POPULAR_DESTINATIONS])
        res = await tools.get_weather(dest)
        if res.get("not_found"):
            return _not_found_reply(dest)
        return weather_line(res["data"]), _cards([res]), None

    if intent == "transport":
        if not dest:
            return "**INPUT REQUIRED:** destination for the route calculation.", [], ask_destination()
        if not origin and dest.lower() != "bali":
            return f"**INPUT REQUIRED:** departure city for {dest}.", [], ask_origin(dest)
        res = await tools.search_transport(origin or "", dest, req["mode"] or "all")
        if res.get("not_found"):
            return _not_found_reply(res["not_found"], as_origin=res["not_found"] == origin)
        data = res["data"]
        if not data["options"]:
            return f"**RESULT:** no {req['mode'] or 'transport'} options between {origin} and {dest}.", [], None
        reply = "\n".join(transport_lines(data) + ["**NOTE:** Fares are estimates. Verify before booking."])
        return reply, _cards([res]), None

    if intent == "hotel":
        if not dest:
            return "**INPUT REQUIRED:** place for stays.", [], ask_destination()
        f = finalize(req, hotel_mode=True)
        res = await tools.search_hotels(dest, f["per_night"], req["days"] or 2)
        if res.get("not_found"):
            return _not_found_reply(dest)
        hotels = res["data"]["hotels"]
        return (f"**STAYS {res['data']['destination'].upper()}:** {len(hotels)} options from ₹{hotels[0]['price_per_night']:,} per night · estimates.\n"
                "**NEXT:** say \"plan 3 days\" for a full budget."), _cards([res]), None

    if RE_SUGGEST.search(lower) and not places_here:
        return ("**SUGGESTIONS BY SEASON:**\n- Goa: beaches, Nov to Feb\n- Jaipur: forts and food, Oct to Mar\n- Munnar or Ooty: cool hills\n"
                "- Alleppey: backwaters\n- Ladakh: mountains, Jun to Sep\n- Bali: beaches and culture, Apr to Oct\n"
                "**NEXT:** pick one and I will ask the basics."), [], ask_destination()

    if dest and (RE_PLAN.search(lower) or places_here or answering or last_parsed["destination"] or last_parsed["skip"]):
        if await tools.geocode(dest) is None:
            return _not_found_reply(dest)
        if origin and await tools.geocode(origin) is None:
            return _not_found_reply(origin, as_origin=True)
        question = next_question(req, dest)
        if question:
            known = [f"{k}: {v}" for k, v in (("from", origin), ("days", req["days"]), ("people", req["travellers"])) if v]
            head = f"**DESTINATION:** {dest}" + (f" · {' · '.join(known)}" if known else "")
            return head, [], question

        f = finalize(req)
        results = [await tools.get_weather(dest), await tools.search_hotels(dest, f["per_night"], max(f["days"] - 1, 1))]
        transport_cost, t = 0, None
        if origin or dest.lower() == "bali":
            t = await tools.search_transport(origin or "", dest)
            if t.get("card"):
                results.append(t)
                if origin:
                    prices = sorted(o["price"] for o in t["data"]["options"] if o.get("leg") == "Getting there")
                    transport_cost = prices[0] * 2 if prices else 0
        budget = await tools.plan_budget(dest, f["days"], f["travellers"], f["style"], transport_cost)
        results.append(budget)
        b, hotel = budget["data"], results[1]["data"]["hotels"][0]
        lines = [f"**TRIP:** {(origin + ' → ') if origin else ''}{b['destination']} · {f['days']} days · {f['travellers']} {'person' if f['travellers'] == 1 else 'people'} · {STYLE_LABEL[f['style']]}"]
        if t and t.get("card"):
            lines += transport_lines(t["data"])[1:2] if origin else transport_lines(t["data"])[:1]
        lines.append(f"**COST:** ₹{b['total']:,} total · ₹{b['per_person']:,} per person · ₹{b['per_day']:,} per day")
        if req["amount"] and b["total"] > req["amount"]:
            lines.append(f"**CHECK:** estimate is ₹{b['total'] - req['amount']:,} over your ₹{req['amount']:,} limit. Reduce days or people, or pick a closer place.")
        lines.append(f"**STAY (lowest):** {hotel['name']} · ₹{hotel['price_per_night']:,} per night")
        if results[0].get("card"):
            lines.append(weather_line(results[0]["data"]))
        if t and t.get("card"):
            opts = t["data"]["options"]
            cheapest = lambda sel: min((o for o in opts if sel(o)), key=lambda o: o["price"], default=None)
            if b["destination"] == "Bali":
                picks = [("FLIGHT", cheapest(lambda o: o["mode"] == "flight")),
                         ("TRAIN (JAVA, OVERLAND)", cheapest(lambda o: o["mode"] == "train")),
                         ("BUS (ON BALI)", cheapest(lambda o: o["mode"] == "bus" and o.get("leg") == "Within Bali")),
                         ("BUS (JAVA TO BALI)", cheapest(lambda o: o["mode"] == "bus" and o.get("leg") == "Overland via Java"))]
                for label, o in picks:
                    if o:
                        lines.append(f"**{label}:** {o['operator']}, {o['class']} · ₹{o['price']:,} · {o['duration']}")
                lines.append("**NOTE:** Bali has no passenger trains. Rail runs on Java, then ferry and bus to the island.")
            else:
                g = cheapest(lambda o: o["mode"] in ("train", "bus"))
                if g:
                    lines.append(f"**CHEAPEST GROUND:** {g['mode']}, {g['operator']} · ₹{g['price']:,} · {g['duration']}")
        lines.append("**NOTE:** Values marked estimate are not live prices. Verify before booking.")
        lines.append("**NEXT:** say \"make it 5 days\", \"for 4 people\" or \"under ₹15,000\" to recalculate, or download the PDF plan.")
        return "\n".join(lines), _cards(results), None

    if RE_PLAN.search(lower) or answering:
        return "**INPUT REQUIRED:** destination.", [], ask_destination()
    return "**NO LOCATION DETECTED.** Input a place name. Examples:\n" + EXAMPLES, [], ask_destination()


# ------------------------------------------------------------------ agentic loop
async def agent_loop(messages: list[ChatMessage]) -> tuple:
    convo: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    convo += [{"role": m.role, "content": m.content} for m in messages[-20:] if m.role in ("user", "assistant")]
    cards: list = []
    for _ in range(MAX_TOOL_ROUNDS):
        resp = await llm.chat.completions.create(
            model=LLM_MODEL, messages=convo, tools=tools.TOOL_SCHEMAS, tool_choice="auto", temperature=0.2)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return msg.content or "", cards, None
        convo.append({"role": "assistant", "content": msg.content or "",
                      "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
        ask = None
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if call.function.name == "ask_user":
                ask = ask_from_llm(args)
                convo.append({"role": "tool", "tool_call_id": call.id, "content": "Question shown to the user."})
                continue
            result = await tools.run_tool(call.function.name, args)
            if result.get("card"):
                cards.append(result["card"])
            convo.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result["data"])[:6000]})
        if ask:
            return (msg.content or ask["question"]), cards, ask
    final = await llm.chat.completions.create(model=LLM_MODEL, messages=convo, temperature=0.2)
    return final.choices[0].message.content or "", cards, None


@app.get("/api/health")
async def health():
    return {"ok": True, "llm": bool(llm), "supabase": database.get_supabase() is not None,
            "features": ["budget", "pdf", "weather_live", "voice_client"]}


@app.post("/api/chat")
async def chat(req: ChatRequest, user: Optional[dict] = Depends(optional_user)):
    if not req.messages or req.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="The last message must come from the user.")
    if llm is not None:
        try:
            reply, cards, ask = await agent_loop(req.messages)
            return {"reply": reply, "cards": cards, "ask": ask, "mode": "llm"}
        except Exception as exc:
            print(f"[nomad] LLM call failed, using the offline planner: {exc}")
    reply, cards, ask = await offline_plan(req.messages)
    return {"reply": reply, "cards": cards, "ask": ask, "mode": "offline"}


@app.get("/api/budget")
async def budget(destination: str = Query("goa", max_length=60), days: int = Query(3, ge=1, le=60),
                 travellers: int = Query(1, ge=1, le=30), style: str = Query("budget"),
                 transport_cost: int = Query(0, ge=0, le=500000)):
    """Budget calculator used by the interactive sliders."""
    return tools.budget_math(destination, days, travellers, style, transport_cost)


@app.post("/api/plan-pdf")
async def plan_pdf(req: PlanPdfRequest):
    kinds = {"budget", "transport", "hotels", "weather"}
    cards = [c for c in req.cards if isinstance(c, dict) and c.get("type") in kinds]
    if not cards:
        raise HTTPException(status_code=400, detail="Plan a trip first, then export it.")
    pdf = await asyncio.to_thread(pdf_maker.build_plan_pdf, req.title[:80], cards, req.summary[:1500])
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="nomad-trip-plan.pdf"'})


@app.get("/api/trips")
async def get_trips(user: dict = Depends(required_user)):
    return {"trips": await database.list_trips(user["id"])}


@app.put("/api/trips/{trip_id}")
async def put_trip(trip_id: str, trip: TripPayload, user: dict = Depends(required_user)):
    trip.id = trip_id
    saved = await database.upsert_trip(user["id"], trip.model_dump())
    return {"saved": saved}


@app.delete("/api/trips/{trip_id}")
async def remove_trip(trip_id: str, user: dict = Depends(required_user)):
    return {"deleted": await database.delete_trip(user["id"], trip_id)}
