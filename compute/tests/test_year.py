"""D2, the day's year line: the Vikrama samvat, the Saka year and the samvatsara by the
place's group (docs/sources/samvat-ritu.md decisions 1-14; the lead's rulings of 15 Nov 2026)."""

import pytest
from conftest import call

from astro_compute import year as Y
from astro_compute.year import BARHASPATYA, group

PLACES = {
    "delhi": ("28.65195", "77.23149", "Asia/Kolkata", "IN", "Delhi"),
    "ahmedabad": ("23.02579", "72.58727", "Asia/Kolkata", "IN", "Gujarat"),
    "mumbai": ("19.07283", "72.88261", "Asia/Kolkata", "IN", "Maharashtra"),
    "chennai": ("13.08784", "80.27847", "Asia/Kolkata", "IN", "Tamil Nadu"),
    "kolkata": ("22.56263", "88.36304", "Asia/Kolkata", "IN", "West Bengal"),
    "bhubaneswar": ("20.27241", "85.83385", "Asia/Kolkata", "IN", "Odisha"),
    "kochi": ("9.9312", "76.2673", "Asia/Kolkata", "IN", "Kerala"),
    "london": ("51.50853", "-0.12574", "Europe/London", "GB", None),
    "kathmandu": ("27.70169", "85.3206", "Asia/Kathmandu", "NP", None),
}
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


def year(place, date):
    lat, lon, tz, country, admin1 = PLACES[place]
    q = {"date": date, "lat": lat, "lon": lon, "tz": tz, "country": country}
    status, out = call("GET", "/v1/panchang", {**q, **({"admin1": admin1} if admin1 else {})})
    assert status == 200, out
    return out["year"]


def line(y):
    """The values the year line prints: (Vikrama, its start), (Saka, its kind), (number, cycle)."""
    v, s, n = y["vikrama"], y["shaka"], y["samvatsara"]
    return (
        (v["year"], v["start"]) if v else None,
        (s["year"], s["kind"]) if s else None,
        (n["number"], n["cycle"]) if n else None,
    )


def test_groups_by_country_and_state():
    assert group("IN", "Delhi", "Asia/Kolkata", 77.2) == "north"
    assert group("IN", "Uttar Pradesh", "Asia/Kolkata", 80.9) == "north"
    assert (
        group("IN", "Dadra and Nagar Haveli and Daman and Diu", "Asia/Kolkata", 73.0) == "gujarat"
    )
    assert group("IN", "Telangana", "Asia/Kolkata", 78.5) == "deccan"
    assert group("IN", "Puducherry", "Asia/Kolkata", 79.8) == "tamil"
    assert group("IN", "Nagaland", "Asia/Kolkata", 94.1) == "east"
    assert group("IN", "Lakshadweep", "Asia/Kolkata", 72.6) == "kerala"
    assert group("IN", "Manipur", "Asia/Kolkata", 93.9) == "abroad"
    assert group("IN", "Sikkim", "Asia/Kolkata", 88.6) == "nepal"
    assert group("NP", None, "Asia/Kathmandu", 85.3) == "nepal"
    assert group("GB", None, "Europe/London", -0.1) == "abroad"
    # coordinates alone: the zone says India or not, but not the state
    assert group(None, None, "Asia/Kolkata", 77.2) is None
    assert group(None, None, "America/New_York", -74.0) == "abroad"
    assert group("IN", None, "Asia/Kolkata", 77.2) is None


def test_puducherry_west_of_77_takes_kerala():
    # GeoNames files Mahe's neighbours (Madayi, Kunnimangalam, 12.0 N 75.2 E) under Puducherry;
    # by answer 4 of 18 Oct they go with Kerala, while Puducherry and Karaikal stay Tamil
    assert group("IN", "Puducherry", "Asia/Kolkata", 75.2) == "kerala"
    assert group("IN", "Puducherry", "Asia/Kolkata", 79.83) == "tamil"


