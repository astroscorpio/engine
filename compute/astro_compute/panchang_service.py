"""GET /v1/panchang: one Vedic day (sunrise to next sunrise) at one place."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from jyotisha import muhurta as Mu
from jyotisha import panchanga as P
from jyotisha.ephemeris import (
    NAKSHATRAS,
    SIGNS,
    luminaries,
    moon_rise_set,
    next_sunrise,
    positions,
    sunrise,
    sunset,
)
from jyotisha.rare import (
    AMRITA_SIDDHI,
    AMRITA_VISHA_TITHI,
    DAGDHA,
    KANA,
    MARANA,
    RAVI_YOGA_COUNTS,
    SARVARTHA_SIDDHI,
    SIDDHI,
    UTPATA,
    nakshatra_28,
)

from .errors import unsupported_location
from .fmt import provenance
from .ids import (
    CHOGHADIYA_QUALITY,
    GRAHA_ID,
    KARANA_ID,
    MASA_IDS,
    NAKSHATRA_IDS,
    NAKSHATRA_LORD,
    SIGN_IDS,
    VARA_ID,
    YOGA_IDS,
    paksha,
    slug,
    tithi_id,
)
from .models import MonthQuery, PanchangQuery
from .observances import _own_sunrise
from .timeutil import aware, date_exists, day_start, iso, local_jd, offset_text
from .year import year_line

WEEKDAY = {"Sun": 0, "Moon": 1, "Mars": 2, "Mercury": 3, "Jupiter": 4, "Venus": 5, "Saturn": 6}
UTTARAYANA_SIGNS = {9, 10, 11, 0, 1, 2}  # Sun from Makara to the end of Mithuna (sidereal)
AVOID_IDS = {
    "Rahu kalam": "rahu_kalam",
    "Yamaganda": "yamaganda",
    "Gulika": "gulika",
    "Durmuhurta": "durmuhurta",
}

type Span = tuple[object, float, float]


def _edge(fn: Callable[[float], object], lo: float, hi: float) -> float:
    """First moment in (lo, hi] where fn differs from fn(lo), to ~0.2 s."""
    v = fn(lo)
    for _ in range(26):
        mid = (lo + hi) / 2
        if fn(mid) == v:
            lo = mid
        else:
            hi = mid
    return hi


def spans(fn: Callable[[float], object], t0: float, t1: float, step: float = 1 / 24) -> list[Span]:
    """Every value fn takes across [t0, t1), with its true start and end.

    The first span starts before t0 and the last ends after t1 when the limb
    does: a tithi that began yesterday evening is reported with that start.
    ``step`` must be shorter than the shortest span (karanas need 1/48).
    """
    v = fn(t0)
    a = t0
    for _ in range(2000):
        if fn(a - step) != v:
            break
        a -= step
    start = _edge(fn, a - step, a)
    out: list[Span] = []
    t = t0
    while True:
        for _ in range(2000):
            if fn(t + step) != v:
                break
            t += step
        end = _edge(fn, t, t + step)
        out.append((v, start, end))
        if end >= t1:
            return out
        start, v, t = end, fn(end), end


def _clip(a: float, b: float, lo: float, hi: float) -> tuple[float, float] | None:
    a, b = max(a, lo), min(b, hi)
    return (a, b) if a < b else None


def build(q: PanchangQuery) -> dict:
    zone, ay = q.tz, q.ayanamsa
    noon = local_jd(q.date, 12.0, zone, "date")
    try:
        sr, mean = _own_sunrise(q.date, zone, q.lat, q.lon, "date")
        d = Mu.day(noon if sr <= noon else sr + 1e-3, q.lat, q.lon, ay, mean)
        if not d.prev_sunset < d.sunrise < d.sunset < d.next_sunrise:
            raise RuntimeError("the day's sunrises and sunsets are out of order")
    except RuntimeError as exc:
        raise unsupported_location(
            "the Sun does not rise and set every day around this date here, "
            "so a Vedic day cannot be formed"
        ) from exc
    sr, ss, nr = d.sunrise, d.sunset, d.next_sunrise

    def at(jd: float) -> str:
        return iso(jd, zone)

    def win(a: float, b: float) -> dict:
        return {"start": at(a), "end": at(b)}

    tithis = spans(lambda t: Mu.tithi_at(t, ay), sr, nr)
    naks = spans(lambda t: Mu.nakshatra_at(t, ay), sr, nr)
    yogas = spans(lambda t: Mu.yoga_at(t, ay), sr, nr)
    karanas = spans(lambda t: Mu.karana_at(t, ay), sr, nr, step=1 / 48)
    moon_signs = spans(lambda t: luminaries(t, ay)[1].sign, sr, nr)

    def tithi_row(s: Span) -> dict:
        num, a, b = s
        return {"id": tithi_id(num), "num": num, "paksha": paksha(num), **win(a, b)}

    def nak_row(s: Span) -> dict:
        n, a, b = s
        return {"id": NAKSHATRA_IDS[n], "num": n + 1, "lord": NAKSHATRA_LORD[n], **win(a, b)}

    def yoga_row(s: Span) -> dict:
        n, a, b = s
        return {"id": YOGA_IDS[n], "num": n + 1, **win(a, b)}

    def karana_row(s: Span) -> dict:
        name, a, b = s
        return {"id": KARANA_ID[name], **win(a, b)}

    # Civil-date bounds for moonrise/moonset.
    civil = day_start(q.date, zone)
    rise, set_ = moon_rise_set(civil, civil + 1.0, q.lat, q.lon)

    at_rise = positions(sr, ay)
    month = Mu.lunar_month(sr, ay)
    masa = Mu.MASA.index(month.name)
    tithi_now = tithis[0][0]

    # (start jd, row) pairs: ISO strings don't sort across a DST change.
    avoid: list[tuple[float, dict]] = []
    for w in d.avoid:
        if w.label in AVOID_IDS:
            row = {"id": AVOID_IDS[w.label], "detail": None}
        else:  # "<Name> yoga (first N ghatis)" / "(whole yoga)"
            row = {"id": "bad_yoga", "detail": slug(w.label.split(" yoga")[0])}
        avoid.append((w.start, {**row, **win(w.start, w.end)}))
    # MC 1.45: Bhadra resides by the Moon's sign and "its effect falls there", so
    # only the stretch on earth is avoided. The Moon can change sign inside it.
    bhadra: list[dict] = []
    for name, a, b in karanas:
        if name != "Vishti" or not _clip(a, b, sr, nr):
            continue
        moon_sign = lambda t: luminaries(t, ay)[1].sign  # noqa: E731
        cuts = [a, *(t for t, _ in Mu._scan(moon_sign, a, b, 1 / 24)), b]
        for x, y in zip(cuts, cuts[1:], strict=False):
            residence = Mu.bhadra_residence(moon_sign((x + y) / 2))
            bhadra.append({"residence": residence, "avoided": residence == "earth", **win(x, y)})
            if residence == "earth":
                avoid.append((x, {"id": "vishti", "detail": "bhadra_earth", **win(x, y)}))
    avoid.sort(key=lambda r: r[0])
    # MC 1.44: the face and tail of each Bhadra touching the day, from its tithi.
    face_tail = []
    for name, a, b in karanas:
        mid = (a + b) / 2
        tithi = next((t for t in tithis if t[1] <= mid < t[2]), None)
        if name == "Vishti" and tithi and _clip(a, b, sr, nr):
            parts = Mu.bhadra_face_tail(*tithi)
            if parts:
                face_tail.append(parts)

    chog = [
        {
            "id": w.label.lower(),
            "lord": GRAHA_ID[w.note],
            "quality": CHOGHADIYA_QUALITY[w.label.lower()],
            **win(w.start, w.end),
        }
        for w in d.choghadiyas
    ]

    weekday = WEEKDAY[d.vara]
    special: list[tuple[float, dict]] = []
    for n, a, b in naks:
        clipped = _clip(a, b, sr, nr)
        if not clipped:
            continue
        name = NAKSHATRAS[n]
        if AMRITA_SIDDHI.get(weekday) == name:
            # MC 1.20-21: the pair turns to visha while its tithi runs.
            for num, ta, tb in tithis:
                part = _clip(ta, tb, *clipped)
                if part:
                    visha = (num - 1) % 15 + 1 == AMRITA_VISHA_TITHI[weekday]
                    yid = "visha" if visha else "amrita_siddhi"
                    last = special[-1][1] if special else None
                    if last and last["id"] == yid and last["end"] == at(part[0]):
                        last["end"] = at(part[1])
                    else:
                        special.append((part[0], {"id": yid, **win(*part)}))
        for yid, hit in (
            ("sarvartha_siddhi", name in SARVARTHA_SIDDHI.get(weekday, set())),
            ("dagdha", DAGDHA.get(weekday) == name),
        ):
            if hit:
                special.append((clipped[0], {"id": yid, **win(*clipped)}))
    # MC 1.30 counts 28 nakshatras: Monday's kana is Abhijit, carved out of
    # U.Ashadha and Shravana (Muhurta-martanda, p. 139).
    for name, a, b in spans(lambda t: nakshatra_28(luminaries(t, ay)[1].longitude), sr, nr):
        clipped = _clip(a, b, sr, nr)
        for yid, table in (
            ("utpata", UTPATA),
            ("marana", MARANA),
            ("kana", KANA),
            ("siddhi", SIDDHI),
        ):
            if clipped and table.get(weekday) == name:
                special.append((clipped[0], {"id": yid, **win(*clipped)}))
    # MC 1.34 commentary: mahapata, the Sun's and Moon's declinations equal.
    for kind, moment, a, b in Mu.mahapatas(sr, nr):
        clipped = _clip(a, b, sr, nr)
        if clipped:
            special.append(
                (
                    clipped[0],
                    {"id": "mahapata", "detail": kind, "moment": at(moment), **win(*clipped)},
                )
            )
    # MC 1.27: Ravi yoga, the Moon's nakshatra counted from the Sun's (inclusively).
    sun_naks = spans(lambda t: luminaries(t, ay)[0].nakshatra, sr, nr)
    for m, ma, mb in naks:
        for sn, sa, sb in sun_naks:
            part = _clip(max(ma, sa), min(mb, sb), sr, nr)
            if part and (m - sn) % 27 + 1 in RAVI_YOGA_COUNTS:
                last = next((r for _, r in reversed(special) if r["id"] == "ravi"), None)
                if last and last["end"] == at(part[0]):
                    last["end"] = at(part[1])
                else:
                    special.append((part[0], {"id": "ravi", **win(*part)}))
    for num, a, b in tithis:
        clipped = _clip(a, b, sr, nr)
        if clipped and Mu.siddha_yoga(num, d.vara):
            special.append((clipped[0], {"id": "siddha", **win(*clipped)}))
    special.sort(key=lambda r: r[0])

    return {
        "date": q.date.isoformat(),
        "place": {"lat": q.lat, "lon": q.lon, "tz": zone},
        "utcOffset": offset_text(aware(noon, zone)),
        "vara": {"id": VARA_ID[d.vara], "lord": GRAHA_ID[d.vara]},
        "sunrise": at(sr),
        "sunset": at(ss),
        "nextSunrise": at(nr),
        "moonrise": at(rise) if rise else None,
        "moonset": at(set_) if set_ else None,
        "tithi": tithi_row(tithis[0]),
        "nakshatra": nak_row(naks[0]),
        "yoga": yoga_row(yogas[0]),
        "karana": karana_row(karanas[0]),
        "sequence": {
            "tithi": [tithi_row(s) for s in tithis],
            "nakshatra": [nak_row(s) for s in naks],
            "yoga": [yoga_row(s) for s in yogas],
            "karana": [karana_row(s) for s in karanas],
            "moonSign": [{"sign": SIGN_IDS[s], **win(a, b)} for s, a, b in moon_signs],
        },
        "sunSign": SIGN_IDS[at_rise["Sun"].sign],
        "moonSign": SIGN_IDS[at_rise["Moon"].sign],
        "lunarMonth": {
            "amanta": MASA_IDS[masa],
            "purnimanta": MASA_IDS[(masa + 1) % 12] if tithi_now > 15 else MASA_IDS[masa],
            "adhika": month.adhika,
        },
        "ayana": "uttarayana" if at_rise["Sun"].sign in UTTARAYANA_SIGNS else "dakshinayana",
        "year": year_line(q.date, q),
        "windows": {
            "brahma": win(d.brahma.start, d.brahma.end),
            "abhijit": {
                **win(d.abhijit.start, d.abhijit.end),
                "avoided": d.vara == "Mercury",
                "reason": "wednesday" if d.vara == "Mercury" else None,
            },
            "pradosha": win(d.pradosha.start, d.pradosha.end),
            "avoid": [row for _, row in avoid],
            "bhadra": bhadra,
            "bhadraFace": [win(*ft[0]) for ft in face_tail if _clip(*ft[0], sr, nr)],
            "bhadraTail": [win(*ft[1]) for ft in face_tail if _clip(*ft[1], sr, nr)],
        },
        "choghadiya": {"day": chog[:8], "night": chog[8:]},
        "horaSystem": q.hora,
        "hora": [
            {"lord": GRAHA_ID[lord], "period": "day" if a < ss else "night", **win(a, b)}
            for a, b, lord in _horas(d, q.hora)
        ],
        "lagna": [
            {"sign": SIGN_IDS[SIGNS.index(w.label)], **win(w.start, w.end)} for w in d.lagnas
        ],
        "specialYogas": [row for _, row in special],
        "engine": provenance(ay),
    }


def _horas(d: Mu.Day, system: str) -> list[tuple[float, float, str]]:
    """Seasonal: day and night each in 12 parts (the engine's). Equal: 60-minute
    horas (2.5 ghatis, MC 1.55) counted from sunrise as Vivaha-vrndavana counts
    them, the last running to the next sunrise."""
    if system == "seasonal":
        return [(w.start, w.end, w.label) for w in d.horas]
    sr, nr = d.sunrise, d.next_sunrise
    first = P.CHALDEAN.index(d.horas[0].label)
    return [
        (sr + k / 24, nr if k == 23 else sr + (k + 1) / 24, P.CHALDEAN[(first + k) % 7])
        for k in range(24)
    ]


# --- month calendar ------------------------------------------------------------


def _end(fn: Callable[[float], object], t: float, step: float = 1 / 24) -> float:
    """When the value fn holds at t stops holding."""
    v = fn(t)
    for _ in range(2000):
        if fn(t + step) != v:
            break
        t += step
    return _edge(fn, t, t + step)


def month(q: MonthQuery) -> dict:
    """One compact row per civil day, for calendar pages."""
    zone, ay = q.tz, q.ayanamsa
    first = dt.date(q.year, q.month, 1)
    days = (dt.date(q.year + (q.month == 12), q.month % 12 + 1, 1) - first).days
    rows, refused, lunar = [], [], None

    def at(jd: float) -> str:
        return iso(jd, zone)

    for i in range(days):
        day = first + dt.timedelta(days=i)
        if not date_exists(day, zone):
            continue  # skipped by the clocks: no row, and not refused
        noon = local_jd(day, 12.0, zone, "month")
        try:
            own, mean = _own_sunrise(day, zone, q.lat, q.lon, "month")
            moment = noon if own <= noon else own + 1e-3
            sr, ss = sunrise(moment, q.lat, q.lon), sunset(moment, q.lat, q.lon)
            if not sunset(sr - 1e-3, q.lat, q.lon) < sr < ss < next_sunrise(moment, q.lat, q.lon):
                raise RuntimeError("the day's sunrises and sunsets are out of order")
        except RuntimeError:
            refused.append(day.isoformat())
            continue
        if lunar is None or sr >= lunar.end:
            lunar = Mu.lunar_month(sr, ay)
        sun, moon = luminaries(sr, ay)
        tithi = Mu.tithi_at(sr, ay)
        nak, yoga = moon.nakshatra, Mu.yoga_at(sr, ay)
        start, end = day_start(day, zone), day_start(day + dt.timedelta(days=1), zone)
        sun_now = sun.sign
        sun_end = luminaries(end, ay)[0].sign
        sankranti = None
        if luminaries(start, ay)[0].sign != sun_end:
            edge = _edge(lambda t: luminaries(t, ay)[0].sign, start, end)
            sankranti = {"sign": SIGN_IDS[sun_end], "at": at(edge)}
        vara = P.VARA_LORDS[P.vara_index(sr, q.lon, mean)]
        masa = Mu.MASA.index(lunar.name)
        rows.append(
            {
                "date": day.isoformat(),
                "vara": VARA_ID[vara],
                "sunrise": at(sr),
                "sunset": at(ss),
                "tithi": {
                    "id": tithi_id(tithi),
                    "num": tithi,
                    "paksha": paksha(tithi),
                    "end": at(_end(lambda t: Mu.tithi_at(t, ay), sr)),
                },
                "nakshatra": {
                    "id": NAKSHATRA_IDS[nak],
                    "num": nak + 1,
                    "end": at(_end(lambda t: Mu.nakshatra_at(t, ay), sr)),
                },
                "yoga": {
                    "id": YOGA_IDS[yoga],
                    "num": yoga + 1,
                    "end": at(_end(lambda t: Mu.yoga_at(t, ay), sr)),
                },
                "moonSign": SIGN_IDS[moon.sign],
                "sunSign": SIGN_IDS[sun_now],
                "sankranti": sankranti,
                "lunarMonth": {
                    "amanta": MASA_IDS[masa],
                    "purnimanta": MASA_IDS[(masa + 1) % 12] if tithi > 15 else MASA_IDS[masa],
                    "adhika": lunar.adhika,
                },
            }
        )
    return {
        "year": q.year,
        "month": q.month,
        "place": {"lat": q.lat, "lon": q.lon, "tz": zone},
        "days": rows,
        "refused": refused,
        "engine": provenance(ay),
    }
