from pathlib import Path

from custom_components.norad_santa import czml

FIX = Path(__file__).parent / "fixtures"


def load(name):
    return czml.strip_jsonp((FIX / name).read_text())


def t(s):
    return czml.parse_time(s)


def test_parse_time_edges():
    assert t("0000-01-01T00:00:00Z") == czml.MIN_TIME
    assert t("9999-12-31T24:00:00Z") == czml.MAX_TIME
    assert t("2026-12-25T10:14:14.9107509353198Z").microsecond == 910750


def test_root_lookup():
    root = load("Santa.js")
    assert czml.document_for(root, t("2026-12-24T05:00:00Z")) == "1fiwwz.js"
    assert czml.document_for(root, t("2026-12-24T14:05:00Z")) == "jpdjn3.js"
    assert czml.document_for(root, t("2027-01-01T00:00:00Z")) == "523jmq.js"


def test_preparing():
    s = czml.build_snapshot(load("1fiwwz.js"), t("2026-12-24T09:30:00Z"))
    assert s.status == "preparing"
    assert s.presents == 0
    assert "good weather" in s.preparations
    assert round(s.latitude) == 90


def test_flying_over_japan():
    s = czml.build_snapshot(load("jpdjn3.js"), t("2026-12-24T14:12:30Z"))
    assert s.status == "flying"
    assert (s.previous_stop, s.next_stop) == ("Tokyo, Japan", "Kanazawa, Japan")
    assert 30 < s.remaining_seconds < 75
    assert 35 < s.latitude < 37 and 136 < s.longitude < 140
    assert 270 < s.heading < 315  # Tokyo -> Kanazawa is west-north-west
    assert s.presents > 1_000_000_000


def test_finished():
    s = czml.build_snapshot(load("523jmq.js"), t("2026-12-25T12:00:00Z"))
    assert s.status == "stopped"
    assert s.presents == 8_283_851_939
    assert s.speed == 0


def test_full_route_and_nearest():
    stops = czml.parse_stops(load("523jmq.js"))
    assert len(stops) == 552
    assert stops[0].kind == "north_pole"
    stop, km = czml.nearest_stop(stops, 40.71, -74.0)  # New York
    assert km < 200
    assert stop.arrival.day == 25
