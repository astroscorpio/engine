"""The day's year line (D2): the Vikrama samvat, the Saka year and the samvatsara by the place's
reckoning. docs/sources/samvat-ritu.md, the lead's decisions 1-14 of 18 and 19 Oct 2026, with
research's rows in small-readings-copy.md section 1 and the lead's rulings of 15 Nov 2026."""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

from jyotisha import muhurta as Mu

from . import festivals as F
from .ids import MASA_IDS, SAMVATSARA_IDS
from .models import EkadashiQuery
from .observances import _sunrises, _sunset
from .timeutil import aware, local_jd

# Decisions 5 and 9: the groups by state, as GeoNames names India's 36. Every other country is
# Abroad; Nepal and Sikkim show no year until a source for Nepal's solar year is read.
GROUPS = {
    "north": ("Delhi", "Uttar Pradesh", "Rajasthan", "Madhya Pradesh", "Bihar", "Jharkhand",
              "Chhattisgarh", "Uttarakhand", "Punjab", "Haryana", "Himachal Pradesh", "Chandigarh",
              "Jammu and Kashmir", "Ladakh"),
    "gujarat": ("Gujarat", "Dadra and Nagar Haveli and Daman and Diu"),
    "deccan": ("Maharashtra", "Goa", "Karnataka", "Telangana", "Andhra Pradesh"),
    "tamil": ("Tamil Nadu", "Puducherry"),
    "east": ("West Bengal", "Odisha", "Assam", "Tripura", "Arunachal Pradesh", "Meghalaya",
             "Mizoram", "Nagaland"),
    "kerala": ("Kerala", "Lakshadweep"),
    "abroad": ("Manipur", "Andaman and Nicobar"),
    "nepal": ("Sikkim",),
}  # fmt: skip
STATE_GROUP = {s: g for g, states in GROUPS.items() for s in states}
INDIA_ZONES, NEPAL_ZONES = {"Asia/Kolkata", "Asia/Calcutta"}, {"Asia/Kathmandu", "Asia/Katmandu"}
# Research's table (samvat-ritu.md section 6), by the Surya-siddhanta without the bija: the
# Barhaspatya samvatsara naming each Caitradi Vikrama year. The lead (15 Nov 2026): no Jupiter code.
BARHASPATYA = {
    2077: 47, 2078: 49, 2079: 50, 2080: 51, 2081: 52, 2082: 53, 2083: 54, 2084: 55,
    2085: 56, 2086: 57, 2087: 58, 2088: 59, 2089: 60, 2090: 1, 2091: 2, 2092: 3,
}  # fmt: skip
# Decision 6: Odisha's Orissa rule, and CRC p. 244's refinement in West Bengal and Tripura; the
# rest of the East takes the Bengal rule (Assam our choice, with the four on the 1955 map).
EAST_RULES = {"Odisha": "orissa", "West Bengal": "bengal_crc", "Tripura": "bengal_crc"}
WINDOWS = {"chaitra": ((2, 20), (5, 1)), "kartika": ((10, 5), (12, 1))}
MIDNIGHT_MARGIN = 24 / 1440  # CRC p. 244: an ingress within 24 minutes of midnight
YEARS = range(1801, 2201)  # the day's year and the one before, within the engine's 1800 to 2200


def group(country: str | None, admin1: str | None, tz: str, lon: float) -> str | None:
    """The place's group: by its country and state when the place is known; with coordinates
    alone, Abroad outside India's and Nepal's zones, Nepal in Nepal's, and none in India's, where
    the state decides the year and is not known."""
    if country:
        if country == "NP":
            return "nepal"
        if country != "IN":
            return "abroad"
        if admin1 == "Puducherry" and lon < 77:  # Mahe's coast goes with Kerala (answer 4, 18 Oct)
            return "kerala"
        return STATE_GROUP.get(admin1 or "")
    if tz in NEPAL_ZONES:
        return "nepal"
    return None if tz in INDIA_ZONES else "abroad"


def _date(jd: float, tz: str) -> str:
    return aware(jd, tz).date().isoformat()


@lru_cache(maxsize=1024)
def _pratipada(year: int, month: str, ayanamsa: str) -> tuple[float, float]:
    """The nija month's bright Pratipada in the year, one span everywhere: (start, end)."""
    a, b = (local_jd(dt.date(year, *d), 0.0, "UTC", "year") for d in WINDOWS[month])
    edges = Mu._scan(lambda t: Mu.tithi_at(t, ayanamsa), a, b, 0.25)
    for (start, n), (end, _) in zip(edges, edges[1:], strict=False):
        if n == 1:
            lunar = Mu.lunar_month((start + end) / 2, ayanamsa)
            if MASA_IDS[Mu.MASA.index(lunar.name)] == month and not lunar.adhika:
                return start, end
    raise RuntimeError(f"no nija {month} Pratipada in {year}")


