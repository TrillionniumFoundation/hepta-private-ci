"""Strict saved-TRAIN graph and cached-action decoding; no model imports."""
import ast
import gzip
import io
import json
import math
import struct
import zipfile
from fractions import Fraction as F

MAX_SOURCE_BITS = 16384
MAX_PHYSICAL = 5461
MAX_AUGMENTED = 32768
MAX_DECOMPRESSED_WORLD = 32 << 20
NPZ_NAMES = {"hidden49.npy", "parent4.npy", "e6_actions.npy", "physical_index.npy",
             "phi53.npy", "target_residual3.npy", "legal_target_mask.npy"}


class ContractError(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise ContractError(message)


def bound(value):
    need(type(value) is F and value.numerator.bit_length() <= MAX_SOURCE_BITS
         and value.denominator.bit_length() <= MAX_SOURCE_BITS, "SOURCE_FRACTION_EXTENT")
    return value


def word(value):
    need(type(value) in (int, float), "SOURCE_WORD_TYPE")
    try:
        f = float(value)
    except (OverflowError, ValueError) as exc:
        raise ContractError("SOURCE_WORD_FINITE") from exc
    need(math.isfinite(f), "SOURCE_WORD_FINITE")
    need(type(value) is not int or int(f) == value, "SOURCE_INTEGER_ROUNDTRIP")
    return bound(F(f))


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def reject_constant(_value):
        raise ContractError("JSON_CONSTANT")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def actions_npy(raw, n):
    """Decode only the pinned NumPy v1 |u1 action vector, without NumPy."""
    need(type(n) is int and 1 <= n <= MAX_PHYSICAL, "ACTION_AXIS_EXTENT")
    need(type(raw) is bytes and 10 <= len(raw) <= 10 + 4096 + MAX_PHYSICAL,
         "ACTION_NPY_EXTENT")
    need(raw[:8] == b"\x93NUMPY\x01\x00", "ACTION_NPY_VERSION")
    length = struct.unpack("<H", raw[8:10])[0]
    need(1 <= length <= 4096 and (10 + length) % 16 == 0
         and 10 + length + n == len(raw), "ACTION_NPY_LENGTH")
    header_raw = raw[10:10 + length]
    need(header_raw.endswith(b"\n") and header_raw.isascii(), "ACTION_NPY_HEADER")
    try:
        header = ast.literal_eval(header_raw.decode("ascii").strip())
    except (ValueError, SyntaxError) as exc:
        raise ContractError("ACTION_NPY_LITERAL") from exc
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"},
         "ACTION_NPY_FIELDS")
    need(header["descr"] == "|u1" and header["fortran_order"] is False
         and type(header["shape"]) is tuple and len(header["shape"]) == 1
         and type(header["shape"][0]) is int and header["shape"][0] == n,
         "ACTION_NPY_SCHEMA")
    return raw[10 + length:]


def read_actions(npz_raw, n, counts):
    need(type(npz_raw) is bytes and len(npz_raw) <= 16 << 20, "NPZ_EXTENT")
    with zipfile.ZipFile(io.BytesIO(npz_raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) and set(names) == NPZ_NAMES, "NPZ_MEMBER_SCHEMA")
        info = archive.getinfo("e6_actions.npy")
        need(not info.flag_bits & 1 and info.file_size <= 10 + 4096 + MAX_PHYSICAL,
             "ACTION_NPY_ZIP_SCHEMA")
        raw = archive.read("e6_actions.npy")
    actions = actions_npy(raw, n)
    counts["action_arrays_decoded"] += 1
    counts["action_words_decoded"] += n
    return actions


