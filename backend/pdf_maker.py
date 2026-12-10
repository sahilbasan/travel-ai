"""Builds a downloadable trip plan PDF from the cards shown in the chat.
Uses only built-in PDF fonts, so the rupee sign is written as "Rs." and non-Latin text is dropped safely."""
from datetime import datetime
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, KeepTogether

FOREST = colors.HexColor("#112214")
MOSS = colors.HexColor("#4A5D4E")
LIME = colors.HexColor("#76FA4E")
CANVAS = colors.HexColor("#F4F9EC")
LINE = colors.HexColor("#DCE8CA")


def _safe(text) -> str:
    """Built-in PDF fonts only cover Latin-1. Replace the rest so nothing renders as a black box."""
    text = str(text if text is not None else "")
    text = text.replace("\u20b9", "Rs. ").replace("\u2192", "to").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = "".join(ch if ord(ch) < 256 else "?" for ch in text)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inr(n) -> str:
    try:
        return "Rs. " + f"{int(n):,}"
    except (TypeError, ValueError):
        return "Rs. 0"


STYLES = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=26, leading=30, textColor=FOREST),
    "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=10, leading=14, textColor=MOSS),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=FOREST, spaceBefore=14, spaceAfter=6, keepWithNext=1),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, textColor=FOREST, alignment=TA_LEFT),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=11, textColor=MOSS),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=9, leading=12, textColor=FOREST),
    "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=FOREST),
}


def _table(rows, widths, header=True, right_cols=()):
    data = [[Paragraph(_safe(c), STYLES["cellb" if (header and r == 0) else "cell"]) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), CANVAS))
    t.setStyle(TableStyle(style))
    return t


def _latest(cards, kind):
    for c in reversed(cards):
        if isinstance(c, dict) and c.get("type") == kind and isinstance(c.get("data"), dict):
            return c["data"]
    return None


def packing_list(weather):
    items = ["Government photo ID and printed/digital tickets", "Phone, charger and power bank", "Cash and a debit/credit card",
             "Basic medicines and sanitiser", "Reusable water bottle"]
    if weather and weather.get("days"):
        days = weather["days"]
        peak_rain = max(d.get("rain", 0) for d in days)
        hi, lo = max(d["max"] for d in days), min(d["min"] for d in days)
        if peak_rain >= 40:
            items.append(f"Umbrella or rain jacket (rain chance up to {peak_rain}%)")
        if hi >= 32:
            items.append(f"Sunscreen, cap and light cotton clothes (highs up to {hi} C)")
        if lo <= 12:
            items.append(f"Warm layers and a jacket (lows down to {lo} C)")
    return items


