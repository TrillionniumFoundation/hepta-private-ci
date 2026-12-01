"""One exact scalar certificate for an already saved GD endpoint.

No matrix-vector products, hidden arrays, forward pass, DP, optimizer, new
candidate, numeric native qualification or change to an original acceptance.
"""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import struct
import sys
import time
import zipfile

WIDTH = 147
BITS = 16384
EXPECTED_CENSUS = {
    "final_RN_completed": 147, "gradient_components_completed": 18816,
    "iterate_RN_completed": 18816, "iterations_completed": 128,
    "primitive_attempts": 4145705, "primitives_completed": 4145705,
    "rows_completed": 657,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(value):
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}


def fraction(obj):
    require(type(obj) is dict and set(obj) == {"numerator_hex", "denominator_hex"},
            "saved exact rational schema")
    n, d = int(obj["numerator_hex"], 16), int(obj["denominator_hex"], 16)
    require(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= BITS,
            "bounded exact rational")
    value = Fraction(n, d)
    require(value.numerator == n and value.denominator == d,
            "saved rational canonical")
    return value


def bounded(value):
    value = Fraction(value)
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= BITS,
            "exact result bound")
    return value


def rational_word(word):
    require(type(word) is int and 0 <= word < 1 << 64, "uint64 word")
    e, m = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(e != 2047, "finite F64 input")
    if e:
        m += 1 << 52
        power = e - 1075
    else:
        power = -1074
    if word >> 63:
        m = -m
    return Fraction(m << power) if power >= 0 else Fraction(m, 1 << -power)


def numeric_summary(value):
    with localcontext() as context:
        context.prec = 48
        text = str(Decimal(value.numerator) / Decimal(value.denominator))
    return {**pair(value), "decimal_display_only": text}


