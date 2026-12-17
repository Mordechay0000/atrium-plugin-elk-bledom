"""The plugin against a stand-in house: what a command writes, and how a strip is added."""

import asyncio

import pytest

atrium_sdk = pytest.importorskip("atrium_sdk")

import main  # noqa: E402
from elk import protocol as p  # noqa: E402

ADDRESS = "BE:FF:20:00:11:22"


class FakeContext:
    """Records what the plugin asks the house for, and answers as a house would."""

    def __init__(self, failing_chars=(), devices=None, mine=None):
        self.writes, self.added, self.failing = [], [], set(failing_chars)
        self._devices, self._mine = devices or [], mine or []

    async def ble_write(self, address, characteristic, data, *, response=False, ticket="", keep_seconds=20.0, on_connect=None):
        if characteristic in self.failing:
            raise atrium_sdk.AtriumError(503, "characteristic not found")
        self.writes.append({"address": address, "char": characteristic, "data": bytes(data).hex(), "ticket": ticket,
                            "on_connect": [bytes(f).hex() for f in on_connect or []]})

    async def ble_scan(self, seconds=6.0):
        return [{"address": ADDRESS, "name": "MELK-OA10", "rssi": -50, "added": False},
                {"address": "AA:00:00:00:00:01", "name": "ELK-BLEDOM", "rssi": -70, "added": True, "device_name": "סלון"}]

    async def add_device(self, spec):
        self.added.append(spec)
        return {"id": "dev_1", "name": spec["name"]}

    async def devices(self):
        return self._devices

    async def my_devices(self):
        return self._mine


@pytest.fixture(autouse=True)
def own(monkeypatch):
    """The integration's own identity, standing in for the house too."""
    mine = FakeContext(mine=[{"id": "dev_1"}, {"id": "dev_2"}])
    monkeypatch.setattr(type(main.app), "own", property(lambda self: mine))
    return mine


def run(coro):
    return asyncio.run(coro)


def command(values, current=None, definition=None):
    return atrium_sdk.Command(
        {"native_id": "elk_beff20001122", "values": values, "ticket": "T1", "current": current or {},
         "definition": {"address": ADDRESS, "model": "melk", "char": p.CHAR_FFF3, **(definition or {})}},
        {"type": "user", "name": "דנה"},
    )


def test_a_command_writes_with_its_ticket_and_greets_a_melk():
    ctx = FakeContext()
    result = run(main.app.handle_command(ctx, command({"state": True, "effect": "fade_all", "effect_speed": 30})))
    assert [w["data"] for w in ctx.writes] == ["7e0404f00001ff00ef", "7e00038a03000000ef", "7e00021e000000" + "00ef"]
    assert all(w["ticket"] == "T1" and w["address"] == ADDRESS for w in ctx.writes)
    assert ctx.writes[0]["on_connect"] == ["7e0783", "7e0404"]
    assert result == {"state": {"state": True, "effect": "fade_all", "effect_speed": 30}, "available": True}


def test_the_strips_own_wiring_is_used_for_colour():
    ctx = FakeContext()
    run(main.app.handle_command(ctx, command({"color": {"h": 0, "s": 100}}, current={"color_order": "grb"})))
    assert ctx.writes[0]["data"] == "7e00050300ff0000ef"


def test_adding_finds_the_characteristic_that_answers_and_describes_a_light():
    ctx = FakeContext(failing_chars={p.CHAR_FFF3})
    out = run(main.app.add(ctx, {"address": ADDRESS.lower(), "name": "MELK-OA10"}))
    spec = ctx.added[0]
    assert spec["device_class"] == "light" and spec["address"] == ADDRESS
    assert spec["definition"] == {"model": "melk", "char": p.CHAR_FFE1, "order": "rgb"}
    effect = next(e for e in spec["extra"] if e["key"] == "effect")
    assert len(effect["options"]) == 23 and effect["options"][0]["value"] == "static"
    assert next(e for e in spec["extra"] if e["key"] == "color_order")["config"] is True
    assert "נוספה" in out["message"]


def test_a_scan_offers_to_blink_and_add_only_what_is_not_in_the_house():
    out = run(main.app.scan(FakeContext(), {}))
    buttons = [i for b in out["blocks"] if b["type"] == "buttons" for i in b["items"]]
    assert {(b["action"], b["payload"].get("address")) for b in buttons if b["payload"]} == {("identify", ADDRESS), ("add", ADDRESS)}


def test_the_card_lists_only_strips_the_viewer_may_see(monkeypatch):
    seen = [{"id": "dev_1", "name": "סלון", "available": True, "primary": {"state": {"value": True}}},
            {"id": "dev_9", "name": "מנורה של מישהו אחר"}]
    ctx = FakeContext(devices=seen)
    out = run(main.app.strips_card(ctx, {}))
    rows = [b for b in out["blocks"] if b["type"] == "row"]
    assert [r["title"] for r in rows] == ["סלון"] and rows[0]["subtitle"] == "דולקת"


def test_a_strip_that_dropped_off_points_to_reconnecting():
    seen = [{"id": "dev_1", "name": "סלון", "available": False, "primary": {"state": {"value": True}}}]
    out = run(main.app.strips_card(FakeContext(devices=seen), {}))
    row = next(b for b in out["blocks"] if b["type"] == "row")
    assert row["subtitle"].startswith("לא זמינה") and "חיבור מחדש" in row["subtitle"]