@pytest.mark.parametrize(
    ("place", "before", "on", "was", "now"),
    [
        # Caitradi (DS p. 31's new-year day): the Vikrama, the Saka and the samvatsara together
        ("delhi", "2026-03-18", "2026-03-19",
         ((2082, "chaitra"), (1947, "luni_solar"), (53, "barhaspatya")),
         ((2083, "chaitra"), (1948, "luni_solar"), (54, "barhaspatya"))),
        ("mumbai", "2026-03-18", "2026-03-19",
         ((2082, "chaitra"), (1947, "luni_solar"), (39, "chandra")),
         ((2083, "chaitra"), (1948, "luni_solar"), (40, "chandra"))),
        # Karttikadi in Gujarat: the Vikrama alone turns, on Karttika shukla 1
        ("ahmedabad", "2026-11-09", "2026-11-10",
         ((2082, "kartika"), (1948, "luni_solar"), (54, "barhaspatya")),
         ((2083, "kartika"), (1948, "luni_solar"), (54, "barhaspatya"))),
        # the solar new years: the Tamil rule at Chennai, Vishu at Kochi, Bengal and Orissa
        ("chennai", "2026-04-13", "2026-04-14",
         ((2083, "chaitra"), (1947, "solar"), (39, "saura")),
         ((2083, "chaitra"), (1948, "solar"), (40, "saura"))),
        ("kochi", "2026-04-14", "2026-04-15",
         (None, (1947, "solar"), None), (None, (1948, "solar"), None)),
        ("kolkata", "2026-04-14", "2026-04-15",
         ((2083, "chaitra"), (1947, "solar"), None), ((2083, "chaitra"), (1948, "solar"), None)),
        ("bhubaneswar", "2026-04-13", "2026-04-14",
         ((2083, "chaitra"), (1947, "solar"), None), ((2083, "chaitra"), (1948, "solar"), None)),
    ],
)  # fmt: skip
def test_the_line_on_the_day_a_year_turns(place, before, on, was, now):
    assert line(year(place, before)) == was
    after = year(place, on)
    assert line(after) == now
    turned = [b["since"] for b in (after["vikrama"], after["shaka"], after["samvatsara"]) if b]
    assert on in turned


def test_abroad_nepal_and_coordinates_alone():
    london = ((2083, "chaitra"), (1948, "luni_solar"), (54, "barhaspatya"))
    assert line(year("london", "2026-11-17")) == london
    nepal = {"group": "nepal", "vikrama": None, "shaka": None, "samvatsara": None}
    assert year("kathmandu", "2026-11-17") == nepal
    q = {"date": "2026-11-17", "lat": "28.65195", "lon": "77.23149", "tz": "Asia/Kolkata"}
    status, out = call("GET", "/v1/panchang", q)
    assert status == 200 and out["year"] is None, out


# samvat-ritu.md section 6's kept names, each from its year's first day at Delhi: 47 Pramadi
# (2020), 49 Rakshasa with Ananda dropped (2021), 51 Pingala (2023) and 54 Raudra (2026). The
# 2018 report, 45 Virodhakrit (VS 2075), falls before research's table (VS 2077 to 2092), so 2018
# shows no name.
REPORTED = [
    ("2020-03-25", 47, "pramadi"),
    ("2021-04-13", 49, "rakshasa"),
    ("2023-03-22", 51, "pingala"),
    ("2026-03-19", 54, "raudra"),
]


def test_the_reported_barhaspatya_names():
    for date, number, name in REPORTED:
        n = year("delhi", date)["samvatsara"]
        assert (n["number"], n["id"], n["since"]) == (number, name, date)
    assert year("delhi", "2018-11-17")["samvatsara"] is None
    assert sorted(BARHASPATYA) == list(range(2077, 2093))


@pytest.mark.parametrize("date", ["1750-06-01", "1800-02-01", "2300-06-01"])
def test_the_day_answers_outside_the_years_with_no_line(date):
    assert year("delhi", date) is None


def test_a_year_start_that_cannot_be_formed_gives_no_line(monkeypatch):
    def fails(*_):
        raise RuntimeError("the Sun does not rise")

    monkeypatch.setattr(Y, "_lunar_new_year", fails)
    assert year("delhi", "2026-06-01") is None


def test_the_caitradi_start_is_chaitra_navaratris_new_year():
    # one rule in two places: the year line's Caitradi start and the chaitra-navaratri answer's
    # newYearDate, at the 17 cities for 2026 to 2030 (2029 has an adhika Caitra)
    for name, (lat, lon, tz) in CITIES.items():
        for y in range(2026, 2031):
            q = {"year": str(y), "lat": str(lat), "lon": str(lon), "tz": tz}
            status, out = call("GET", "/v1/festivals/chaitra-navaratri", q)
            assert status == 200, out
            want = out["occurrences"][0]["newYearDate"]
            assert Y._lunar_new_year(y, "chaitra", lat, lon, tz, "lahiri") == want, (name, y)