def build_plan_pdf(title: str, cards: list, summary: str = "") -> bytes:
    budget, weather = _latest(cards, "budget"), _latest(cards, "weather")
    transport, hotels = _latest(cards, "transport"), _latest(cards, "hotels")
    dest = (budget or weather or hotels or transport or {}).get("destination") or (transport or {}).get("destination") or title

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Nomad trip plan - {dest}", author="Nomad")
    W = A4[0] - 36 * mm
    story = []

    # Header band
    band = Table([[Paragraph("NOMAD", ParagraphStyle("b", fontName="Helvetica-Bold", fontSize=11, textColor=LIME)),
                   Paragraph(_safe(datetime.now().strftime("Generated %d %b %Y")),
                             ParagraphStyle("d", fontName="Helvetica", fontSize=9, textColor=colors.white, alignment=2))]],
                 colWidths=[W * 0.5, W * 0.5])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), FOREST), ("TOPPADDING", (0, 0), (-1, -1), 9),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 9), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10)]))
    story += [band, Spacer(1, 14), Paragraph(_safe(f"Trip plan: {dest}"), STYLES["title"])]
    meta = []
    if budget:
        who = "traveller" if budget["travellers"] == 1 else "travellers"
        meta.append(f"{budget['days']} days  |  {budget['travellers']} {who}  |  {budget['style'].title()} style")
    if transport:
        if transport.get("origin"):
            meta.append(f"From {transport['origin']}  |  {transport['distance_km']} km ({transport.get('distance_kind', 'road')})")
    story.append(Paragraph(_safe("   |   ".join(meta) or "Your trip summary"), STYLES["sub"]))

    if budget:
        story.append(Paragraph("Budget", STYLES["h2"]))
        rows = [["Item", "Amount"]] + [[i["label"], inr(i["amount"])] for i in budget["items"]]
        rows.append(["Total", inr(budget["total"])])
        t = _table(rows, [W * 0.65, W * 0.35])
        t.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("BACKGROUND", (0, -1), (-1, -1), LIME),
                               ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")]))
        story += [t, Spacer(1, 4),
                  Paragraph(_safe(f"About {inr(budget['per_person'])} per person, {inr(budget.get('per_day', 0))} per day."), STYLES["small"])]

    if transport and transport.get("options"):
        head = f"Getting there: {transport['origin']} to {transport['destination']}" if transport.get("origin") else f"Getting around {transport['destination']}"
        story.append(Paragraph(_safe(head), STYLES["h2"]))
        rows = [["Mode", "Operator / class", "Time", "Fare"]]
        for o in sorted(transport["options"], key=lambda o: (o["mode"], o["price"]))[:14]:
            when = f"{o['depart']} - {o['arrive']} ({o['duration']})" if o.get("depart") else o.get("duration", "")
            rows.append([o["mode"].title(), f"{o['operator']} - {o['class']}", when, inr(o["price"])])
        t = _table(rows, [W * 0.13, W * 0.42, W * 0.30, W * 0.15])
        t.setStyle(TableStyle([("ALIGN", (3, 0), (3, -1), "RIGHT")]))
        story += [t, Paragraph("Fares are typical per-person estimates. Confirm with the operator before booking.", STYLES["small"])]
        extra = {o["note"] for o in transport["options"] if o.get("note")}
        for n in sorted(extra)[:4]:
            story.append(Paragraph(_safe("Note: " + n), STYLES["small"]))

    if hotels and hotels.get("hotels"):
        story.append(Paragraph(_safe(f"Stays in {hotels['destination']}"), STYLES["h2"]))
        rows = [["Name", "Area", "Rating", "Per night"]] + [
            [h["name"], h["area"], str(h["rating"]), inr(h["price_per_night"])] for h in hotels["hotels"]]
        t = _table(rows, [W * 0.42, W * 0.25, W * 0.12, W * 0.21])
        t.setStyle(TableStyle([("ALIGN", (3, 0), (3, -1), "RIGHT")]))
        story += [t, Paragraph("Prices are estimates and change with season and demand.", STYLES["small"])]

    if weather and weather.get("days"):
        story.append(Paragraph(_safe(f"Weather in {weather['destination']}"), STYLES["h2"]))
        if weather.get("now"):
            n = weather["now"]
            story.append(Paragraph(_safe(f"Now: {n['temp']} C (feels {n['feels']} C), {n.get('sky', '')}, humidity {n['humidity']}%, wind {n['wind']} km/h"), STYLES["body"]))
            story.append(Spacer(1, 4))
        rows = [["Date", "Sky", "High", "Low", "Rain chance"]] + [
            [d["date"], d.get("sky", ""), f"{d['max']} C", f"{d['min']} C", f"{d['rain']}%"] for d in weather["days"]]
        story.append(_table(rows, [W * 0.22, W * 0.30, W * 0.14, W * 0.14, W * 0.20]))
        story.append(Paragraph("Forecast estimated offline." if weather.get("estimated") else "Live forecast from Open-Meteo at the time of download.", STYLES["small"]))

    story.append(KeepTogether([Paragraph("Packing checklist", STYLES["h2"])] +
                              [Paragraph(_safe("[  ]  " + i), STYLES["body"]) for i in packing_list(weather)]))
    if summary:
        story += [Paragraph("Notes", STYLES["h2"]), Paragraph(_safe(summary), STYLES["body"])]

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MOSS)
        canvas.drawString(18 * mm, 10 * mm, "Made with Nomad. Estimates only, confirm prices before booking.")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
