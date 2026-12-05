"""The ELK-BLEDOM protocol: what to write to a lamp, byte for byte.

Pure functions and nothing else — no radio, no house — so every frame can be checked in a test.

A frame is nine bytes: 0x7E, a byte most firmwares ignore, a command, five parameters (unused
ones zero) and 0xEF. The families sold under ELK-BLEDOM, ELK-BLE, ELK-BULB, LEDBLE and MELK all
speak it; they differ in three small ways, which `Model` records:

* which characteristic takes the writes (0xFFF3 on most, 0xFFE1 on some LEDBLE),
* how "on" and "off" are spelled (the second byte 0x00 on most, 0x04 on MELK),
* whether the lamp wants a greeting on each new connection before it listens (MELK does).

What none of them does reliably is say what it is doing, so the house is told what was sent.
"""

from __future__ import annotations

import colorsys
import math
from dataclasses import dataclass, field

SERVICE = "0000fff0-0000-1000-8000-00805f9b34fb"
CHAR_FFF3 = "0000fff3-0000-1000-8000-00805f9b34fb"
CHAR_FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"
#: Tried in this order when a lamp is added; the one that worked is kept with the device.
WRITE_CHARS = (CHAR_FFF3, CHAR_FFE1)

#: What these lamps call themselves. Matched from the start of the name, ignoring case.
NAME_PREFIXES = ("ELK-", "MELK", "LEDBLE")


@dataclass(frozen=True)
class Model:
    key: str
    label: str
    #: 0: "7E 00 04 …", 1: "7E 04 04 …".
    power_style: int = 0
    greeting: tuple[bytes, ...] = field(default_factory=tuple)


MODELS: dict[str, Model] = {
    "elk": Model("elk", "ELK-BLEDOM"),
    "melk": Model("melk", "MELK", power_style=1, greeting=(bytes.fromhex("7e0783"), bytes.fromhex("7e0404"))),
    "ledble": Model("ledble", "LEDBLE"),
    "bulb": Model("bulb", "ELK-BULB"),
}


def model_for(name: str) -> Model:
    """The family, from the name the lamp advertises."""
    upper = (name or "").strip().upper()
    if upper.startswith("MELK"):
        return MODELS["melk"]
    if upper.startswith("LEDBLE"):
        return MODELS["ledble"]
    if upper.startswith("ELK-BULB"):
        return MODELS["bulb"]
    return MODELS["elk"]


def is_elk(name: str) -> bool:
    upper = (name or "").strip().upper()
    return any(upper.startswith(p) for p in NAME_PREFIXES)


# ---------------------------------------------------------------------------
# frames
# ---------------------------------------------------------------------------


def _frame(command: int, *params: int, second: int = 0x00) -> bytes:
    body = [max(0, min(255, int(p))) for p in params][:5]
    body += [0] * (5 - len(body))
    return bytes([0x7E, second, command, *body, 0xEF])


def power(on: bool, model: Model = MODELS["elk"]) -> bytes:
    second = 0x04 if model.power_style == 1 else 0x00
    return _frame(0x04, 0xF0, 0x00, 0x01, 0xFF, second=second) if on else _frame(0x04, 0x00, 0x00, 0x00, 0xFF, second=second)


def brightness(percent: float) -> bytes:
    """0–100. The lamp keeps it apart from the colour, as the house does."""
    return _frame(0x01, round(max(0.0, min(100.0, float(percent)))))


#: The six ways a strip's three channels can be wired. "grb": the strip shows green for the first byte.
COLOR_ORDERS = ("rgb", "rbg", "grb", "gbr", "brg", "bgr")


def color(r: int, g: int, b: int, order: str = "rgb") -> bytes:
    """A solid colour. `order` is how this strip is wired; most are "rgb", some cheap ones are not."""
    order = order if order in COLOR_ORDERS else "rgb"
    channel = {"r": r, "g": g, "b": b}
    first, second, third = (channel[ch] for ch in order)
    return _frame(0x05, 0x03, first, second, third)


def effect(code: int) -> bytes:
    return _frame(0x03, code, 0x03)


def speed(percent: float) -> bytes:
    """How fast an effect runs, 0–100."""
    return _frame(0x02, round(max(0.0, min(100.0, float(percent)))))


# ---------------------------------------------------------------------------
# effects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Effect:
    key: str
    code: int
    he: str
    en: str


