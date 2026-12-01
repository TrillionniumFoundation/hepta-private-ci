"""DRAFT deterministic public inputs for the two complete six-tick cases.
This module is authored, not executed. It contains no model, DP or random draw.
make_case returns original bytes; a future reviewed owner must persist them
create-only and bind all whole hashes before starting any numerical consumer.
"""
from fractions import Fraction
from hashlib import sha256
import json
import struct

CASE_NAMES = ("grid_complete_33", "nongrid_weighted_alias_complete")
CONTROLLER_OFFSET = 52860
INITIAL_CAPSULE_BYTES = 52894
ROOT_WORD_BYTES = 272


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def exact_word(value):
    """Encode only exactly representable dyadics. Never silently round."""
    if value in ("+0", "0", 0):
        return 0
    if value == "-0":
        return 1 << 63
    q = Fraction(value)
    negative = q < 0
    numerator = abs(q.numerator)
    denominator = q.denominator
    if not numerator:
        return 0
    if denominator & (denominator - 1):
        raise ValueError("PUBLIC_NON_DYADIC")
    exponent = -(denominator.bit_length() - 1)
    while numerator & 1 == 0:
        numerator >>= 1
        exponent += 1
    width = numerator.bit_length()
    top = exponent + width - 1
    sign = int(negative) << 63
    if top > 1023:
        raise ValueError("PUBLIC_WORD_OVERFLOW")
    if top >= -1022:
        if width > 53:
            raise ValueError("PUBLIC_WORD_WOULD_REQUIRE_ROUNDING")
        significand = numerator << (53 - width)
        return sign | ((top + 1023) << 52) | (significand - (1 << 52))
    shift = exponent + 1074
    if shift < 0:
        raise ValueError("PUBLIC_WORD_BELOW_SUBNORMAL_GRID")
    significand = numerator << shift
    if significand >= 1 << 52:
        raise ValueError("PUBLIC_SUBNORMAL_ENCODING")
    return sign | significand


def put_word(out, value):
    out.extend(struct.pack("<Q", exact_word(value)))


def definition(case_name):
    if case_name not in CASE_NAMES:
        raise ValueError("UNDECLARED_PUBLIC_CASE")
    coordinates = [str(Fraction(i - 15, 16)) for i in range(31)] + ["-1", "1"]
    common = {
        "case": case_name, "coordinates": coordinates, "prior_distance": "1/8",
        "failure": "1/4", "positive_indices": list(range(16, 31)) + [32],
    }
    if case_name == CASE_NAMES[0]:
        common.update(
            duration=["1/2", "1", "3/2", "1/2", "1", "3/2"],
            drive=[0, 1, -1, 0, 1, -1],
            reliability=["1/2", "3/4", "1", "3/4", "1/2", "1"],
            read_price=["1/64", "2/64", "1/64", "3/64", "2/64", "1/64"],
            read_delay=[1, 2, 1, 2, 1, 1], latency="1/32", repair="2/64",
            confusion=["3/4", "1/4", "1/4", "3/4"],
            table_formula="half at(i+s)%33 and half at(i+s+1)%33",
            shifts=[1, 2, 3, 1, 2, 3],
            mass=["1/64"] * 32 + ["1/2"], b="1",
        )
    else:
        common.update(
            duration=["1"] * 6, drive=[0, 1, 0, -1, 0, 0],
            reliability=["1", "1/2", "1", "1/2", "1", "1"],
            read_price=["1", "1/1152921504606846976", "0",
                        "1/1152921504606846976", "1/2", "1/1152921504606846976"],
            read_delay=[1, 2, 1, 2, 1, 2], latency="+0",
            repair="1/1152921504606846976", confusion=["1", "0", "0", "1"],
            table_formula="slot0 diagonal row0=1-2^-40; slots1/3 swap0,32; othersI",
            mass=["1/2"] + ["0"] * 31 + ["1/4"], b="1",
        )
    return common


