"""Source-only DRAFT: original JSON bytes -> bounded own-law word capsule.

No imports of planning/run_head_edit, no NumPy, no files/network/model/DP calls.
Expected pins come from a separately frozen trusted controller. This module
does not authorize arbitrary supplied checkpoints. No CLI or control exists.
"""
import gzip
import hashlib
import io
import json
import struct

MAGIC = b"H33CAP1\n"
MAX_MODEL_ZIP = 2 * 1024 * 1024
MAX_MODEL_JSON = 4 * 1024 * 1024
MAX_PUBLIC = 65536
MAX_STATE = 65536
MAX_TABLES = 1024
ABS = (1 << 63) - 1
EXP = 0x7FF0000000000000
SIGN = 1 << 63


class CapsuleRefusal(ValueError):
    pass


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _admit_bytes(role, data, expected, cap):
    if type(data) is not bytes or len(data) > cap or pin(data) != expected:
        raise CapsuleRefusal("WHOLE_INPUT_PIN:" + role)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise CapsuleRefusal("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _json(data):
    def bad_constant(_):
        raise CapsuleRefusal("NONFINITE_JSON")
    return json.loads(data.decode("utf8"), object_pairs_hook=_pairs,
                      parse_constant=bad_constant)


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise CapsuleRefusal("INTEGER:" + name)
    return value


def _word(value):
    if type(value) not in (int, float):
        raise CapsuleRefusal("SCALAR_TYPE")
    try:
        word = struct.unpack("<Q", struct.pack("<d", value))[0]
    except (OverflowError, struct.error):
        raise CapsuleRefusal("SCALAR_ENCODING")
    if word & EXP == EXP:
        raise CapsuleRefusal("NONFINITE_SCALAR")
    return word


def _key(word):
    if word & ABS == 0:
        return SIGN
    return (~word & ((1 << 64) - 1)) if word & SIGN else word | SIGN


def _bounded_word(value, low, high=None, strict_low=False):
    word = _word(value)
    lower = _key(_word(low))
    if _key(word) < lower or (strict_low and _key(word) == lower):
        raise CapsuleRefusal("SCALAR_LOWER_RANGE")
    if high is not None and _key(word) > _key(_word(high)):
        raise CapsuleRefusal("SCALAR_UPPER_RANGE")
    return word


def _list(value, count, name):
    if type(value) is not list or len(value) != count:
        raise CapsuleRefusal("LIST:" + name)
    return value


def make_capsule(model_gzip, public_json, state_json, expected, work):
    """Authenticate 3 original/provenance-bound bytes, select own-law fields.

    model_gzip is the original model gzip. The other two byte objects must have
    separately authenticated provenance if projected from a retained graph.
    Full JSON parsing is not a claim that unused model fields were never read.
    No truth asset or old Python bootstrap is loaded; no H/Q/teacher is used.
    """
    if work or set(expected) != {"model", "public", "state"}:
        raise CapsuleRefusal("FRESH_WORK_AND_EXACT_ROLES")
    work.update(inputs_authenticated=0, selected_table_words=0,
                capsule_returned=False, science_authority=False)
    for role, data, cap in (("model", model_gzip, MAX_MODEL_ZIP),
                            ("public", public_json, MAX_PUBLIC),
                            ("state", state_json, MAX_STATE)):
        _admit_bytes(role, data, expected[role], cap)
        work["inputs_authenticated"] += 1
    with gzip.GzipFile(fileobj=io.BytesIO(model_gzip), mode="rb") as stream:
        decoded = stream.read(MAX_MODEL_JSON + 1)
    if len(decoded) > MAX_MODEL_JSON:
        raise CapsuleRefusal("MODEL_DECOMPRESSION_CAP")
    model, public, state = _json(decoded), _json(public_json), _json(state_json)
    if (model["schema"] != "joint-policy-v1" or model["family"] != "renewal"
            or model["n_grid"] != 31 or type(model["n_grid"]) is not int
            or model["public_dimensions"] != 43
            or model["head_dimensions"] != [85, 48, 4]):
        raise CapsuleRefusal("MODEL_INTERFACE")
    coords = [_word(x) for x in _list(model["coordinates"], 33, "coordinates")]
    confusion = [_bounded_word(x, 0) for row in _list(model["confusion"], 2, "confusion")
                 for x in _list(row, 2, "confusion_row")]
    rows = model["core"]["tables"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_TABLES:
        raise CapsuleRefusal("TABLE_COUNT")
    tables = {}
    for row in rows:
        key = (_word(row["dt"]), _integer(row["drive"], -1, 1, "table_drive"))
        if key in tables:
            raise CapsuleRefusal("DUPLICATE_TABLE_KEY")
        tables[key] = row["matrix"]
    if (public["schema"] != "joint-current-at-due-fixed-deadline-v1"
            or public["deadline"] != 6 or public["target_tick"] != 6
            or public["initial_budget"] != 3):
        raise CapsuleRefusal("PUBLIC_INTERFACE")
    # The actual source validates packet paths/digests for Owner. This reader
    # does not open packets or replace Owner; their full bytes remain hash-bound.
    for name in ("duration", "drive", "reliability", "read_price", "read_delay"):
        _list(public[name], 6, name)
    prior = _word(public["prior_distance"])
    if prior not in {_word(0.125), _word(0.375), _word(0.75)}:
        raise CapsuleRefusal("PRIOR_DISTANCE")
    latency = _bounded_word(public["latency_price"], 0)
    repair = _bounded_word(public["repair_price"], 0)
    failure = _bounded_word(public["failure_probability"], 0, 1)
    slots = []
    for t in range(6):
        dt = _bounded_word(public["duration"][t], 0, 2, strict_low=True)
        drive = _integer(public["drive"][t], -1, 1, "drive")
        reliability = _bounded_word(public["reliability"][t], 0.5, 1)
        price = _bounded_word(public["read_price"][t], 0)
        delay = _integer(public["read_delay"][t], 1, 2, "delay")
        raw = _list(tables[(dt, drive)], 33, "transition")
        matrix = []
        for row in raw:
            for x in _list(row, 33, "transition_row"):
                matrix.append(_bounded_word(x, 0))
                work["selected_table_words"] += 1
        slots.append((dt, drive, reliability, price, delay, matrix))
    tick = _integer(state["tick"], 0, 6, "tick")
    budget = _integer(state["budget"], 0, 3, "budget")
    if type(state["broken"]) is not bool or type(state["terminal"]) is not bool:
        raise CapsuleRefusal("BOOLEAN_STATE")
    broken, terminal = state["broken"], state["terminal"]
    pending = state["pending"]
    present, source, due = 0, 255, 255
    if pending is not None:
        source = _integer(pending["source_tick"], 0, 5, "pending_source")
        due = _integer(pending["due_tick"], 1, 6, "pending_due")
        if not source < tick < due or source + public["read_delay"][source] != due:
            raise CapsuleRefusal("PENDING_TIMING")
        if broken or terminal:
            raise CapsuleRefusal("BROKEN_OR_TERMINAL_PENDING")
        present = 1
    last_symbol = _integer(state["last_symbol"], -1, 1, "last_symbol")
    last_rel = _bounded_word(state["last_reliability"], 0.5, 1)
    elapsed = _bounded_word(state["elapsed"], 0)
    charges = _bounded_word(state["charges"], 0)
    submitted = state["submitted"]
    if submitted is not None:
        _integer(submitted, 0, 1, "submitted")
    if not terminal and submitted is not None:
        raise CapsuleRefusal("EARLY_SUBMITTED")
    history = state["history"]
    if type(history) is not list or len(history) > 3:
        raise CapsuleRefusal("HISTORY_COUNT")
    records, previous_tick = [], 0
    for item in history:
        a = _integer(item["source_tick"], 0, 5, "history_source")
        t = _integer(item["observation_tick"], 1, tick, "history_observation_tick")
        y = _integer(item["observation"], 0, 1, "observation")
        r = _bounded_word(item["reliability"], 0.5, 1)
        if not previous_tick < t or a + public["read_delay"][a] != t:
            raise CapsuleRefusal("HISTORY_TIMING")
        if r != slots[t - 1][2]:
            raise CapsuleRefusal("COMPLETION_RELIABILITY")
        records.append((a, t, y, r))
        previous_tick = t
    expected_last = (2 * records[-1][2] - 1, records[-1][3]) if records else (0, _word(0.5))
    if (last_symbol, last_rel) != expected_last:
        raise CapsuleRefusal("LAST_OBSERVATION_FIELDS")
    output = bytearray(MAGIC)
    for role in ("model", "public", "state"):
        output.extend(bytes.fromhex(expected[role]["sha256"]))
    for word in coords + confusion:
        output.extend(struct.pack("<Q", word))
    for dt, drive, rel, price, delay, matrix in slots:
        output.extend(struct.pack("<QbQQB", dt, drive, rel, price, delay))
        output.extend(struct.pack("<1089Q", *matrix))
    output.extend(struct.pack("<4Q", prior, latency, repair, failure))
    output.extend(struct.pack("<BBBBBBb", tick, budget, broken, present, source, due, last_symbol))
    output.extend(struct.pack("<3Q", last_rel, elapsed, charges))
    output.extend(struct.pack("<BbB", terminal, -1 if submitted is None else submitted, len(records)))
    for row in records:
        output.extend(struct.pack("<BBBQ", *row))
    capsule = bytes(output)
    # Row stochasticity/tolerance, path reachability, emissions, fee arithmetic,
    # exact mass, native parsing and downstream compilation remain unqualified.
    metadata = {"schema": "hepta-own-law33-capsule-draft-v1",
                           "pin": pin(capsule), "inputs": expected,
                           "derived_numeric_arrays": 0, "neural_forward_calls": 0,
                           "dp_calls": 0, "row_sum_tolerance_certified": False,
                           "state_reachability_certified": False,
                           "source_f64_parser_qualified": False,
                           "execution_or_quality_authority": False,
                           "public_owner_packet_validation_performed": False}
    work["capsule_bytes"] = len(capsule)
    work["capsule_returned"] = True
    return capsule, metadata
