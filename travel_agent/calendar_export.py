"""Trip ko Google Calendar mein daalna, bina login ke.

Do tareeke:
1. "Add to Google Calendar" link: ek click mein ek event (flight, hotel, ya ek din ka plan)
2. .ics file: poora trip ek file mein; Google Calendar > Settings > Import se ek saath add

Flight ke time "floating" rakhe hain (bina timezone ke), yaani calendar unhe user ke apne
timezone mein dikhata hai. India ke andar ke trips ke liye yeh sahi hai.
"""
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

GOOGLE_CALENDAR_URL = "https://calendar.google.com/calendar/render"
MAX_LINK_DETAILS = 900       # link bahut lamba ho to browser/Google use kaat dete hain


# ---------------------------------------------------------------- itinerary ko din mein todna
def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Markdown itinerary -> (intro, [(heading, body), ...]). '---' separator lines hata deta hai."""
    parts = re.split(r"(?m)^#{2,4}\s+(.+)$", text or "")
    intro = parts[0].strip()
    sections = [(parts[i].strip(), re.sub(r"(?m)^-{3,}\s*$", "", parts[i + 1]).strip())
                for i in range(1, len(parts) - 1, 2)]
    return intro, sections


def day_number(heading: str):
    """'Day 2 (16 Jan) - Culture' -> 2. Day wali heading na ho to None."""
    m = re.match(r"\s*day\s*(\d+)", heading, re.IGNORECASE)
    return int(m.group(1)) if m else None


def plain(markdown: str) -> str:
    """Calendar description ke liye Markdown ke ** aur # hatao."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", markdown or "")
    text = re.sub(r"(?m)^#+\s*", "", text)
    return text.strip()


# ---------------------------------------------------------------- events
def trip_events(prefs: dict, selection: dict, itinerary: str) -> list[dict]:
    """Trip ke saare calendar events.
    Event: {"id", "title", "start", "end", "all_day", "details", "location"}
    all_day=True ho to start/end `date` hain (end exclusive), warna `datetime`."""
    o, r, h = selection["outbound"], selection["return"], selection["hotel"]
    dest = prefs.get("destination", "")
    start = date.fromisoformat(prefs["start_date"])
    end = date.fromisoformat(prefs["end_date"])

    def flight(f: dict, key: str) -> dict:
        return {
            "id": key,
            "title": f"✈️ {f['from']} → {f['to']} · {f['airline']} {f['flight_no']}".strip(),
            "start": datetime.fromisoformat(f["depart"]),
            "end": datetime.fromisoformat(f["arrive"]),
            "all_day": False,
            "details": f"{f['airline']} {f['flight_no']}\n₹{f['price_per_person']:,} per person\n"
                       "Planned with AI Travel Agent (simulated booking)",
            "location": f"{f['from']} airport",
        }

    events = [
        flight(o, "flight-out"),
        {
            "id": "hotel",
            "title": f"🏨 {h['name']}",
            "start": start,
            "end": end,                      # check-out wale din tak (end exclusive)
            "all_day": True,
            "details": f"{selection['nights']} nights · ₹{h['price_per_night']:,} per night"
                       + (f"\n{h['link']}" if h.get("link") else ""),
            "location": f"{h['name']}, {dest}",
        },
    ]

    for heading, body in split_sections(itinerary)[1]:
        n = day_number(heading)
        if n is None or n < 1:
            continue
        day = start + timedelta(days=n - 1)
        if day > end:
            continue
        events.append({
            "id": f"day-{n}",
            "title": f"🗓️ Day {n} in {dest}",
            "start": day,
            "end": day + timedelta(days=1),
            "all_day": True,
            "details": f"{heading}\n\n{plain(body)}",
            "location": dest,
        })

    events.append(flight(r, "flight-return"))
    return events


# ---------------------------------------------------------------- Google Calendar link
def _stamp(value, all_day: bool) -> str:
    return value.strftime("%Y%m%d") if all_day else value.strftime("%Y%m%dT%H%M%S")


def google_calendar_link(event: dict) -> str:
    details = event["details"]
    if len(details) > MAX_LINK_DETAILS:
        details = details[:MAX_LINK_DETAILS].rstrip() + "…"
    params = {
        "action": "TEMPLATE",
        "text": event["title"],
        "dates": f"{_stamp(event['start'], event['all_day'])}/{_stamp(event['end'], event['all_day'])}",
        "details": details,
        "location": event["location"],
    }
    return f"{GOOGLE_CALENDAR_URL}?{urlencode(params)}"


# ---------------------------------------------------------------- .ics file
def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line: str) -> list[str]:
    """iCalendar rule: ek line 75 bytes se lambi na ho; aage ka hissa space se shuru hoti nayi line mein."""
    out, current = [], ""
    for ch in line:
        limit = 75 if not out else 74       # continuation line ka pehla character space hai
        if len((current + ch).encode("utf-8")) > limit:
            out.append(current)
            current = ch
        else:
            current += ch
    out.append(current)
    return [out[0]] + [" " + part for part in out[1:]]


def build_ics(events: list[dict], trip_id: str = "trip") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI Travel Agent//EN", "CALSCALE:GREGORIAN"]
    for e in events:
        if e["all_day"]:
            start = f"DTSTART;VALUE=DATE:{_stamp(e['start'], True)}"
            end = f"DTEND;VALUE=DATE:{_stamp(e['end'], True)}"
        else:
            start = f"DTSTART:{_stamp(e['start'], False)}"
            end = f"DTEND:{_stamp(e['end'], False)}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{trip_id}-{e['id']}@ai-travel-agent",
            f"DTSTAMP:{stamp}",
            start,
            end,
            f"SUMMARY:{_escape(e['title'])}",
            f"DESCRIPTION:{_escape(e['details'])}",
            f"LOCATION:{_escape(e['location'])}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    folded = [part for line in lines for part in _fold(line)]
    return "\r\n".join(folded) + "\r\n"