#: The firmware's built-in programmes, in its own order. "static" is not one of them: it is a solid
#: colour, and choosing it sends the colour again (which is how the lamp leaves a programme).
EFFECTS: tuple[Effect, ...] = (
    Effect("jump_rgb", 0x87, "קפיצה: אדום, ירוק, כחול", "Jump: red, green, blue"),
    Effect("jump_all", 0x88, "קפיצה: כל הצבעים", "Jump: all colours"),
    Effect("fade_rgb", 0x89, "מעבר רך: אדום, ירוק, כחול", "Fade: red, green, blue"),
    Effect("fade_all", 0x8A, "מעבר רך: כל הצבעים", "Fade: all colours"),
    Effect("breathe_red", 0x8B, "נשימה: אדום", "Breathe: red"),
    Effect("breathe_green", 0x8C, "נשימה: ירוק", "Breathe: green"),
    Effect("breathe_blue", 0x8D, "נשימה: כחול", "Breathe: blue"),
    Effect("breathe_yellow", 0x8E, "נשימה: צהוב", "Breathe: yellow"),
    Effect("breathe_cyan", 0x8F, "נשימה: תכלת", "Breathe: cyan"),
    Effect("breathe_magenta", 0x90, "נשימה: סגול", "Breathe: magenta"),
    Effect("breathe_white", 0x91, "נשימה: לבן", "Breathe: white"),
    Effect("fade_red_green", 0x92, "מעבר רך: אדום וירוק", "Fade: red and green"),
    Effect("fade_red_blue", 0x93, "מעבר רך: אדום וכחול", "Fade: red and blue"),
    Effect("fade_green_blue", 0x94, "מעבר רך: ירוק וכחול", "Fade: green and blue"),
    Effect("blink_all", 0x95, "הבהוב: כל הצבעים", "Blink: all colours"),
    Effect("blink_red", 0x96, "הבהוב: אדום", "Blink: red"),
    Effect("blink_green", 0x97, "הבהוב: ירוק", "Blink: green"),
    Effect("blink_blue", 0x98, "הבהוב: כחול", "Blink: blue"),
    Effect("blink_yellow", 0x99, "הבהוב: צהוב", "Blink: yellow"),
    Effect("blink_cyan", 0x9A, "הבהוב: תכלת", "Blink: cyan"),
    Effect("blink_magenta", 0x9B, "הבהוב: סגול", "Blink: magenta"),
    Effect("blink_white", 0x9C, "הבהוב: לבן", "Blink: white"),
)
EFFECT_BY_KEY = {e.key: e for e in EFFECTS}
STATIC = "static"


# ---------------------------------------------------------------------------
# the house's values, in the lamp's terms
# ---------------------------------------------------------------------------


def hs_to_rgb(h: float, s: float) -> tuple[int, int, int]:
    """The house's colour ({h: 0–360, s: 0–100}) at full value: brightness is sent on its own."""
    r, g, b = colorsys.hsv_to_rgb((float(h) % 360) / 360, max(0.0, min(100.0, float(s))) / 100, 1.0)
    return round(r * 255), round(g * 255), round(b * 255)


def kelvin_to_rgb(kelvin: float) -> tuple[int, int, int]:
    """A white of a given temperature, mixed from the three colours (these strips have no white chip).

    Tanner Helland's fit of the black-body curve, scaled so the brightest channel is full — the
    lamp's brightness, not the mix, says how bright.
    """
    t = max(1000.0, min(40000.0, float(kelvin))) / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    rgb = [max(0.0, min(255.0, v)) for v in (r, g, b)]
    top = max(rgb) or 1.0
    return tuple(round(v * 255 / top) for v in rgb)  # type: ignore[return-value]


def frames_for(values: dict, current: dict, model: Model, order: str = "rgb") -> tuple[list[bytes], dict]:
    """What to write for a command, and what the lamp then does.

    The house sends only what changes; `current` is what it shows now. Order matters to the lamp:
    on first, then what it shows (a colour or a programme), then how bright and how fast — a lamp
    that is sent a colour while off ignores it.
    """
    out: list[bytes] = []
    now: dict = {}
    wanted_on = values.get("state")
    if wanted_on is not None and not _truthy(wanted_on):
        # Off is off: whatever else came with it is for the next time it is on, which the house keeps.
        return [power(False, model)], {"state": False}
    if wanted_on is not None:
        out.append(power(True, model))
        now["state"] = True

    if "effect" in values and values["effect"] not in (None, "", STATIC):
        chosen = EFFECT_BY_KEY.get(str(values["effect"]))
        if chosen is None:
            raise ValueError(f"אפקט לא מוכר: {values['effect']}")
        out.append(effect(chosen.code))
        now["effect"] = chosen.key
    else:
        rgb = None
        if "color" in values and isinstance(values["color"], dict):
            rgb = hs_to_rgb(values["color"].get("h", 0), values["color"].get("s", 0))
            now["color"] = values["color"]
        elif "color_temp" in values and values["color_temp"] is not None:
            rgb = kelvin_to_rgb(values["color_temp"])
            now["color_temp"] = values["color_temp"]
        elif values.get("effect") == STATIC:
            # Back to a solid colour: the one it had, or white.
            last = current.get("color")
            rgb = hs_to_rgb(last.get("h", 0), last.get("s", 0)) if isinstance(last, dict) else (255, 255, 255)
        if rgb is not None:
            out.append(color(*rgb, order=order))
            # A colour ends a programme: the lamp shows the colour and nothing else.
            if current.get("effect") not in (None, STATIC) or values.get("effect") == STATIC:
                now["effect"] = STATIC

    if values.get("brightness") is not None:
        out.append(brightness(values["brightness"]))
        now["brightness"] = values["brightness"]
    if values.get("effect_speed") is not None:
        out.append(speed(values["effect_speed"]))
        now["effect_speed"] = values["effect_speed"]
    if values.get("color_order") in COLOR_ORDERS:
        now["color_order"] = values["color_order"]
        # Rewired: the colour it shows is sent again the new way round.
        last = current.get("color")
        if isinstance(last, dict) and "color" not in values and current.get("effect") in (None, STATIC):
            out.append(color(*hs_to_rgb(last.get("h", 0), last.get("s", 0)), order=values["color_order"]))
    return out, now


def _truthy(value) -> bool:
    if isinstance(value, str):
        return value.lower() in ("true", "on", "1", "yes")
    return bool(value)
