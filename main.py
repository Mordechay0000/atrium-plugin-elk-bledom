"""ELK-BLEDOM / MELK LED strips for Atrium.

A strip becomes an ordinary light in the house — on and off, brightness, colour, white tone, the
firmware's 22 programmes and their speed — so schedules, scenes, Shabbat plans, permissions and
every card treat it like any other lamp.

Three things happen here, and the house decides who may do each:

* **Adding a strip** (the card's buttons): a person scans, makes a strip blink to know which one
  it is, and adds it. The house lets only someone who may add devices do that, and that person
  owns the strip.
* **A command** (from a card, a schedule, the assistant…) has already passed the house's
  permissions when it arrives here; it comes with a ticket for that strip's radio alone.
* **The radio** is the house's: this process never touches Bluetooth itself.
"""

from __future__ import annotations

import asyncio
from typing import Any

from atrium_sdk import AtriumError, Command, Context, Integration, action
from elk import protocol as p


def _native(address: str) -> str:
    return "elk_" + address.replace(":", "").lower()


def device_spec(address: str, name: str, model: p.Model, char: str, order: str = "rgb") -> dict[str, Any]:
    """The strip, as the house is told about it: a light, plus its programmes, their speed and its wiring."""
    return {
        "native_id": _native(address),
        "name": name,
        "device_class": "light",
        "values": ["state", "brightness", "color", "color_temp"],
        "address": address,
        "manufacturer": "ELK",
        "model": model.label,
        "model_id": model.key,
        "protocol": "ble",
        "definition": {"model": model.key, "char": char, "order": order},
        "extra": [
            {
                "key": "effect",
                "kind": "select",
                "label": {"he": "אפקט", "en": "Effect"},
                "icon": "sparkle",
                "options": [{"value": p.STATIC, "label": {"he": "צבע קבוע", "en": "Solid colour"}}]
                + [{"value": e.key, "label": {"he": e.he, "en": e.en}} for e in p.EFFECTS],
            },
            {
                "key": "effect_speed",
                "kind": "number",
                "label": {"he": "מהירות האפקט", "en": "Effect speed"},
                "min": 0,
                "max": 100,
                "step": 1,
                "unit": "%",
                "icon": "gauge",
            },
            {
                "key": "color_order",
                "kind": "select",
                "config": True,
                "label": {"he": "סדר הצבעים ברצועה", "en": "Strip colour order"},
                "options": [{"value": o, "label": o.upper()} for o in p.COLOR_ORDERS],
            },
        ],
    }


def _button(label: str, action: str, payload: dict[str, Any] | None = None, *, icon: str = "", kind: str = "") -> dict:
    return {"label": label, "action": action, "payload": payload or {}, "icon": icon, "kind": kind}


async def _find_char(ctx: Context, address: str, model: p.Model) -> str:
    """The characteristic this strip takes writes on — tried, not guessed."""
    last: AtriumError | None = None
    for char in p.WRITE_CHARS:
        try:
            await ctx.ble_write(address, char, p.power(True, model), on_connect=list(model.greeting))
            return char
        except AtriumError as err:
            if err.forbidden:
                raise
            last = err
    raise last or AtriumError(503, "הרצועה לא קיבלה פקודה")


