import random
import zlib

# Common cities -> airport code. Mock mode mein unknown city ke liye pehle 3 letters use hote hain.
CITY_TO_IATA = {
    "delhi": "DEL", "new delhi": "DEL", "mumbai": "BOM", "bombay": "BOM",
    "bangalore": "BLR", "bengaluru": "BLR", "goa": "GOI", "chennai": "MAA",
    "kolkata": "CCU", "hyderabad": "HYD", "jaipur": "JAI", "udaipur": "UDR",
    "kochi": "COK", "cochin": "COK", "kerala": "COK", "pune": "PNQ",
    "ahmedabad": "AMD", "lucknow": "LKO", "manali": "KUU", "kullu": "KUU",
    "srinagar": "SXR", "kashmir": "SXR", "leh": "IXL", "ladakh": "IXL",
    "varanasi": "VNS", "amritsar": "ATQ", "dubai": "DXB", "bangkok": "BKK",
    "singapore": "SIN", "bali": "DPS",
}


def to_code(city: str) -> str:
    s = (city or "").strip().lower()
    if len(s) == 3 and s.isalpha():
        return s.upper()
    return CITY_TO_IATA.get(s, s[:3].upper() or "XXX")


def seeded_rng(*parts) -> random.Random:
    """Same input par same mock data, taaki testing mein results na badlein."""
    return random.Random(zlib.crc32("|".join(map(str, parts)).encode()))