def parse_world(world, action_words, counts):
    """Match archived parse_law F64-word conversion and row normalization."""
    need(type(world) is dict and set(world) == {"public", "states", "masks", "raw_learned_law"},
         "WORLD_FIELDS")
    states, masks, raw = world["states"], world["masks"], world["raw_learned_law"]
    need(type(states) is list and 1 <= len(states) <= MAX_PHYSICAL, "PHYSICAL_EXTENT")
    n = len(states)
    need(type(masks) is list and len(masks) == n and type(action_words) is bytes
         and len(action_words) == n, "SOURCE_AXIS_LENGTHS")
    need(type(raw) is dict and set(raw) == {"posterior", "terminal_rewards", "edges",
                                          "probability_sum_error_max"}, "LAW_FIELDS")
    need(all(type(raw[k]) is list and len(raw[k]) == n
             for k in ("posterior", "terminal_rewards", "edges")), "LAW_AXES")
    word(raw["probability_sum_error_max"])
    ticks, posterior, edges = [], [], []
    for i, state in enumerate(states):
        need(type(state) is dict and type(state.get("tick")) is int
             and 0 <= state["tick"] <= 6, "SOURCE_CLOCK")
        ticks.append(state["tick"])
        mask = masks[i]
        need(type(mask) is list and len(mask) == 6 and all(type(v) is bool for v in mask)
             and any(mask), "SOURCE_MASK")
        need(action_words[i] <= 5 and mask[action_words[i]], "CACHED_E6_LEGAL_ACTION")
        p = word(raw["posterior"][i]); need(0 <= p <= 1, "SOURCE_POSTERIOR")
        posterior.append(p)
        need(type(raw["terminal_rewards"][i]) is list
             and len(raw["terminal_rewards"][i]) == 6
             and type(raw["edges"][i]) is list and len(raw["edges"][i]) == 3,
             "SOURCE_ACTION_AXES")
        for reward in raw["terminal_rewards"][i]:
            word(reward)  # Only validate; do not use rounded expected rewards as a PMF.
        menu = [None] * 6
        for a in (1, 2, 3):
            row = raw["edges"][i][a - 1]
            need(type(row) is list, "SOURCE_EDGE_ROW")
            if not mask[a]:
                need(not row, "ILLEGAL_ACTION_HAS_EDGES")
                continue
            need(0 < len(row) <= 64, "SOURCE_EDGE_EXTENT")
            decoded = []
            for entry in row:
                need(type(entry) is list and len(entry) == 3, "SOURCE_EDGE")
                probability, child, cost = entry
                need(type(child) is int and i < child < n
                     and type(states[child]) is dict
                     and type(states[child].get("tick")) is int
                     and states[child]["tick"] == state["tick"] + 1, "SOURCE_DAG")
                probability, cost = word(probability), word(cost)
                need(probability >= 0 and cost >= 0, "SOURCE_EDGE_NONNEGATIVE")
                decoded.append((probability, child, cost))
            total = bound(sum((p for p, _, _ in decoded), F()))
            need(total > 0, "SOURCE_ROW_POSITIVE")
            menu[a] = tuple((bound(p / total), child, cost) for p, child, cost in decoded)
            need(sum((p for p, _, _ in menu[a]), F()) == 1, "SOURCE_ROW_NORMALIZED")
            counts["normalized_rows"] += 1
            counts["normalized_edges"] += len(decoded)
        edges.append(tuple(menu))
    need(ticks[0] == 0, "ROOT_CLOCK")
    counts["physical_states_parsed"] += n
    counts["laws_parsed"] += 1
    return {"n": n, "ticks": tuple(ticks), "masks": tuple(tuple(x) for x in masks),
            "posterior": tuple(posterior), "edges": tuple(edges), "actions": action_words}


def augment(graph, saved_fees, counts):
    """Reconstruct all structural fees, including every zero-probability edge."""
    fees = [set() for _ in range(graph["n"])]; fees[0].add(F())
    entries = 1
    for i in range(graph["n"]):
        for a in (1, 2, 3):
            if not graph["masks"][i][a]:
                continue
            for probability, child, cost in graph["edges"][i][a]:
                for fee in fees[i]:
                    after = bound(fee + cost)
                    need(0 <= after <= 2, "FORMAL_FEE_RANGE")
                    if after not in fees[child]:
                        fees[child].add(after); entries += 1
                        need(entries <= MAX_AUGMENTED, "FORMAL_FEE_EXTENT")
                    counts["formal_fee_edge_visits"] += 1
                    if probability == 0:
                        counts["zero_mass_formal_fee_edge_visits"] += 1
    need(all(fees), "FULL_STRUCTURAL_REACHABILITY")
    keys = tuple((i, fee) for i, values in enumerate(fees) for fee in sorted(values))
    need(keys[0] == (0, F()) and len(keys) == entries, "FORMAL_ROOT")
    need(type(saved_fees) is list and len(saved_fees) == entries, "SAVED_FEE_EXTENT")
    decoded = []
    for item in saved_fees:
        need(type(item) is list and len(item) == 2 and type(item[0]) is int
             and 0 <= item[0] < graph["n"] and type(item[1]) is str
             and len(item[1]) <= 10000, "SAVED_FEE_ENTRY")
        try:
            fee = bound(F(item[1]))
        except (ValueError, ZeroDivisionError) as exc:
            raise ContractError("SAVED_FEE_RATIONAL") from exc
        need(0 <= fee <= 2 and str(fee) == item[1], "SAVED_FEE_CANONICAL")
        decoded.append((item[0], fee))
    need(tuple(decoded) == keys, "COMPLETE_ORDERED_FEE_CLOSURE_MISMATCH")
    index = {key: i for i, key in enumerate(keys)}
    augmented = []
    for k, (i, fee) in enumerate(keys):
        row = [None] * 6
        for a in (1, 2, 3):
            if graph["masks"][i][a]:
                row[a] = tuple((p, index[child, fee + cost])
                               for p, child, cost in graph["edges"][i][a])
                need(all(child > k for _, child in row[a]), "AUGMENTED_ORDER")
        augmented.append(tuple(row))
    counts["augmented_states_built"] += len(keys)
    return dict(graph, keys=keys, index=index, aug_edges=tuple(augmented))


def load_world(world_gzip, fees_json, npz_raw, counts):
    with gzip.GzipFile(fileobj=io.BytesIO(world_gzip)) as stream:
        raw = stream.read(MAX_DECOMPRESSED_WORLD + 1)
    need(len(raw) <= MAX_DECOMPRESSED_WORLD, "WORLD_DECOMPRESSION_EXTENT")
    world = strict_json(raw)
    need(type(world) is dict and type(world.get("states")) is list
         and 1 <= len(world["states"]) <= MAX_PHYSICAL, "WORLD_STATE_AXIS")
    actions = read_actions(npz_raw, len(world["states"]), counts)
    graph = parse_world(world, actions, counts)
    return augment(graph, strict_json(fees_json), counts)
