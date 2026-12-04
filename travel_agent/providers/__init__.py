import random
import zlib

# Common cities -> airport code(s). Kuch shehron mein 2 airports hain (comma se alag).
CITY_TO_IATA = {
    "delhi": "DEL", "new delhi": "DEL", "mumbai": "BOM", "bombay": "BOM",
    "bangalore": "BLR", "bengaluru": "BLR", "goa": "GOI,GOX", "chennai": "MAA",
    "kolkata": "CCU", "hyderabad": "HYD", "jaipur": "JAI", "udaipur": "UDR",
    "north goa": "GOX", "south goa": "GOI", "mopa": "GOX",
    "kochi": "COK", "cochin": "COK", "kerala": "COK", "pune": "PNQ",
    "ahmedabad": "AMD", "lucknow": "LKO", "manali": "KUU", "kullu": "KUU",
    "srinagar": "SXR", "kashmir": "SXR", "leh": "IXL", "ladakh": "IXL",
    "varanasi": "VNS", "amritsar": "ATQ", "dubai": "DXB", "bangkok": "BKK",
    "singapore": "SIN", "bali": "DPS",
    # chhote shehar
    "agra": "AGR", "shimla": "SLV", "dharamshala": "DHM", "dharamsala": "DHM", "mcleodganj": "DHM",
    "kangra": "DHM", "chandigarh": "IXC", "dehradun": "DED", "rishikesh": "DED", "haridwar": "DED",
    "mussoorie": "DED", "nainital": "PGH", "darjeeling": "IXB", "gangtok": "IXB", "ooty": "CJB",
    "munnar": "COK", "andaman": "IXZ", "port blair": "IXZ", "mysore": "MYQ", "mysuru": "MYQ",
    # states: us state ke saare airports ek saath (comma se alag)
    "himachal": "KUU,DHM,SLV", "himachal pradesh": "KUU,DHM,SLV",
    "uttarakhand": "DED,PGH", "rajasthan": "JAI,UDR,JDH",
    "sikkim": "IXB,PYG", "andaman and nicobar": "IXZ",
}

# Chhote airports ke paas ka bada airport. Chhote airport se flight na mile to agent yahan se dhoondhta hai.
NEARBY_HUB = {
    "AGR": "DEL",                                   # Agra -> Delhi
    "KUU": "IXC", "DHM": "IXC", "SLV": "IXC",       # Himachal -> Chandigarh
    "DED": "DEL", "PGH": "DEL",                     # Uttarakhand -> Delhi
    "MYQ": "BLR", "PYG": "IXB",
}


def nearby_hub(code: str):
    """'KUU,DHM,SLV' -> 'IXC'. Koi bada airport na mile to None."""
    hubs = list(dict.fromkeys(NEARBY_HUB.get(c.strip().upper(), c.strip().upper()) for c in code.split(",")))
    result = ",".join(hubs)
    return result if result != code.upper() else None


def is_iata(code) -> bool:
    """'DEL' ya 'GOI,GOX' jaisa code (har hissa 3 letters ka)."""
    if not isinstance(code, str) or not code.strip():
        return False
    return all(len(c.strip()) == 3 and c.strip().isalpha() for c in code.split(","))


def to_code(city: str, airport: str | None = None) -> str:
    """Airport code chunne ka order: humari list > LLM ka diya code > city ke pehle 3 letters.
    List pehle isliye, kyunki 'Goa' jaisa 3 letter ka naam galti se code ban jata hai
    (GOA asal mein Genoa, Italy ka airport hai!)."""
    s = (city or "").strip().lower()
    if s in CITY_TO_IATA:
        return CITY_TO_IATA[s]
    if is_iata(airport):
        return airport.replace(" ", "").upper()
    if len(s) == 3 and s.isalpha():
        return s.upper()
    return s[:3].upper() or "XXX"


def first_code(code: str) -> str:
    """'GOI,GOX' -> 'GOI' (sample data aur display ke liye)."""
    return code.split(",")[0]


def seeded_rng(*parts) -> random.Random:
    """Same input par same mock data, taaki testing mein results na badlein."""
    return random.Random(zlib.crc32("|".join(map(str, parts)).encode()))