@lru_cache(maxsize=8192)
def _lunar_new_year(year: int, month: str, lat: float, lon: float, tz: str, ayanamsa: str) -> str:
    """DS p. 31: the Pratipada at sunrise; at sunrise on both days or neither, the earlier (the
    Caitradi new year as the chaitra-navaratri answer gives it)."""
    start, end = _pratipada(year, month, ayanamsa)
    s = _sunrises(start, lat, lon, 2)  # s[0] <= start < s[1]
    return _date(s[1] if s[1] < end else s[0], tz)


@lru_cache(maxsize=1024)
def _shared_new_year(year: int, rule: str, ayanamsa: str) -> str:
    """The API's Tamil new year (at Chennai) or Vishu (at Kochi), one date for the group."""
    q = EkadashiQuery(year=year, lat=0.0, lon=0.0, tz="Asia/Kolkata", ayanamsa=ayanamsa)
    return (F._tamil_new_year(q) if rule == "tamil" else F._vishu(q))[0][0]["date"]


@lru_cache(maxsize=8192)
def _east_new_year(year: int, rule: str, lat: float, lon: float, tz: str, ayanamsa: str) -> str:
    """Decision 6, at the place: the Bengal rule (the first sunrise after the Mesha ingress, the
    second after a post-midnight ingress; within 24 minutes of midnight, CRC p. 244's tithi test in
    West Bengal and Tripura) or the Orissa rule (the day holding the ingress)."""
    q = EkadashiQuery(year=year, lat=lat, lon=lon, tz=tz, ayanamsa=ayanamsa)
    t = F._mesha(q)
    s = _sunrises(t, lat, lon, 3)  # s[0] <= t < s[1]
    if rule == "orissa":
        return _date(s[0], tz)
    midnight = (_sunset(s[0], q) + s[1]) / 2  # the middle of the night, as for nishitha
    if rule == "bengal_crc" and abs(t - midnight) <= MIDNIGHT_MARGIN:
        k = 1 if Mu.tithi_at(s[0], ayanamsa) == Mu.tithi_at(t, ayanamsa) else 2
    else:
        k = 1 if t < midnight else 2
    return _date(s[k], tz)


def year_line(day: dt.date, q) -> dict | None:
    """The year line's values on the day: the group and, by its reckoning, the Vikrama samvat
    (expired, Saka + 135), the Saka year (expired) and the samvatsara, each with the day its year
    began. None where the place's group is not known, outside 1801 to 2200, and where a year's
    first day cannot be formed, so the day's answer never fails for it."""
    admin1 = getattr(q, "admin1", None)
    g = group(getattr(q, "country", None), admin1, q.tz, q.lon)
    if g is None or day.year not in YEARS:
        return None
    if g == "nepal":
        return {"group": g, "vikrama": None, "shaka": None, "samvatsara": None}
    try:
        return _line(day, q, g, admin1)
    except RuntimeError:  # the polar night or the midnight sun
        return None


def _line(day: dt.date, q, g: str, admin1: str | None) -> dict:
    at = (q.lat, q.lon, q.tz, q.ayanamsa)
    iso = day.isoformat()

    def turned(fn) -> tuple[int, str]:
        """The latest year start on or before the day: (its Gregorian year, its date)."""
        return next((y, d) for y in (day.year, day.year - 1) if (d := fn(y)) <= iso)

    caitra = turned(lambda y: _lunar_new_year(y, "chaitra", *at))
    vikrama = None
    if g == "gujarat":
        k = turned(lambda y: _lunar_new_year(y, "kartika", *at))
        vikrama = {"year": k[0] + 57, "start": "kartika", "since": k[1]}
    elif g != "kerala":
        vikrama = {"year": caitra[0] + 57, "start": "chaitra", "since": caitra[1]}
    if g in ("tamil", "kerala"):
        solar = turned(lambda y: _shared_new_year(y, g, q.ayanamsa))
    elif g == "east":
        solar = turned(lambda y: _east_new_year(y, EAST_RULES.get(admin1, "bengal"), *at))
    else:
        solar = None
    if solar:
        shaka = {"year": solar[0] - 78, "kind": "solar", "since": solar[1]}
    else:
        shaka = {"year": caitra[0] - 78, "kind": "luni_solar", "since": caitra[1]}
    number = cycle = since = None
    if g in ("north", "gujarat", "abroad"):
        number, cycle, since = BARHASPATYA.get(caitra[0] + 57), "barhaspatya", caitra[1]
    elif g in ("deccan", "tamil"):
        number = (shaka["year"] + 12) % 60 or 60  # SD p. 37; SJG p. 7, from the expired year
        cycle, since = ("chandra" if g == "deccan" else "saura"), shaka["since"]
    samvatsara = (
        {"number": number, "id": SAMVATSARA_IDS[number - 1], "cycle": cycle, "since": since}
        if number
        else None
    )
    return {"group": g, "vikrama": vikrama, "shaka": shaka, "samvatsara": samvatsara}