def table(case_name, tick):
    if tick not in range(6):
        raise ValueError("PUBLIC_TICK")
    result = ["0"] * (33 * 33)
    if case_name == CASE_NAMES[0]:
        shift = (1, 2, 3, 1, 2, 3)[tick]
        for i in range(33):
            result[33 * i + (i + shift) % 33] = "1/2"
            result[33 * i + (i + shift + 1) % 33] = "1/2"
    elif case_name == CASE_NAMES[1]:
        for i in range(33):
            j = 32 - i if tick in (1, 3) and i in (0, 32) else i
            result[33 * i + j] = (
                "1099511627775/1099511627776" if tick == 0 and i == 0 else "1"
            )
    else:
        raise ValueError("UNDECLARED_PUBLIC_CASE")
    return result


def initial_controller():
    return {
        "tick": 0, "budget": 3, "broken": False, "pending": None,
        "last_symbol": 0, "last_reliability": "1/2", "elapsed": "+0",
        "charges": "+0", "terminal": False, "submitted": None, "history": [],
    }


def controller_bytes(c):
    """Wire encoder only; the typed Rust decoder is still required."""
    if len(c["history"]) > 3:
        raise ValueError("PUBLIC_HISTORY_CAP")
    pending = c["pending"]
    out = bytearray()
    out.extend(bytes((c["tick"], c["budget"], int(c["broken"]), int(pending is not None),
                      255 if pending is None else pending[0],
                      255 if pending is None else pending[1],
                      c["last_symbol"] & 255)))
    for name in ("last_reliability", "elapsed", "charges"):
        put_word(out, c[name])
    out.extend(bytes((int(c["terminal"]), 255 if c["submitted"] is None else c["submitted"],
                      len(c["history"]))))
    for h in c["history"]:
        out.extend(bytes((h["source_tick"], h["observation_tick"], h["value"])))
        put_word(out, h["reliability"])
    return bytes(out)


def make_case(case_name):
    """No IO or scientific evaluation. Public byte construction only."""
    d = definition(case_name)
    c = initial_controller()
    model = canonical({
        "schema": "hepta33-synthetic-stored-law-definition-v1", "case": case_name,
        "coordinates": d["coordinates"], "confusion": d["confusion"],
        "transition_formula": d["table_formula"],
        "shifts": d.get("shifts"), "original_checkpoint": False,
    })
    public = canonical({k: d[k] for k in (
        "case", "prior_distance", "failure", "duration", "drive", "reliability",
        "read_price", "read_delay", "latency", "repair")})
    state = canonical(c)
    original_pins = [sha256(x).digest() for x in (model, public, state)]
    out = bytearray(b"H33CAP1\n")
    for value in original_pins:
        out.extend(value)
    for value in d["coordinates"] + d["confusion"]:
        put_word(out, value)
    for tick in range(6):
        put_word(out, d["duration"][tick])
        out.extend(struct.pack("<b", d["drive"][tick]))
        put_word(out, d["reliability"][tick])
        put_word(out, d["read_price"][tick])
        out.append(d["read_delay"][tick])
        for value in table(case_name, tick):
            put_word(out, value)
    for name in ("prior_distance", "latency", "repair", "failure"):
        put_word(out, d[name])
    if len(out) != CONTROLLER_OFFSET:
        raise ValueError("PUBLIC_CONTROLLER_OFFSET")
    out.extend(controller_bytes(c))
    if len(out) != INITIAL_CAPSULE_BYTES:
        raise ValueError("PUBLIC_CAPSULE_BYTES")
    root = bytearray()
    for value in d["mass"] + [d["b"]]:
        put_word(root, value)
    if len(root) != ROOT_WORD_BYTES:
        raise ValueError("PUBLIC_ROOT_BYTES")
    files = {
        "CAPSULE.bin": bytes(out), "ROOT_WORDS.bin": bytes(root),
        "MODEL_DEFINITION.json": model, "PUBLIC_DEFINITION.json": public,
        "INITIAL_CONTROLLER.json": state,
    }
    manifest = {
        "schema": "hepta33-two-public-law-original-bytes-v1",
        "case": case_name, "files": {k: pin(v) for k, v in files.items()},
        "synthetic_only": True, "source_pins": [v.hex() for v in original_pins],
        "original_checkpoint_or_quality_authority": False,
        "numeric_evaluations_used_to_construct_input": 0,
        "construction_cost": "Must be observed by the future owner; not assumed zero.",
    }
    return {**files, "INPUT_MANIFEST.json": canonical(manifest)}
