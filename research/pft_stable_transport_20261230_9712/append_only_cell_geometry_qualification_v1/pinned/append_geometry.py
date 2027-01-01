"""Append-only Q16 closed-ball geometry. Prepared objects have no authority.

No model, F32 decoding, gate query, storage, network, runtime owner, or execution
occurs at import. This reference does not implement a deployed Cell ABI.
"""
import hashlib
import json
import re

DIM = 128
COORD = 1 << 24
MAX_RADIUS = 1 << 57
HIA_RADIUS_CAP = 1 << 55
MAX_CELLS = 64
MAX_ADDITIONS = 2
MAX_BYTES = 262144
MAX_GENERATION = (1 << 64) - 1
MAX_OPERATIONS = 1200000
MAX_INTERMEDIATE_BITS = 128
STATE_SCHEMA = "pft.append-only-q16-state.v1"
REQUEST_SCHEMA = "pft.append-only-q16-request.v1"
PROPOSAL_SCHEMA = "pft.append-only-q16-proposal.v1"


class GeometryError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise GeometryError(code)


def fields(value, names):
    need(type(value) is dict and set(value) == set(names), "FIELDS")


def digest(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
         and value != "0" * 64, "DIGEST")


def identifier(value):
    need(type(value) is str
         and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", value), "ID")


def integer(value, low, high):
    need(type(value) is int and low <= value <= high, "INTEGER_RANGE")
    return value


def decimal(value, high):
    need(type(value) is str and len(value) <= 20
         and re.fullmatch("0|[1-9][0-9]*", value), "DECIMAL")
    return integer(int(value), 0, high)


def object_pairs(items):
    need(len(items) <= 16, "OBJECT_CAP")
    out = {}
    for key, value in items:
        need(key not in out, "DUPLICATE_KEY")
        out[key] = value
    return out


def json_integer(value):
    need(len(value) <= 21, "JSON_INTEGER_CAP")
    return int(value)


def reject_noninteger(_):
    raise GeometryError("JSON_NONINTEGER")


def load(raw):
    need(type(raw) is bytes and len(raw) <= MAX_BYTES, "INPUT_BYTES")
    try:
        value = json.loads(raw.decode("ascii"), object_pairs_hook=object_pairs,
                           parse_int=json_integer, parse_float=reject_noninteger,
                           parse_constant=reject_noninteger)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise GeometryError("JSON_PARSE") from error
    stack = [(value, 0)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        need(nodes <= 10000 and depth <= 8, "JSON_STRUCTURE_CAP")
        if type(item) is dict:
            for key, entry in item.items():
                need(type(key) is str and len(key) <= 64 and key.isascii(), "KEY")
                stack.append((entry, depth + 1))
        elif type(item) is list:
            need(len(item) <= 128, "ARRAY_CAP")
            stack.extend((entry, depth + 1) for entry in item)
        elif type(item) is str:
            need(len(item) <= 256 and item.isascii(), "STRING_CAP")
        else:
            need(item is None or type(item) in (int, bool), "JSON_TYPE")
    return value


def encoded(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= MAX_BYTES, "OUTPUT_BYTES")
    return raw


def state_id(value):
    return hashlib.sha256(b"pft.append-only-q16-state.v1\0" + encoded(value)).hexdigest()


def begin(trace):
    need(type(trace) is dict and not trace, "EMPTY_TRACE_REQUIRED")
    trace.update(status="entered", operations_attempted=0, operations_admitted=0,
                 operations_returned=0, operations_validated=0, by_operation={},
                 maximum_result_bits=0, distance_calls=0, separation_calls=0,
                 binary_iterations=0, public_returned=0, model_calls=0,
                 gate_queries=0, owner_CAS_calls=0)


def op(trace, name, a, b):
    trace["operations_attempted"] += 1
    need(trace["operations_admitted"] < MAX_OPERATIONS, "OPERATION_CAP")
    trace["operations_admitted"] += 1
    if name == "add":
        value = a + b
    elif name == "sub":
        value = a - b
    elif name == "mul":
        value = a * b
    elif name == "div":
        need(b > 0, "POSITIVE_DIVISOR")
        value = a // b
    elif name == "gt":
        value = a > b
    elif name == "lt":
        value = a < b
    else:
        raise GeometryError("OPERATION_NAME")
    trace["operations_returned"] += 1
    bits = abs(value).bit_length()
    trace["maximum_result_bits"] = max(trace["maximum_result_bits"], bits)
    need(bits <= MAX_INTERMEDIATE_BITS, "INTEGER_BIT_CAP")
    trace["operations_validated"] += 1
    trace["by_operation"][name] = trace["by_operation"].get(name, 0) + 1
    return value


def distance(left, right, trace):
    trace["distance_calls"] += 1
    total = 0
    for a, b in zip(left, right):
        delta = op(trace, "sub", a, b)
        total = op(trace, "add", total, op(trace, "mul", delta, delta))
    return total


def separated(d, r, s, trace):
    trace["separation_calls"] += 1
    total = op(trace, "add", r, s)
    if not op(trace, "gt", d, total):
        return False
    gap = op(trace, "sub", d, total)
    left = op(trace, "mul", gap, gap)
    right = op(trace, "mul", 4, op(trace, "mul", r, s))
    return op(trace, "gt", left, right)


def validate_cell(value):
    fields(value, ("id", "center", "radius_sq", "patch"))
    identifier(value["id"])
    need(type(value["center"]) is list and len(value["center"]) == DIM, "CENTER_DIM")
    for coordinate in value["center"]:
        integer(coordinate, -COORD, COORD)
    radius = decimal(value["radius_sq"], MAX_RADIUS)
    fields(value["patch"], ("bytes", "sha256"))
    need(type(value["patch"]["bytes"]) is int and value["patch"]["bytes"] == 1536,
         "PATCH_SIZE")
    digest(value["patch"]["sha256"])
    return radius


def read_state(raw, trace):
    value = load(raw)
    fields(value, ("schema", "context_id", "generation", "cells"))
    need(value["schema"] == STATE_SCHEMA, "STATE_SCHEMA")
    digest(value["context_id"])
    generation = decimal(value["generation"], MAX_GENERATION)
    need(type(value["cells"]) is list and 1 <= len(value["cells"]) <= MAX_CELLS,
         "NONEMPTY_STATE_CAP")
    radii, ids = [], set()
    for entry in value["cells"]:
        radii.append(validate_cell(entry))
        need(entry["id"] not in ids, "DUPLICATE_CELL_ID")
        ids.add(entry["id"])
    for i in range(len(radii)):
        for j in range(i + 1, len(radii)):
            d = distance(value["cells"][i]["center"], value["cells"][j]["center"], trace)
            need(separated(d, radii[i], radii[j], trace), "OLD_REAL_SUPPORTS_OVERLAP")
    return value, radii, generation, state_id(value)


def all_separated(distances, radii, radius, trace):
    for d, old_radius in zip(distances, radii):
        if not separated(d, old_radius, radius, trace):
            return False
    return True


def finish(payload, trace):
    payload["trace"] = trace
    trace["status"] = "prepared"
    encoded(payload)
    trace["public_returned"] = 1
    return payload


def public_failure(trace, error):
    trace["status"] = "failed"
    trace["public_returned"] = 0
    trace["error_type"] = type(error).__name__
    trace["error"] = str(error)[:128]


def propose(state_raw, request_raw, trace):
    """Prepare one radius. Does not mutate a runtime or commit a successor."""
    begin(trace)
    try:
        state, radii, generation, predecessor = read_state(state_raw, trace)
        need(len(radii) < MAX_CELLS, "STATE_FULL")
        request = load(request_raw)
        fields(request, ("schema", "context_id", "id", "center", "patch", "mode"))
        need(request["schema"] == REQUEST_SCHEMA, "REQUEST_SCHEMA")
        need(request["context_id"] == state["context_id"], "CONTEXT_MISMATCH")
        need(request["mode"] in ("zero", "max_real"), "RADIUS_MODE")
        candidate = dict(id=request["id"], center=request["center"], radius_sq="0",
                         patch=request["patch"])
        validate_cell(candidate)
        need(candidate["id"] not in {entry["id"] for entry in state["cells"]},
             "EXISTING_CELL_ID")
        distances, upper = [], None
        for entry, radius in zip(state["cells"], radii):
            d = distance(candidate["center"], entry["center"], trace)
            distances.append(d)
            need(op(trace, "gt", d, radius), "CENTER_IN_OLD_CLOSED_SUPPORT")
            gap = op(trace, "sub", d, radius)
            if upper is None or op(trace, "lt", gap, upper):
                upper = gap
        radius, blocker = 0, None
        if request["mode"] == "max_real":
            low, high = 0, upper
            for _ in range(57):
                if not op(trace, "gt", op(trace, "sub", high, low), 1):
                    break
                trace["binary_iterations"] += 1
                middle = op(trace, "div", op(trace, "add", low, high), 2)
                if all_separated(distances, radii, middle, trace):
                    low = middle
                else:
                    high = middle
            need(op(trace, "sub", high, low) == 1, "SEARCH_BOUND")
            radius = low
            successor = op(trace, "add", radius, 1)
            for entry, d, old_radius in zip(state["cells"], distances, radii):
                if not separated(d, old_radius, successor, trace):
                    blocker = entry["id"]
                    break
            need(blocker is not None, "MAXIMALITY_WITNESS")
        need(all_separated(distances, radii, radius, trace), "RADIUS_POSTCHECK")
        candidate["radius_sq"] = str(radius)
        proposal = dict(schema=PROPOSAL_SCHEMA, base_state_id=predecessor,
                        base_generation=str(generation), context_id=state["context_id"],
                        mode=request["mode"], cell=candidate, maximality_blocker=blocker)
        return finish(dict(schema="pft.append-only-q16-preparation.v1",
                           proposal=proposal, old_cells_unchanged=True,
                           maximum_scope=("integer_radius_real_unclipped_balls"
                                          if request["mode"] == "max_real" else "zero"),
                           new_radius_fits_current_hia_cap=radius <= HIA_RADIUS_CAP,
                           zero_radius_requires_new_codec=radius == 0,
                           owner_CAS_performed=False, native_verified=False,
                           requires_new_codec_version=True), trace)
    except Exception as error:
        public_failure(trace, error)
        raise


def prepare_append(state_raw, proposal_raws, trace):
    """Check one batch against one predecessor; return a CAS candidate only.

    Proposals are complete JSON bytes. They contain no forged lease, Outcome,
    native receipt, or publication authority. The caller supplies the list order.
    """
    begin(trace)
    try:
        need(type(proposal_raws) is list and 1 <= len(proposal_raws) <= MAX_ADDITIONS,
             "BATCH_SIZE")
        state, radii, generation, predecessor = read_state(state_raw, trace)
        need(len(radii) + len(proposal_raws) <= MAX_CELLS, "STATE_FULL")
        need(generation < MAX_GENERATION, "GENERATION_EXHAUSTED")
        old_ids = {entry["id"] for entry in state["cells"]}
        additions, new_radii, new_ids = [], [], set()
        for raw in proposal_raws:
            proposal = load(raw)
            fields(proposal, ("schema", "base_state_id", "base_generation", "context_id",
                              "mode", "cell", "maximality_blocker"))
            need(proposal["schema"] == PROPOSAL_SCHEMA, "PROPOSAL_SCHEMA")
            digest(proposal["base_state_id"])
            need(proposal["base_state_id"] == predecessor, "STALE_BASE_STATE")
            need(decimal(proposal["base_generation"], MAX_GENERATION) == generation,
                 "STALE_BASE_GENERATION")
            need(proposal["context_id"] == state["context_id"], "CONTEXT_MISMATCH")
            need(proposal["mode"] in ("zero", "max_real"), "RADIUS_MODE")
            candidate = proposal["cell"]
            radius = validate_cell(candidate)
            need(candidate["id"] not in old_ids and candidate["id"] not in new_ids,
                 "DUPLICATE_CELL_ID")
            distances = []
            for entry, old_radius in zip(state["cells"], radii):
                d = distance(candidate["center"], entry["center"], trace)
                distances.append(d)
                need(separated(d, old_radius, radius, trace), "NEW_OLD_SUPPORT_CONFLICT")
            if proposal["mode"] == "zero":
                need(radius == 0 and proposal["maximality_blocker"] is None,
                     "ZERO_MODE")
            else:
                identifier(proposal["maximality_blocker"])
                need(proposal["maximality_blocker"] in old_ids, "MAXIMALITY_BLOCKER_ID")
                index = next(i for i, entry in enumerate(state["cells"])
                             if entry["id"] == proposal["maximality_blocker"])
                successor = op(trace, "add", radius, 1)
                need(not separated(distances[index], radii[index], successor, trace),
                     "MAXIMALITY_POSTCHECK")
            additions.append(candidate)
            new_radii.append(radius)
            new_ids.add(candidate["id"])
        for i in range(len(additions)):
            for j in range(i + 1, len(additions)):
                d = distance(additions[i]["center"], additions[j]["center"], trace)
                need(separated(d, new_radii[i], new_radii[j], trace),
                     "NEW_NEW_SUPPORT_CONFLICT")
        successor = dict(schema=STATE_SCHEMA, context_id=state["context_id"],
                         generation=str(generation + 1),
                         cells=state["cells"] + additions)
        successor_id = state_id(successor)
        need(successor["cells"][:len(state["cells"])] == state["cells"],
             "OLD_STATE_POSTCHECK")
        return finish(dict(schema="pft.append-only-q16-prepared-successor.v1",
                           expected_predecessor=predecessor,
                           expected_generation=str(generation),
                           successor=successor, successor_id=successor_id,
                           appended_ids=[entry["id"] for entry in additions],
                           zero_radius_ids=[entry["id"] for entry, radius
                                            in zip(additions, new_radii) if radius == 0],
                           old_cells_unchanged=True, declared_old_field_pointwise_preserved=True,
                           fits_current_hia_radius_cap=all(
                               radius <= HIA_RADIUS_CAP for radius in radii + new_radii),
                           owner_CAS_performed=False, native_verified=False,
                           requires_new_codec_version=True), trace)
    except Exception as error:
        public_failure(trace, error)
        raise
