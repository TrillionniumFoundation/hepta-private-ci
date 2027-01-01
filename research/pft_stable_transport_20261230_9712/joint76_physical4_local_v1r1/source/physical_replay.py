"""Source-only physical-coordinate replay of one sealed joint-Schur result.
No solver, model, NPZ, RNE, subprocess, file, network, or publication API.
Inputs/outputs are bounded bytes. The caller owns transport and durable admission.
"""
import base64
import hashlib
import json
import math
import re
from fractions import Fraction

import affine_actual_spec as SPEC

VERSION = "pft.joint76.physical-replay.v1"
SCIENCE_COMMIT = "7dd45d79122ae19cdd0793598ee369973e0c912a"
PINS = {
    "input": (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"),
    "witness": (2778927, "7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031"),
    "summary": (8293, "a1436bcc61852f468775cde188afd1c1f2a6388b8cf695fae5bbb7d3f2550c21"),
    "terminal": (6414, "bc8f378e67c796da6ed0e6e8f3f494b57178e38fd8817d6021535c9c9f08fd0a"),
}
ARCHIVE = {"bytes": 2765970, "sha256": "efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa"}
SCHUR_FREEZE_SHA = "017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45"
SHA = re.compile(r"[0-9a-f]{64}")
HEX = re.compile(r"-?[0-9a-f]+")
BLOCKS = ((0, 32), (32, 64), (64, 96), (96, 128))
BIT_CAP = 32768
COMMON_CAP = 4 * 1024 * 1024
PACKET_CAP = 32768
REPLY_CAP = 8 * 1024 * 1024
RESULT_CAP = 8 * 1024 * 1024
ARITHMETIC_CAP = {"prepare": 1000, "generate": 31000, "merge": 65000}
ZERO = Fraction(0)


class Rejected(Exception):
    pass


def require(ok, code):
    if not ok:
        raise Rejected(code)


def tick(t, key, n=1):
    t[key] = t.get(key, 0) + n


def run(kind, trace, body, *args):
    require(trace is None or type(trace) is dict and not trace, "TRACE_EMPTY_DICT")
    t = {} if trace is None else trace
    t.update(schema=VERSION, action=kind, status="entered", arithmetic_attempted=0,
             arithmetic_returned=0, arithmetic_validated=0, max_fraction_bits=0)
    try:
        answer = body(t, *args)
        t["status"] = "completed"
        return answer
    except BaseException as exc:
        t.update(status="failed", error_type=type(exc).__name__,
                 error_code=str(exc) if isinstance(exc, Rejected) else "ORDINARY_EXCEPTION")
        raise


def digest(raw, t):
    tick(t, "hash_calls"); tick(t, "hashed_bytes", len(raw))
    return hashlib.sha256(raw).hexdigest()


def wire(value, cap, t):
    tick(t, "json_encodes_attempted")
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode("ascii")
    tick(t, "json_encodes_returned"); tick(t, "encoded_bytes_before_cap", len(raw))
    require(len(raw) <= cap, "WIRE_CAP")
    return raw


def parse(raw, cap, t, canonical=False):
    require(type(raw) is bytes and len(raw) <= cap, "INPUT_BYTES_CAP")
    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    def bad(unused):
        raise Rejected("NONFINITE_JSON")
    tick(t, "json_parses_attempted")
    value = json.loads(raw, object_pairs_hook=unique, parse_constant=bad)
    tick(t, "json_parses_returned")
    if canonical:
        require(wire(value, cap, t) == raw, "NONCANONICAL_WIRE")
    return value


def pinned(raw, name, t):
    n, sha = PINS[name]
    require(type(raw) is bytes and len(raw) == n and digest(raw, t) == sha, "SEALED_INPUT_PIN")
    return parse(raw, n, t)


def check_fraction(x, t):
    require(type(x) is Fraction, "EXACT_FRACTION")
    bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
    t["max_fraction_bits"] = max(t["max_fraction_bits"], bits)
    require(bits <= BIT_CAP, "FRACTION_BIT_CAP")
    return x


def rat(v, t):
    tick(t, "fraction_decodes_attempted")
    require(type(v) is dict and set(v) == {"numerator_hex", "denominator_hex"}, "FRACTION_KEYS")
    a, b = v["numerator_hex"], v["denominator_hex"]
    require(type(a) is str and type(b) is str and len(a) <= 8193 and len(b) <= 8192
            and HEX.fullmatch(a) and re.fullmatch(r"[0-9a-f]+", b), "FRACTION_HEX")
    n, d = int(a, 16), int(b, 16)
    require(d > 0 and format(n, "x") == a and format(d, "x") == b
            and max(abs(n).bit_length(), d.bit_length()) <= BIT_CAP
            and math.gcd(n, d) == 1, "FRACTION_CANONICAL")
    answer = check_fraction(Fraction(n, d), t)
    tick(t, "fraction_decodes_completed")
    return answer


def ready(x):
    if type(x) is Fraction:
        return {"numerator_hex": format(x.numerator, "x"), "denominator_hex": format(x.denominator, "x")}
    if type(x) in (list, tuple):
        return [ready(y) for y in x]
    return x


def matrix(v, rows, cols, t):
    require(type(v) is list and len(v) == rows
            and all(type(r) is list and len(r) == cols for r in v), "MATRIX_SHAPE")
    return tuple(tuple(rat(x, t) for x in row) for row in v)


def op(t, kind, a, b):
    tick(t, "arithmetic_attempted")
    require(t["arithmetic_attempted"] <= ARITHMETIC_CAP[t["action"]], "ARITHMETIC_CAP")
    require(type(a) is Fraction and type(b) is Fraction, "ARITHMETIC_TYPES")
    value = a * b if kind == "mul" else a + b if kind == "add" else a - b
    tick(t, "arithmetic_returned")
    check_fraction(value, t)
    tick(t, "arithmetic_validated")
    return value


def dot(a, b, t):
    require(len(a) == len(b), "DOT_SHAPE")
    total = ZERO
    for x, y in zip(a, b):
        total = op(t, "add", total, op(t, "mul", x, y))
    return total


def f32(raw, rows, cols, t):
    require(type(raw) is bytes and len(raw) == 4 * rows * cols, "F32_EXTENT")
    out = []
    for j in range(rows):
        row = []
        for i in range(cols):
            tick(t, "f32_words_attempted")
            w = int.from_bytes(raw[4*(j*cols+i):4*(j*cols+i+1)], "little")
            tick(t, "f32_words_decoded")
            e, f = (w >> 23) & 255, w & 0x7fffff
            require(e != 255, "NONFINITE_F32")
            u = f if e == 0 else (0x800000 | f) << (e - 1)
            row.append(check_fraction(Fraction(-u if w >> 31 else u, 1 << 149), t))
            tick(t, "negative_zero_words", int(w == 0x80000000))
            tick(t, "f32_words_completed")
        out.append(tuple(row))
    return tuple(out)


def prepare(input_raw, witness_raw, summary_raw, terminal_raw, source_freeze_sha256, trace=None):
    """Compile packet bytes only. No worker generation or replay is performed."""
    return run("prepare", trace, _prepare, input_raw, witness_raw, summary_raw, terminal_raw, source_freeze_sha256)


def _prepare(t, input_raw, witness_raw, summary_raw, terminal_raw, source_freeze_sha256):
    # Trusted outer must hash/verify the frozen code closure before importing it.
    require(type(source_freeze_sha256) is str and SHA.fullmatch(source_freeze_sha256), "REPLAY_SOURCE_SHA")
    v, w, s, o = (pinned(raw, name, t) for name, raw in
                 (("input", input_raw), ("witness", witness_raw),
                  ("summary", summary_raw), ("terminal", terminal_raw)))
    require(o["schema"] == "pft.schur.local-receipt.v1" and o["route"] == "local_executor"
            and o["status"] == "accepted_scientific_terminal" and o["errors"] == []
            and o["terminal_confirmed"] is True and o["child_handle_observed"] is True
            and o["child_start_attempts"] == 1 and o["automatic_retry"] is False, "ORIGINAL_TERMINAL")
    require(o["whole_child"]["returncode"] == 0 and o["whole_child"]["raw_wait_status"] == 0
            and o["science_commit"] == SCIENCE_COMMIT
            and o["source_before"] == o["source_after"]
            and o["input_before"] == o["input_after"] == ARCHIVE
            and o["science_freeze"] == {"bytes": 4696, "sha256": SCHUR_FREEZE_SHA},
            "ORIGINAL_SOURCE_EXIT")
    for name, key in (("SCHUR_WITNESS.private.json", "witness"), ("SCHUR_SUMMARY.json", "summary")):
        expected = {"bytes": PINS[key][0], "sha256": PINS[key][1]}
        require(o["scientific_result_files"][name] == o["artifacts"]["science/"+name] == expected,
                "ORIGINAL_OUTPUT_LINK")
    require(s["files"]["SCHUR_WITNESS.private.json"] ==
            {"bytes": PINS["witness"][0], "sha256": PINS["witness"][1]}, "SUMMARY_WITNESS_LINK")
    require(s["status"] == w["status"] == "completed_compatible" and s["errors"] == []
            and s["compatible"] is True and w["compatible"] is True
            and s["joint_rank"] == w["joint_rank"] == 76 and s["schur_rank"] == 32
            and w["all_original_132_and_new_96_equalities_verified"] is True, "ORIGINAL_SCOPE")
    residuals = matrix(w["all_228_constraint_residuals"], 3, 76, t)
    require(all(x == 0 for row in residuals for x in row), "ORIGINAL_RESIDUAL")
    dual = matrix(w["joint_dual"], 3, 76, t)
    reference = matrix(w["candidate"], 3, 128, t)
    energy = rat(w["minimum_half_energy"], t)
    require(energy >= 0 and energy == rat(s["minimum_half_energy"], t)
            and energy == rat(w["joint_dual_lower"], t), "ORIGINAL_ENERGY")
    require(v["schema"] == "pft.exact-affine.actual-reuse-input.v1" and v["source_audit_accepted"] is True
            and v["parent_head_metadata"] == {"bytes": 25755648, "dtype": "float32",
                 "shape": [50304, 128], "sha256": SPEC.PARENT_HEAD_SHA}, "PARENT_HEAD_BINDING")
    require(v["head_row_ids"] == SPEC.ROW_IDS
            and v["wanted_delta_f64"] == SPEC.WANTED_HEX
            and v["construction_for_next_core"] == SPEC.EXPECTED_CONSTRUCTION, "FIXED_CONTRACT")
    cap = v["capsule"]
    require(cap["data_identity"] == SPEC.CAPSULE_PIN
            and cap["teacher_call_ids"] == list(range(65, 77))
            and cap["protect_call_ids"] == list(range(77, 109))
            and cap["parent_new32_call_ids"] == list(range(1, 33)), "COLUMN_ORDER")
    require(type(cap["data_base64"]) is str and len(cap["data_base64"]) == 56012, "CAPSULE_BASE64")
    tick(t, "base64_decodes_attempted")
    raw = base64.b64decode(cap["data_base64"], validate=True)
    tick(t, "base64_decodes_returned"); tick(t, "base64_bytes_returned", len(raw))
    require(len(raw) == 42008 and digest(raw, t) == SPEC.CAPSULE_PIN["sha256"]
            and base64.b64encode(raw).decode("ascii") == cap["data_base64"], "CAPSULE_PIN")
    parts = {}
    for name, offset, size, shape, dtype, npz, npy, sha in SPEC.SEGMENTS:
        part = raw[offset:offset+size]
        require(len(part) == size and digest(part, t) == sha, "SEGMENT_PIN")
        parts[name] = part
    require([int.from_bytes(parts["row_ids"][i:i+8], "little", signed=True)
             for i in (0, 8, 16)] == SPEC.ROW_IDS, "ROW_ORDER")
    lineage = w["input_lineage"]
    require(lineage["archive"] == ARCHIVE and lineage["input"] == SPEC.INPUT_PIN
            and lineage["capsule"] == SPEC.CAPSULE_PIN
            and lineage["segments"] == cap["segments"]
            and lineage["old_order"] == v["constraint_order"]
            and lineage["old_contract"] == SPEC.EXPECTED_CONSTRUCTION
            and lineage["exposed_new_call_ids"] == list(range(1, 33)), "SOURCE_LINEAGE")
    q = [[ZERO]*76 for unused in range(3)]
    for j, row in enumerate(SPEC.WANTED_HEX):
        for h, text in enumerate(row):
            m = re.fullmatch(r"(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)", text)
            require(m is not None, "D_HEX")
            exponent = int(m[3]) - 52
            require(-56 <= exponent <= -49, "D_EXPONENT")
            numerator = (-1 if m[1] else 1) * int("1"+m[2], 16)
            q[h][32+j] = check_fraction(Fraction(numerator, 1 << -exponent), t)
            tick(t, "target_dyadics_decoded")
    features = parts["protect_hidden"] + parts["teacher_hidden"] + parts["parent_new32_hidden"]
    packets, candidate_sha = [], []
    for block, (lo, hi) in enumerate(BLOCKS):
        # Packet features are column-major: 76 contiguous vectors of 32 words.
        local_x = b"".join(features[512*j+4*lo:512*j+4*hi] for j in range(76))
        local_p = b"".join(parts["original_rows"][512*h+4*lo:512*h+4*hi] for h in range(3))
        packet = {"schema": VERSION+".packet", "block": block, "coordinates": [lo, hi],
                  "features_f32_le_hex": local_x.hex(), "parent_f32_le_hex": local_p.hex()}
        packets.append(wire(packet, PACKET_CAP, t))
        expected = ready(tuple(row[lo:hi] for row in reference))
        candidate_sha.append(digest(wire(expected, RESULT_CAP, t), t))
    common = {"schema": VERSION+".common", "source_commit": SCIENCE_COMMIT,
              "replay_source_freeze_sha256": source_freeze_sha256,
              "source_freeze_sha256": SCHUR_FREEZE_SHA,
              "sealed_inputs": {k: {"bytes": n, "sha256": sha} for k, (n, sha) in PINS.items()},
              "original_context": w["original_context"],
              "parent_head_sha256": SPEC.PARENT_HEAD_SHA,
              "capsule": SPEC.CAPSULE_PIN, "row_ids": SPEC.ROW_IDS,
              "column_roles": [["protect", 32], ["teacher", 12], ["exposed_parent", 32]],
              "physical_ranges": [list(x) for x in BLOCKS],
              "contract": w["contract"], "dual": ready(dual), "increments": ready(q),
              "minimum_half_energy": ready(energy), "candidate_block_sha256": candidate_sha,
              "packet_sha256": [digest(p, t) for p in packets],
              "owner_head_verified": False, "native_verified": False}
    common_raw = wire(common, COMMON_CAP, t)
    packet_lengths = [len(p) for p in packets]
    return {"common": common_raw, "context_sha256": digest(common_raw, t), "packets": tuple(packets),
            "wire_bytes": {"common_unique": len(common_raw), "packets": packet_lengths,
                           "common_four_unicasts": 4*len(common_raw),
                           "packet_total": sum(packet_lengths),
                           "outbound_four_unicasts": 4*len(common_raw)+sum(packet_lengths)}}


def admit(common_raw, expected_context_sha256, t):
    require(type(expected_context_sha256) is str and SHA.fullmatch(expected_context_sha256), "CONTEXT_SHA")
    require(type(common_raw) is bytes and len(common_raw) <= COMMON_CAP
            and digest(common_raw, t) == expected_context_sha256, "STALE_OR_WRONG_CONTEXT")
    c = parse(common_raw, COMMON_CAP, t, canonical=True)
    require(c["schema"] == VERSION+".common" and c["source_commit"] == SCIENCE_COMMIT
            and c["source_freeze_sha256"] == SCHUR_FREEZE_SHA
            and c["row_ids"] == SPEC.ROW_IDS and c["physical_ranges"] == [list(x) for x in BLOCKS]
            and c["column_roles"] == [["protect", 32], ["teacher", 12], ["exposed_parent", 32]]
            and c["owner_head_verified"] is False and c["native_verified"] is False
            and c["sealed_inputs"] == {k: {"bytes": n, "sha256": sha} for k, (n, sha) in PINS.items()},
            "COMMON_SCOPE")
    require(type(c["replay_source_freeze_sha256"]) is str and SHA.fullmatch(c["replay_source_freeze_sha256"]),
            "REPLAY_CODE_BINDING")
    for key in ("packet_sha256", "candidate_block_sha256"):
        require(type(c[key]) is list and len(c[key]) == 4
                and all(type(x) is str and SHA.fullmatch(x) for x in c[key]), "HASH_ROSTER")
    return c


def packet_data(packet_raw, c, t):
    p = parse(packet_raw, PACKET_CAP, t, canonical=True)
    block = p["block"]
    require(type(block) is int and 0 <= block < 4 and set(p) ==
            {"schema", "block", "coordinates", "features_f32_le_hex", "parent_f32_le_hex"},
            "PACKET_FIELDS")
    require(p["schema"] == VERSION+".packet" and p["coordinates"] == list(BLOCKS[block])
            and digest(packet_raw, t) == c["packet_sha256"][block], "PACKET_BINDING")
    raws = []
    for key, n in (("features_f32_le_hex", 9728), ("parent_f32_le_hex", 384)):
        text = p[key]
        require(type(text) is str and len(text) == 2*n and re.fullmatch(r"[0-9a-f]+", text), "PAYLOAD_HEX")
        raws.append(bytes.fromhex(text)); tick(t, "payload_bytes_decoded", n)
    return block, f32(raws[0], 76, 32, t), f32(raws[1], 3, 32, t)


def contribution(update, xcols, t):
    response = tuple(tuple(dot(row, x, t) for x in xcols) for row in update)
    e = ZERO
    for row in update:
        for x in row:
            e = op(t, "add", e, op(t, "mul", x, x))
    return response, op(t, "mul", e, Fraction(1, 2))


def generate(common_raw, packet_raw, expected_context_sha256, trace=None):
    """One local block; expected_context must come from frozen caller admission."""
    return run("generate", trace, _generate, common_raw, packet_raw, expected_context_sha256)


def _generate(t, common_raw, packet_raw, context):
    c = admit(common_raw, context, t)
    block, xcols, parent = packet_data(packet_raw, c, t)
    dual = matrix(c["dual"], 3, 76, t)
    xrows = tuple(zip(*xcols))
    update = tuple(tuple(dot(row, x, t) for x in xrows) for row in dual)
    candidate = tuple(tuple(op(t, "add", p, u) for p, u in zip(pr, ur))
                      for pr, ur in zip(parent, update))
    candidate_raw = wire(ready(candidate), RESULT_CAP, t)
    require(digest(candidate_raw, t) == c["candidate_block_sha256"][block], "CANDIDATE_REFERENCE")
    response, energy = contribution(update, xcols, t)
    reply = {"schema": VERSION+".reply", "context_sha256": context, "block": block,
             "packet_sha256": c["packet_sha256"][block], "coordinates": list(BLOCKS[block]),
             "candidate": ready(candidate), "response": ready(response), "half_energy": ready(energy),
             "global_feasibility_verified": False, "owner_published": False, "native_verified": False}
    return wire(reply, REPLY_CAP, t)


def merge(common_raw, packets, replies, expected_context_sha256, trace=None):
    """Full 4/4 merge; independently recompute each reply's response and energy."""
    return run("merge", trace, _merge, common_raw, packets, replies, expected_context_sha256)


def _merge(t, common_raw, packets, replies, context):
    c = admit(common_raw, context, t)
    require(type(packets) in (list, tuple) and type(replies) in (list, tuple)
            and len(packets) == len(replies) == 4, "COMPLETE_FOUR_BLOCKS")
    local = {}
    for raw in packets:
        block, xcols, parent = packet_data(raw, c, t)
        require(block not in local, "DUPLICATE_PACKET")
        local[block] = (xcols, parent)
    require(set(local) == set(range(4)), "PARTITION_COVERAGE")
    candidates, seen = {}, set()
    total_response, total_energy = [[ZERO]*76 for unused in range(3)], ZERO
    for raw in replies:
        r = parse(raw, REPLY_CAP, t, canonical=True)
        block = r["block"]
        require(type(block) is int and 0 <= block < 4 and block not in seen, "DUPLICATE_OR_BAD_REPLY")
        require(set(r) == {"schema", "context_sha256", "block", "packet_sha256", "coordinates",
                          "candidate", "response", "half_energy", "global_feasibility_verified", "owner_published",
                          "native_verified"} and r["schema"] == VERSION+".reply"
                and r["context_sha256"] == context and r["coordinates"] == list(BLOCKS[block])
                and r["packet_sha256"] == c["packet_sha256"][block]
                and r["global_feasibility_verified"] is False and r["owner_published"] is False
                and r["native_verified"] is False, "REPLY_CONTEXT")
        candidate = matrix(r["candidate"], 3, 32, t)
        require(digest(wire(ready(candidate), RESULT_CAP, t), t) == c["candidate_block_sha256"][block],
                "REPLY_CANDIDATE_REFERENCE")
        xcols, parent = local[block]
        update = tuple(tuple(op(t, "sub", x, p) for x, p in zip(row, pr))
                       for row, pr in zip(candidate, parent))
        response, energy = contribution(update, xcols, t)
        require(response == matrix(r["response"], 3, 76, t) and energy == rat(r["half_energy"], t),
                "REPLY_RECOMPUTATION")
        for h in range(3):
            for j in range(76):
                total_response[h][j] = op(t, "add", total_response[h][j], response[h][j])
        total_energy = op(t, "add", total_energy, energy)
        seen.add(block); candidates[block] = candidate
    target = matrix(c["increments"], 3, 76, t)
    residuals = tuple(tuple(op(t, "sub", total_response[h][j], target[h][j])
                           for j in range(76)) for h in range(3))
    require(seen == set(range(4)) and all(x == 0 for row in residuals for x in row), "GLOBAL_EQUALITIES")
    require(total_energy == rat(c["minimum_half_energy"], t), "GLOBAL_ENERGY")
    candidate = tuple(tuple(x for block in range(4) for x in candidates[block][h]) for h in range(3))
    return wire({"schema": VERSION+".merged", "context_sha256": context,
                 "status": "complete_exact_replay", "candidate": ready(candidate),
                 "all_228_residuals": ready(residuals), "half_energy": ready(total_energy),
                 "blocks_received": 4,
                 "received_wire_bytes": {"common": len(common_raw),
                     "packets": sum(map(len, packets)), "replies": sum(map(len, replies))},
                 "global_fixed_feature_equalities_verified": True,
                 "matches_sealed_minimum_candidate": True,
                 "new_optimization_performed": False, "live_owner_cas_performed": False,
                 "f32_storage_verified": False, "native_verified": False,
                 "multi_host_execution_verified": False}, RESULT_CAP, t)
