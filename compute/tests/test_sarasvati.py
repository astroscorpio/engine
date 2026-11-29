"""V2, the Sarasvati rite's two days on sharad-navaratri (DS pp. 68-69; the lead's rulings of 24 and
25 Nov 2026)."""

import collections

import pytest
from conftest import call

from astro_compute.festivals import _sarasvati
from astro_compute.meta import FESTIVAL_RULES
from astro_compute.models import EkadashiQuery
from astro_compute.timeutil import parse_instant

# The festival pages' 17 cities, at their GeoNames points
CITIES = {
    "delhi": (28.65195, 77.23149, "Asia/Kolkata"),
    "mumbai": (19.07283, 72.88261, "Asia/Kolkata"),
    "kolkata": (22.56263, 88.36304, "Asia/Kolkata"),
    "chennai": (13.08784, 80.27847, "Asia/Kolkata"),
    "bengaluru": (12.97194, 77.59369, "Asia/Kolkata"),
    "hyderabad": (17.38405, 78.45636, "Asia/Kolkata"),
    "ahmedabad": (23.02579, 72.58727, "Asia/Kolkata"),
    "pune": (18.51957, 73.85535, "Asia/Kolkata"),
    "jaipur": (26.91962, 75.78781, "Asia/Kolkata"),
    "lucknow": (26.83928, 80.92313, "Asia/Kolkata"),
    "patna": (25.59408, 85.13563, "Asia/Kolkata"),
    "london": (51.50853, -0.12574, "Europe/London"),
    "new-york-city": (40.71427, -74.00597, "America/New_York"),
    "toronto": (43.70643, -79.39864, "America/Toronto"),
    "sydney": (-33.86785, 151.20732, "Australia/Sydney"),
    "dubai": (25.07725, 55.30927, "Asia/Dubai"),
    "singapore": (1.28967, 103.85007, "Asia/Singapore"),
}
DELHI = {"lat": "28.65195", "lon": "77.23149", "tz": "Asia/Kolkata"}
GROUPS = ("sarasvatiAvahana", "sarasvatiVisarjana")


@pytest.fixture(scope="module")
def days():
    """Both days at the 17 cities, 2026 to 2030, from each year's Ashvina Pratipada."""
    out = {}
    for year in range(2026, 2031):
        status, ans = call("GET", "/v1/festivals/sharad-navaratri", {**DELHI, "year": str(year)})
        assert status == 200, ans
        start = parse_instant(ans["occurrences"][0]["tithi"]["start"], "UTC")
        for city, (lat, lon, tz) in CITIES.items():
            out[city, year] = _sarasvati(start, EkadashiQuery(year=year, lat=lat, lon=lon, tz=tz))
    return out


def test_how_often_each_rule_fires(days):
    got = collections.Counter(
        (group, block["rule"])
        for pair in days.values()
        for group, block in zip(GROUPS, pair, strict=True)
    )
    assert got == {
        ("sarasvatiAvahana", "mula_first_quarter_day"): 20,
        ("sarasvatiAvahana", "mula_first_quarter_next"): 30,
        ("sarasvatiAvahana", "mula_later_quarters_next"): 35,
        ("sarasvatiVisarjana", "shravana_first_quarter_day"): 79,
        ("sarasvatiVisarjana", "shravana_first_quarter_first_watch"): 4,
        ("sarasvatiVisarjana", "shravana_later_night_next"): 2,
    }
    assert set(got) == {(group, rule) for group in GROUPS for rule in FESTIVAL_RULES[group]}


@pytest.mark.parametrize(
    ("city", "year", "group", "rule", "date"),
    [
        ("mumbai", 2026, 0, "mula_first_quarter_day", "2026-10-16"),
        ("toronto", 2029, 0, "mula_first_quarter_next", "2029-10-12"),
        ("new-york-city", 2026, 0, "mula_later_quarters_next", "2026-10-16"),
        ("sydney", 2030, 1, "shravana_first_quarter_day", "2030-10-06"),
        ("sydney", 2026, 1, "shravana_first_quarter_first_watch", "2026-10-19"),
        ("dubai", 2030, 1, "shravana_later_night_next", "2030-10-06"),
    ],
)
def test_each_rule_on_its_widest_case(days, city, year, group, rule, date):
    block = days[city, year][group]
    assert (block["rule"], block["date"]) == (rule, date)
    assert len(block["days"]) == 2 and block["date"] in [d["date"] for d in block["days"]]
    tz = CITIES[city][2]
    for d in block["days"]:
        rise, sunset, watch = (
            parse_instant(d[k], tz) for k in ("sunrise", "sunset", "firstWatchEnd")
        )
        assert rise < sunset < watch
    start, end = (parse_instant(block["quarter"][k], tz) for k in ("start", "end"))
    assert end - start < 0.4  # a quarter of 3 deg 20 min, about six hours


def test_the_nija_month_in_an_adhika_ashvina_year():
    # 2020's adhika Ashvina ran from 18 Sep to 16 Oct; the rite is in the nija month
    status, ans = call("GET", "/v1/festivals/sharad-navaratri", {**DELHI, "year": "2020"})
    assert status == 200, ans
    o = ans["occurrences"][0]
    assert (o["date"], o["lunarMonth"]["adhika"]) == ("2020-10-17", False)
    assert (o["sarasvatiAvahana"]["date"], o["sarasvatiVisarjana"]["date"]) == (
        "2020-10-21",
        "2020-10-24",
    )