def no_duplicates(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def save_new(path, raw):
    with open(path, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def checked(raw, pin, label):
    require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"],
            "whole bytes/hash mismatch: " + label)
    return raw


def zip_member(z, name, pin):
    entries = z.infolist()
    names = [item.filename for item in entries]
    require(len(names) == len(set(names)) and name in names, "unique original ZIP member")
    info = z.getinfo(name)
    require(info.file_size == pin["bytes"], "original member extent")
    return checked(z.read(name), pin, name)


def parent_payload(npz):
    with zipfile.ZipFile(io.BytesIO(npz)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and names.count("parent_q.npy") == 1,
                "single parent array")
        info = z.getinfo("parent_q.npy")
        require(info.file_size <= 8192, "bounded parent NPY")
        raw = z.read("parent_q.npy")
    require(raw[:6] == b"\x93NUMPY", "NPY magic")
    version = tuple(raw[6:8])
    require(version in ((1, 0), (2, 0)), "original NPY version")
    start, length = ((10, int.from_bytes(raw[8:10], "little")) if version == (1, 0)
                     else (12, int.from_bytes(raw[8:12], "little")))
    require(0 < length <= 4096, "bounded NPY header")
    header = ast.literal_eval(raw[start:start + length].decode("latin1"))
    require(header == {"descr": "<f8", "fortran_order": False, "shape": (3, 49)},
            "original parent Q shape/dtype/order")
    payload = raw[start + length:]
    require(len(payload) == WIDTH * 8, "original 147 parent words")
    return payload


def run(archive, protocol_path, expected_protocol_sha, output):
    wall_start, cpu_start = time.monotonic(), time.process_time()
    output = Path(output)
    output.mkdir(exist_ok=False)
    work = dict(original_parent_words_decoded=0, original_endpoint_words_decoded=0,
                exact_endpoint_differences=0, saved_slacks_decoded=0,
                saved_slack_comparisons=0, matrix_coefficients_decoded=0,
                new_row_dot_products=0, hidden_rows_read=0, model_or_head_forwards=0,
                DP_calls=0, optimizer_steps=0, new_candidate_words=0,
                new_worlds=0, native_numeric_qualifications=0)
    sequence = 0
    journal = open(output / "JOURNAL.safe.jsonl", "xb", buffering=0)

    def emit(kind, record):
        nonlocal sequence
        raw = encode({"sequence": sequence, "kind": kind, "record": record})
        require(journal.tell() + len(raw) <= 2 * 1024 * 1024, "journal byte cap")
        journal.write(raw)
        os.fsync(journal.fileno())
        sequence += 1

    try:
        raw_protocol = Path(protocol_path).read_bytes()
        require(digest(raw_protocol) == expected_protocol_sha, "frozen protocol SHA")
        protocol = parse_json(raw_protocol)
        require(protocol["status"] == "FROZEN_SINGLE_EVALUATION", "frozen protocol required")
        require(protocol["schema"] == "hepta-gd657-tight-reserve-protocol-v1",
                "protocol schema")
        root = Path(protocol_path).parent
        for name, pin in protocol["source_files"].items():
            checked((root / name).read_bytes(), pin, name)
        emit("SOURCE_AND_PROTOCOL_AUTHENTICATED", {
            "protocol_bytes": len(raw_protocol), "protocol_sha256": expected_protocol_sha,
            "source_files": protocol["source_files"],
            "python": platform.python_version(), "implementation": platform.python_implementation(),
        })
        path = Path(archive)
        require(path.stat().st_size == protocol["original_archive"]["bytes"],
                "original archive extent")
        original = checked(path.read_bytes(), protocol["original_archive"], "GD128 original ZIP")
        emit("ORIGINAL_ARCHIVE_AUTHENTICATED", protocol["original_archive"])
        with zipfile.ZipFile(io.BytesIO(original)) as z:
            members = {name: zip_member(z, name, pin)
                       for name, pin in protocol["members_read"].items()}
        result = parse_json(members["RESULT.json"])
        trace = parse_json(members["FULL_PRIVATE_TRACE.json"])
        system = parse_json(members["ORIGINAL_system.bin"])
        require(result["status"] == "COMPLETE", "original complete adapter")
        require(result["complete_original_census"] == EXPECTED_CENSUS,
                "complete original 128-step and all657 census")
        science = result["scientific_result"]
        require(science["status"] == "COMPLETE" and science["iterations"] == 128
                and science["candidate_endpoint_index"] == 128, "fixed original endpoint")
        require(science["accepted_recorded_inner_cell"] is False
                and science["accepted_original_R0"] is False
                and science["source_numeric_enclosure_conditions_requalified"] is False,
                "preserve original rejection and numeric scope")
        require(trace["rows_completed"] == 657 and trace["iterations_completed"] == 128
                and trace["final_RN_completed"] == 147, "complete saved trace census")
        require(system["rows"] == 657 and system["dimensions"] == WIDTH
                and system["fit"] == 53 and len(system["worlds"]) == 32
                and system["method_sha256"] == protocol["original_method_sha256"],
                "original known32 policy-cell identity")
        identities = system["identities"]
        require(len(identities) == 657, "all original row identities")
        for identity in identities:
            winner, rival = identity["winner"], identity["rival"]
            require(type(winner) is int and type(rival) is int and 0 <= winner < 6
                    and 0 <= rival < 6 and winner != rival
                    and (winner in (1, 2, 3) or rival in (1, 2, 3))
                    and identity["strict_tie_margin_required"] is (winner > rival),
                    "original row has at least one mutable head and same tie order")
        emit("ORIGINAL_COMPLETE_AUDIT_BOUND", {
            "census": EXPECTED_CENSUS, "original_method_sha256": system["method_sha256"],
            "worlds": 32, "rows": 657, "original_inner_accepted": False,
            "original_R0_accepted": False, "source_numeric_requalified": False,
        })
        parent = checked(parent_payload(members["ORIGINAL_matrix.bin"]),
                         protocol["parent_payload"], "parent Q147 payload")
        endpoint = members["REPRESENTED_Q147.f64"]
        q0_words = tuple(x[0] for x in struct.iter_unpack("<Q", parent))
        q_words = tuple(x[0] for x in struct.iter_unpack("<Q", endpoint))
        require(len(q0_words) == WIDTH and len(q_words) == WIDTH,
                "complete parent and fixed endpoint")
        require(tuple(trace["final_words"]) == q_words
                and science["represented_Q_sha256"] == digest(endpoint),
                "same saved final147 words")
        q0, q = [], []
        for word in q0_words:
            q0.append(rational_word(word))
            work["original_parent_words_decoded"] += 1
        for word in q_words:
            q.append(rational_word(word))
            work["original_endpoint_words_decoded"] += 1
        require(len(trace["represented_delta"]) == WIDTH, "complete represented delta")
        d = []
        for i in range(WIDTH):
            value = bounded(q[i] - q0[i])
            work["exact_endpoint_differences"] += 1
            require(value == fraction(trace["represented_delta"][i]),
                    "saved exact represented difference")
            d.append(value)
        B0 = bounded(sum(map(abs, q0), Fraction(0)) / 2)
        D = max(map(abs, d))
        endpoint_audit = science["represented_endpoint"]
        require(B0 == fraction(trace["B0"]), "original B0 exact identity")
        require(D == fraction(endpoint_audit["maximum_absolute_coordinate"]),
                "same original represented maximum coordinate")
        require(len(trace["represented_slacks"]) == 657, "all657 saved exact slacks")
        slacks = []
        for saved in trace["represented_slacks"]:
            slacks.append(fraction(saved))
            work["saved_slacks_decoded"] += 1
        s = slacks[0]
        for value in slacks[1:]:
            work["saved_slack_comparisons"] += 1
            if value < s:
                s = value
        negative = [i for i, value in enumerate(slacks) if value < 0]
        require(s == fraction(endpoint_audit["minimum_slack"])
                and negative == endpoint_audit["negative_rows"]
                and len(negative) == 18, "same original minimum and rejected rows")
        require(endpoint_audit["within_B0_coordinate_box"] is True
                and endpoint_audit["within_original_l2_ball"] is False,
                "original domains unchanged")
        emit("SAVED_ENDPOINT_SCALARS_AUTHENTICATED", {
            "parent_payload_sha256": digest(parent), "endpoint_sha256": digest(endpoint),
            "B0": pair(B0), "D": pair(D), "s": pair(s), "negative_rows": negative,
            "negative_strict_rows": sum(identities[i]["strict_tie_margin_required"]
                                        for i in negative), "work": dict(work),
        })
        require(0 <= D <= B0, "nonnegative per-head error improvement prerequisite")
        u = Fraction(1, 1 << 53)
        gamma98 = bounded(98 * u / (1 - 98 * u))
        kappa = bounded(Fraction(98, 1 << 1074) / (1 - 98 * u))
        reserve = bounded(gamma98 * (B0 - D))
        margin = bounded(s + reserve)
        T = bounded(51 * B0)
        intermediate_upper = bounded(T + gamma98 * T + kappa)
        max_finite = Fraction(((1 << 53) - 1) << 971)
        finite_guard = intermediate_upper < max_finite
        positive = margin > 0
        proof = {
            "B0": numeric_summary(B0), "D": numeric_summary(D),
            "saved_minimum_inner_slack": numeric_summary(s),
            "gamma98": pair(gamma98), "kappa": pair(kappa),
            "one_mutable_head_error_reserve": numeric_summary(reserve),
            "strict_gap_beyond_original_tau_lower_bound": numeric_summary(margin),
            "uniform_abs_products_bound_51B0": numeric_summary(T),
            "all_intermediates_upper_bound": pair(intermediate_upper),
            "max_finite": pair(max_finite), "within_B0_coordinate_box": True,
            "uniform_finite_sufficient_condition": finite_guard,
            "strict_positive_reserve_condition": positive,
        }
        emit("EXACT_RESERVE_CERTIFICATE", proof)
        for name, pin in protocol["source_files"].items():
            checked((root / name).read_bytes(), pin, name)
        checked(Path(protocol_path).read_bytes(),
                {"bytes": len(raw_protocol), "sha256": expected_protocol_sha}, "protocol after")
        checked(path.read_bytes(), protocol["original_archive"], "original archive after")
        final = {
            "schema": "hepta-gd657-tight-reserve-result-v1", "status": "COMPLETE",
            "certificate_status": ("CONDITIONAL_POSITIVE_SUPPORT_POLICY_CERTIFIED"
                                   if positive and finite_guard else "CERTIFICATE_ABSTAINED"),
            "original_archive": protocol["original_archive"],
            "source_protocol_sha256": expected_protocol_sha, "proof": proof, "work": work,
            "original_negative_inner_rows": negative,
            "original_inner_acceptance": False, "original_R0_acceptance": False,
            "new_inner_acceptance": False, "new_candidate_or_gradient": False,
            "original_failed_GD32_run_replayed": False,
            "original_complete_GD128_run_replayed": False,
            "native_machine_or_numpy_requalification": False,
            "full_value_graph_auxiliary_acceptance": False,
            "fresh_world_quality_or_trade_profit_claim": False,
            "scope": protocol["scope"], "premises": protocol["premises"],
            "source_and_input_after_unchanged": True,
            "self_cpu_before_final_result": time.process_time() - cpu_start,
            "wall_before_final_result": time.monotonic() - wall_start,
            "whole_child_cost_requires_owner_wait4": True,
        }
        emit("RESULT_RETURNED", final)
        save_new(output / "RESULT.safe.json", encode(final))
    except BaseException as exc:
        failure = {"schema": "hepta-gd657-tight-reserve-failure-v1",
                   "status": "FAILED_PREFIX", "exception": type(exc).__name__,
                   "message": str(exc), "work": work,
                   "self_cpu_before_failure_write": time.process_time() - cpu_start,
                   "wall_before_failure_write": time.monotonic() - wall_start}
        emit("FAILED_PREFIX", failure)
        save_new(output / "FAILURE.safe.json", encode(failure))
        raise
    finally:
        journal.close()


if __name__ == "__main__":
    require(len(sys.argv) == 5, "archive protocol protocol_sha output")
    run(*sys.argv[1:])
