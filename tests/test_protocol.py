"""Every frame the strip is sent, byte for byte."""

import pytest

from elk import protocol as p


def hexes(frames):
    return [f.hex() for f in frames]


def test_power_both_spellings():
    assert p.power(True).hex() == "7e0004f00001ff00ef"
    assert p.power(False).hex() == "7e0004000000ff00ef"
    assert p.power(True, p.MODELS["melk"]).hex() == "7e0404f00001ff00ef"
    assert p.power(False, p.MODELS["melk"]).hex() == "7e0404000000ff00ef"


def test_every_frame_is_nine_bytes_and_framed():
    for frame in [p.power(True), p.brightness(55), p.color(1, 2, 3), p.effect(0x87), p.speed(10)]:
        assert len(frame) == 9 and frame[0] == 0x7E and frame[-1] == 0xEF


def test_brightness_and_speed_are_clamped_percent():
    assert p.brightness(55).hex() == "7e000137000000" + "00ef"
    assert p.brightness(250)[3] == 100 and p.brightness(-3)[3] == 0
    assert p.speed(100).hex() == "7e000264000000" + "00ef"


@pytest.mark.parametrize("order, expected", [("rgb", "0a1428"), ("grb", "140a28"), ("bgr", "28140a"), ("nonsense", "0a1428")])
def test_colour_follows_how_the_strip_is_wired(order, expected):
    assert p.color(10, 20, 40, order=order).hex() == "7e000503" + expected + "00ef"


def test_effects_are_the_firmwares_22_programmes():
    assert len(p.EFFECTS) == 22
    assert [e.code for e in p.EFFECTS] == list(range(0x87, 0x9D))
    assert p.effect(0x95).hex() == "7e00039503000000ef"


def test_models_from_the_advertised_name():
    assert p.model_for("MELK-OA10   ").key == "melk"
    assert p.model_for("ELK-BLEDOM0B").key == "elk"
    assert p.model_for("LEDBLE-1234").key == "ledble"
    assert p.model_for("ELK-BULB").key == "bulb"
    assert p.is_elk("elk-bledom") and p.is_elk("MELK") and not p.is_elk("iPhone")


def test_kelvin_is_white_from_three_colours():
    warm, cool = p.kelvin_to_rgb(2700), p.kelvin_to_rgb(6500)
    assert warm[0] == 255 and warm[2] < warm[1] < 255
    assert max(cool) == 255 and min(cool) > 200


def test_off_is_off_and_nothing_else_is_sent():
    frames, now = p.frames_for({"state": False, "brightness": 40}, {}, p.MODELS["elk"])
    assert hexes(frames) == ["7e0004000000ff00ef"] and now == {"state": False}


def test_on_comes_first_then_colour_then_brightness():
    frames, now = p.frames_for({"state": True, "brightness": 50, "color": {"h": 0, "s": 100}}, {}, p.MODELS["elk"])
    assert hexes(frames) == ["7e0004f00001ff00ef", "7e000503ff000000ef", "7e000132000000" + "00ef"]
    assert now == {"state": True, "color": {"h": 0, "s": 100}, "brightness": 50}


def test_a_colour_ends_a_programme():
    frames, now = p.frames_for({"color": {"h": 120, "s": 100}}, {"effect": "fade_all"}, p.MODELS["elk"])
    assert hexes(frames) == ["7e00050300ff0000ef"] and now["effect"] == "static"


def test_choosing_an_effect_and_its_speed():
    frames, now = p.frames_for({"effect": "blink_red", "effect_speed": 80}, {}, p.MODELS["elk"])
    assert hexes(frames) == ["7e00039603000000ef", "7e000250000000" + "00ef"]
    assert now == {"effect": "blink_red", "effect_speed": 80}


def test_static_brings_back_the_colour_it_had():
    frames, now = p.frames_for({"effect": "static"}, {"effect": "jump_all", "color": {"h": 240, "s": 100}}, p.MODELS["elk"])
    assert hexes(frames) == ["7e0005030000ff00ef"] and now == {"effect": "static"}


def test_white_tone_is_sent_as_a_colour():
    frames, now = p.frames_for({"color_temp": 2700}, {}, p.MODELS["elk"], order="rgb")
    assert frames[0][2:4] == bytes([0x05, 0x03]) and now == {"color_temp": 2700}


def test_rewiring_sends_the_colour_again_the_new_way_round():
    frames, now = p.frames_for({"color_order": "grb"}, {"color": {"h": 0, "s": 100}}, p.MODELS["elk"])
    assert hexes(frames) == ["7e00050300ff0000ef"] and now == {"color_order": "grb"}


def test_an_unknown_effect_is_refused():
    with pytest.raises(ValueError):
        p.frames_for({"effect": "disco"}, {}, p.MODELS["elk"])
