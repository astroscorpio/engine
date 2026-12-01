"""NK1: each nakshatra's next four Moon stays from a date, for the bake (the lead's item of
25 Nov 2026)."""

import datetime as dt

from conftest import call

from astro_compute.ids import NAKSHATRA_IDS


def _at(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def test_each_nakshatra_has_its_next_four_stays():
    status, out = call("GET", "/v1/nakshatras/stays", {"from": "2026-11-27"})
    assert status == 200, out
    assert out["from"] == "2026-11-27" and [n["id"] for n in out["nakshatras"]] == list(
        NAKSHATRA_IDS
    )
    start = dt.datetime(2026, 11, 27, tzinfo=dt.UTC)
    stays = [
        (_at(s["start"]), _at(s["end"]), n["id"]) for n in out["nakshatras"] for s in n["stays"]
    ]
    assert len(stays) == 108 and all(len(n["stays"]) == 4 for n in out["nakshatras"])
    for n in out["nakshatras"]:
        a = [_at(s["start"]) for s in n["stays"]]
        assert all(
            dt.timedelta(days=26.5) < y - x < dt.timedelta(days=28.2)
            for x, y in zip(a, a[1:], strict=False)
        )
    for a, b, _ in stays:
        assert b > start and dt.timedelta(hours=20) < b - a < dt.timedelta(hours=28)
    # end to end: each stay ends as the next nakshatra's begins, the first holding `from`
    stays.sort()
    assert stays[0][0] < start < stays[0][1]
    assert all(b == c for (_, b, _), (c, _, _) in zip(stays, stays[1:], strict=False))
    assert stays[-1][1] - start < dt.timedelta(days=112)


def test_stays_begin_at_the_events_entries():
    status, out = call("GET", "/v1/nakshatras/stays", {"from": "2026-11-27"})
    assert status == 200, out
    starts = {(n["id"], s["start"]) for n in out["nakshatras"] for s in n["stays"]}
    q = {"start": "2026-11-27", "end": "2027-01-27", "grahas": "moon", "kinds": "nakshatra"}
    status, ev = call("GET", "/v1/transits/events", q)
    assert status == 200, ev
    entries = {(e["nakshatra"], e["at"]) for e in ev["events"]}
    assert entries and entries <= starts


def test_from_must_be_a_date():
    status, out = call("GET", "/v1/nakshatras/stays", {"from": "2026-13-01"})
    assert status == 400, out
