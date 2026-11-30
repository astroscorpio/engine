"""TZ1: every zone from the pinned tzdata wheel (IANA 2026f), never the host's table (the lead's
item of 29 Nov 2026). 2026f keeps Cuba on -04 from 1 Nov 2026 to 7 Nov 2027, where the Lambda
runtime's 2026e went back to -05 on 1 Nov 2026."""

import zoneinfo

import pytest
import tzdata
from conftest import call

HAVANA = {"lat": "23.13302", "lon": "-82.38304", "tz": "America/Havana"}
# The zones the 2025a to 2026e releases moved, at a GeoNames city each, on a day the tables before
# them differ (Vancouver -08, Calgary -07, Winnipeg -06, Casablanca and Laayoune +01, Asuncion -04,
# and no Coyhaique zone). The engine's 2026e already had these; the wheel must keep them.
MOVED = {
    "vancouver": ("49.24966", "-123.11934", "America/Vancouver", "2026-12-15", "-07:00"),  # 2026b
    "calgary": ("51.05011", "-114.08529", "America/Edmonton", "2026-12-15", "-06:00"),  # 2026c
    "winnipeg": ("49.8844", "-97.14704", "America/Winnipeg", "2026-12-15", "-05:00"),  # 2026e
    "casablanca": ("33.58831", "-7.61138", "Africa/Casablanca", "2026-12-15", "+00:00"),  # 2026c
    "laayoune": ("27.1418", "-13.18797", "Africa/El_Aaiun", "2026-12-15", "+00:00"),  # 2026c
    "asuncion": ("-25.28646", "-57.647", "America/Asuncion", "2026-06-15", "-03:00"),  # 2025a
    "coyhaique": ("-45.57524", "-72.06619", "America/Coyhaique", "2026-06-15", "-03:00"),  # 2025b
}


def test_zones_come_from_the_pinned_wheel():
    assert tzdata.IANA_VERSION == "2026f"
    assert zoneinfo.TZPATH == ()


@pytest.mark.parametrize(
    ("date", "offset"),
    [
        # 1 Nov 2026: 2026e fell back to -05 at 01:00; 2026f stays on -04 until 7 Nov 2027
        ("2026-10-31", "-04:00"), ("2026-11-01", "-04:00"),
        ("2026-11-02", "-04:00"), ("2027-03-13", "-04:00"),
        # 7 Nov 2027: back to -05 at 01:00, in both
        ("2027-11-06", "-04:00"), ("2027-11-07", "-05:00"), ("2027-11-08", "-05:00"),
    ],
)  # fmt: skip
def test_havana_either_side_of_1_nov_2026_and_7_nov_2027(date, offset):
    status, out = call("GET", "/v1/panchang", {"date": date, **HAVANA})
    assert status == 200, out
    assert out["utcOffset"] == offset and out["sunrise"].endswith(offset), out["sunrise"]


def test_havana_days_start_at_local_midnight():
    # 14 Mar 2027: 2026e's clocks jumped from 00:00 to 01:00 there, so its day began at 01:00
    q = {**HAVANA, "act": "general", "from": "2027-03-14", "until": "2027-03-14"}
    status, out = call("GET", "/v1/muhurta", q)
    assert status == 200, out
    assert out["from"] == "2027-03-14T00:00:00-04:00"
    # 7 Nov 2027: the hour from 00:00 comes twice; the day runs 25 hours from the first 00:00
    q = {**HAVANA, "act": "general", "from": "2027-11-07", "until": "2027-11-07"}
    status, out = call("GET", "/v1/muhurta", q)
    assert status == 200, out
    assert (out["from"], out["until"]) == ("2027-11-07T00:00:00-04:00", "2027-11-08T00:00:00-05:00")


@pytest.mark.parametrize("place", MOVED)
def test_the_zones_the_2025_and_2026_releases_moved(place):
    lat, lon, tz, date, offset = MOVED[place]
    status, out = call("GET", "/v1/panchang", {"date": date, "lat": lat, "lon": lon, "tz": tz})
    assert status == 200, out
    assert out["utcOffset"] == offset, (place, out["utcOffset"])


def test_chisinau_changes_its_clocks_at_the_eu_hour():
    # 2026a: Moldova changes at 01:00 UTC, so 03:30 on 25 Oct 2026 comes twice (before, 02:30 did)
    q = {"act": "general", "at": "2026-10-25T03:30:00", "lat": "47.00902", "lon": "28.85938"}
    status, out = call("GET", "/v1/muhurta/check", {**q, "tz": "Europe/Chisinau"})
    assert status == 422 and out["error"]["code"] == "ambiguous_time", out