class ElkStrips(Integration):
    """The integration: the base every Atrium integration inherits, with the strips' own parts."""

    #: How long a strip keeps its connection after the last command. A slider sends many in a row.
    keep_seconds: float = 30.0

    async def setup(self, ctx: Context) -> None:
        self.keep_seconds = float(self.config.get("keep_seconds") or 30)

    # ---------------------------------------------------------------------------
    # commands — already permitted by the house
    # ---------------------------------------------------------------------------

    async def handle_command(self, ctx: Context, cmd: Command) -> dict[str, Any]:
        model = p.MODELS.get(str(cmd.definition.get("model") or ""), p.MODELS["elk"])
        order = str(cmd.values.get("color_order") or cmd.current.get("color_order") or cmd.definition.get("order") or "rgb")
        char = str(cmd.definition.get("char") or p.CHAR_FFF3)
        frames, now = p.frames_for(cmd.values, cmd.current, model, order)
        for frame in frames:
            await ctx.ble_write(
                cmd.address, char, frame, ticket=cmd.ticket, keep_seconds=self.keep_seconds, on_connect=list(model.greeting)
            )
        # The strip says nothing back: what was sent is what it does. And every write went through,
        # so it is there — a strip the house had marked unavailable is marked available again.
        return {"state": now, "available": True}

    async def handle_removed(self, ctx: Context, native_id: str) -> None:
        return None

    # ---------------------------------------------------------------------------
    # the card, and adding a strip from it
    # ---------------------------------------------------------------------------

    async def _strips(self, ctx: Context) -> list[dict[str, Any]]:
        """This integration's strips that the person looking may see — the house's permissions, not ours."""
        mine = {d["id"] for d in await self.own.my_devices()}
        return [d for d in await ctx.devices() if d.get("id") in mine]

    @action("strips")
    async def strips_card(self, ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
        blocks: list[dict[str, Any]] = [{"type": "heading", "text": "רצועות לד בבלוטות׳"}]
        try:
            strips = await self._strips(ctx)
        except AtriumError as err:
            return {"blocks": [{"type": "text", "text": f"לא הצלחנו לקרוא את הרצועות: {err.detail}"}]}
        if not strips:
            blocks.append({"type": "text", "text": "עוד לא נוספו רצועות. לחצו ״חיפוש רצועות״ כשהרצועה מחוברת לחשמל וקרובה לבית."})
        for d in strips:
            on = bool(((d.get("primary") or {}).get("state") or {}).get("value"))
            if d.get("available", True):
                subtitle = "דולקת" if on else "כבויה"
            else:
                # The strip says nothing when it comes back, so the house cannot notice by itself.
                subtitle = "לא זמינה · כשהיא מחוברת לחשמל, לחצו ״ניסיון חיבור מחדש״ בדף המכשיר"
            blocks.append({"type": "row", "title": d.get("name", ""), "subtitle": subtitle})
        blocks.append({"type": "buttons", "items": [_button("חיפוש רצועות", "scan", icon="search", kind="primary")]})
        return {"blocks": blocks}

    @action("scan")
    async def scan(self, ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            found = [f for f in await ctx.ble_scan(seconds=float(payload.get("seconds") or 6)) if p.is_elk(f.get("name", ""))]
        except AtriumError as err:
            return {"blocks": [{"type": "text", "text": str(err.detail)}, {"type": "buttons", "items": [_button("חזרה", "strips")]}]}
        blocks: list[dict[str, Any]] = [{"type": "heading", "text": "רצועות שנמצאו"}]
        if not found:
            blocks.append({"type": "text", "text": "לא נמצאה רצועה. ודאו שהיא מחוברת לחשמל, שאף טלפון לא מחובר אליה עכשיו (האפליקציה של הרצועה תופסת אותה), ונסו שוב."})
        for f in found:
            model = p.model_for(f.get("name", ""))
            signal = f.get("rssi")
            if f.get("added"):
                blocks.append({"type": "row", "title": f"{f.get('name') or f['address']}", "subtitle": f"כבר בבית: {f.get('device_name')}"})
                continue
            blocks.append({"type": "row", "title": f.get("name") or f["address"], "subtitle": f"{model.label} · {f['address']}" + (f" · אות {signal}" if signal is not None else "")})
            blocks.append({
                "type": "buttons",
                "items": [
                    _button("הבהוב לזיהוי", "identify", {"address": f["address"], "name": f.get("name", "")}, icon="bulb"),
                    _button("הוספה", "add", {"address": f["address"], "name": f.get("name", "")}, icon="plus", kind="primary"),
                ],
            })
        blocks.append({"type": "buttons", "items": [_button("חיפוש שוב", "scan", icon="refresh"), _button("חזרה", "strips")]})
        return {"blocks": blocks}

    @action("identify")
    async def identify(self, ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
        """Blink, so the person standing in the room knows which strip this is."""
        address = str(payload.get("address") or "")
        model = p.model_for(str(payload.get("name") or ""))
        try:
            char = await _find_char(ctx, address, model)
            for _ in range(3):
                await ctx.ble_write(address, char, p.power(False, model))
                await asyncio.sleep(0.45)
                await ctx.ble_write(address, char, p.power(True, model))
                await asyncio.sleep(0.45)
        except AtriumError as err:
            return {"message": str(err.detail)}
        return {"message": "הרצועה הבהבה שלוש פעמים"}

    @action("add")
    async def add(self, ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
        address = str(payload.get("address") or "").upper()
        advertised = str(payload.get("name") or "")
        model = p.model_for(advertised)
        try:
            char = await _find_char(ctx, address, model)
            name = str(payload.get("label") or "").strip() or f"רצועת לד {address[-5:].replace(':', '')}"
            made = await ctx.add_device(device_spec(address, name, model, char))
        except AtriumError as err:
            return {"message": str(err.detail)}
        result = await self.strips_card(ctx, {})
        return {**result, "message": f"״{made.get('name', name)}״ נוספה. אפשר לשנות את שמה ואת החדר שלה בדף המכשיר."}


app = ElkStrips()

if __name__ == "__main__":
    app.run()
