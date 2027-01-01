"""One fixed independent Cell-gate audit; no production imports or model calls."""
import argparse
import base64
import hashlib
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
from pathlib import Path

SCHEMA = "pft.cell-gate.independent-common-denominator-audit.v1"
PINS = {
    "AFFINE_INPUT.json": (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"),
    "CONSTRUCTOR_ACTUAL.json": (94744, "e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6"),
    "RULES_V1.json": (2391, "4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01"),
    "INPUT_IDENTITIES_V1.json": (14501, "b90e6a16ac2c2a52c50eedeec90ebf9e0db13ebe2a0cf0ac3dbf71e4b5d956b2"),
}
CAPSULE = (42008, "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8")
BODY = (7776, "61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744")
PATCH = (1536, "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7")
DEN = 1 << 133
MAX_U = 1 << 157
MAX_Q = 1 << 24
MAX_D2 = 1 << 57
OUTPUT_CAP = 262144
SEGMENTS = (("teacher_hidden", 12, 0, 6144), ("protect_hidden", 32, 6144, 16384), ("parent_new32_hidden", 32, 25624, 16384))

class AuditFailure(Exception):
    pass

def need(ok, code):
    if not ok:
        raise AuditFailure(code)

def bump(trace, key, amount=1):
    trace[key] = trace.get(key, 0) + amount

def identity(raw, trace):
    bump(trace, "hashes_attempted")
    value = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    bump(trace, "hashes_returned")
    bump(trace, "bytes_hashed", len(raw))
    return value

def check_identity(raw, expected, trace, label):
    actual = identity(raw, trace)
    need(actual == {"bytes": expected[0], "sha256": expected[1]}, "IDENTITY_" + label)
    return actual

def read_bounded(path, cap, trace):
    bump(trace, "file_reads_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(stat.S_ISREG(os.fstat(fd).st_mode), "NOT_REGULAR")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            raw = stream.read(cap + 1)
            bump(trace, "file_reads_returned")
            bump(trace, "file_bytes_returned", len(raw))
        need(len(raw) <= cap, "FILE_CAP")
        bump(trace, "file_reads_validated")
        return raw
    finally:
        if fd is not None:
            os.close(fd)

def object_pairs(items):
    value = {}
    for key, item in items:
        need(key not in value, "DUPLICATE_JSON_KEY")
        value[key] = item
    return value

def parse(raw, trace):
    bump(trace, "json_parse_attempted")
    def bad_constant(value):
        raise AuditFailure("NONFINITE_JSON_CONSTANT")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs, parse_constant=bad_constant)
    bump(trace, "json_parse_returned")
    return value

def decode_b64(text, cap, trace):
    need(type(text) is str and len(text) <= 4 * ((cap + 2) // 3), "BASE64_CAP")
    bump(trace, "base64_decodes_attempted")
    raw = base64.b64decode(text, validate=True)
    bump(trace, "base64_decodes_returned")
    bump(trace, "base64_bytes_returned", len(raw))
    need(len(raw) <= cap and base64.b64encode(raw).decode("ascii") == text, "BASE64_CANONICAL")
    return raw

def dec(text, max_abs):
    need(type(text) is str and 0 < len(text) <= 32, "DECIMAL_TYPE_OR_CAP")
    value = int(text, 10)
    need(str(value) == text and abs(value) <= max_abs, "DECIMAL_CANONICAL_OR_CAP")
    return value

def reference_quantize(word, trace):
    """Decode absolute F32 into exact integer units 2^-149, then divmod 2^133."""
    bump(trace, "quant_words_attempted")
    need(type(word) is int and 0 <= word < (1 << 32), "WORD")
    mag = word & 0x7fffffff
    need(mag < 0x7f800000, "OLD_ANCHOR_NONFINITE")
    need(mag <= 0x43800000, "OLD_ANCHOR_OUTSIDE_DOMAIN")
    exponent = (mag >> 23) & 255
    fraction = mag & 0x7fffff
    units = fraction if exponent == 0 else ((1 << 23) + fraction) << (exponent - 1)
    need(0 <= units <= MAX_U, "UNIT_BOUND")
    quotient, remainder = divmod(units, DEN)
    bump(trace, "quant_divmods")
    twice = 2 * remainder
    if twice > DEN:
        quotient += 1
        bump(trace, "round_above_half")
    elif twice == DEN:
        if quotient % 2:
            quotient += 1
            bump(trace, "round_tie_up")
        else:
            bump(trace, "round_tie_even_down")
    else:
        bump(trace, "round_below_half")
    value = -quotient if word & 0x80000000 else quotient
    bump(trace, "quant_words_returned")
    need(-MAX_Q <= value <= MAX_Q, "QUANTIZED_BOUND")
    bump(trace, "quant_words_validated")
    return value

def distance(left, right, trace, prefix):
    need(len(left) == len(right) == 128, "DISTANCE_DIMENSION")
    bump(trace, prefix + "_pairs_attempted")
    total = 0
    for a, b in zip(left, right):
        bump(trace, prefix + "_coordinates_attempted")
        delta = a - b
        square = delta * delta
        total += square
        bump(trace, prefix + "_arithmetic_returned", 3)
        need(abs(delta) <= (1 << 25) and square <= (1 << 50) and total <= MAX_D2, "DISTANCE_BOUND")
        bump(trace, prefix + "_coordinates_validated")
    bump(trace, prefix + "_pairs_returned")
    return total

def perform(raws, report):
    trace = report["trace"]
    source = parse(raws["AFFINE_INPUT.json"], trace)
    actual = parse(raws["CONSTRUCTOR_ACTUAL.json"], trace)
    rules = parse(raws["RULES_V1.json"], trace)
    ids = parse(raws["INPUT_IDENTITIES_V1.json"], trace)
    need(source["schema"] == "pft.exact-affine.actual-reuse-input.v1" and source["source_audit_accepted"] is True, "AFFINE_SCHEMA")
    need(source["head_row_ids"] == [0, 2502, 4797], "ROW_IDS")
    need(rules["schema"] == "pft.cell-gated-head.rule.v1" and rules["dimension"] == 128 and rules["scale"] == 65536 and rules["radius_divisor"] == 4, "RULE_SCOPE")
    need(ids["schema"] == "pft.cell-gated-head.input-identities.v1", "IDENTITIES_SCHEMA")
    need(actual["schema"] == "pft.cell-gated-head.v8-owning-run.v1" and actual["attempts"] == 1 and actual["thrown"] is None, "ACTUAL_SCHEMA")
    need(actual["source_blob"] == "a765da58cc439521b2a5a52e272480b09eb39406" and actual["source_sha256"] == "9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301", "ACTUAL_SOURCE")
    need(actual["old_rule_commit"] == "6b3a5c9a147a8da05e23883e0dad0291989ae8a4", "RULE_COMMIT")
    need(actual["model_calls"] == actual["new64_input_reads"] == 0 and actual["native_gated_module_executed"] is False, "ACTUAL_SCOPE")
    result = actual["output"]["result"]
    need(result["schema"] == "pft.cell-gated-head.v8-construction.v1" and result["status"] == "completed" and result["completed"] is True, "CONSTRUCTION_INCOMPLETE")
    need(result["rule_sha256"] == PINS["RULES_V1.json"][1] and result["input_identities_sha256"] == PINS["INPUT_IDENTITIES_V1.json"][1], "ACTUAL_INPUT_PINS")
    capsule = source["capsule"]
    need(capsule["schema"] == "pft.kl.exact-lift-reuse-capsule.v1" and len(capsule["segments"]) == 6, "CAPSULE_SCHEMA")
    data = decode_b64(capsule["data_base64"], CAPSULE[0], trace)
    need(check_identity(data, CAPSULE, trace, "CAPSULE") == capsule["data_identity"], "CAPSULE_DECLARATION")
    body = decode_b64(result["numeric_body_base64"], BODY[0], trace)
    need(check_identity(body, BODY, trace, "BODY") == result["numeric_body"], "BODY_DECLARATION")
    check_identity(body[6240:], PATCH, trace, "ABSOLUTE_PATCH")
    need(len(result["anchors"]) == 76 and len(ids["segments"]) == 3, "ANCHOR_COUNTS")
    quantized = []
    report["quantized_anchors_i32_decimal"] = []
    report["anchor_row_identities"] = []
    for segment_index, (name, rows, offset, count) in enumerate(SEGMENTS):
        matches = [s for s in capsule["segments"] if s["name"] == name]
        need(len(matches) == 1, "SEGMENT_UNIQUE")
        meta = matches[0]
        need(meta == ids["segments"][segment_index], "SEGMENT_SHARED_IDENTITY")
        need(meta["offset"] == offset and meta["bytes"] == count and meta["array"]["shape"] == [rows, 128] and meta["array"]["dtype"] == "float32" and meta["array"]["bytes"] == count, "SEGMENT_LAYOUT")
        raw = data[offset:offset + count]
        need(identity(raw, trace) == {"bytes": count, "sha256": meta["array"]["sha256"]}, "SEGMENT_SHA")
        need(len(meta["row_payload_sha256"]) == rows, "ROW_HASH_COUNT")
        for row in range(rows):
            anchor_index = len(quantized)
            row_raw = raw[row * 512:(row + 1) * 512]
            pin = check_identity(row_raw, (512, meta["row_payload_sha256"][row]), trace, "ROW")
            expected_anchor = {"role": name, "source_row": row, "protection_index": None if anchor_index < 12 else anchor_index - 12, "raw_identity": pin, "valid": True, "invalid": None}
            need(result["anchors"][anchor_index] == expected_anchor, "PRODUCTION_ANCHOR_METADATA")
            bump(trace, "vectors_attempted")
            values = [reference_quantize(word, trace) for word in struct.unpack("<128I", row_raw)]
            quantized.append(values)
            report["quantized_anchors_i32_decimal"].append([str(v) for v in values])
            report["anchor_row_identities"].append(expected_anchor)
            bump(trace, "vectors_returned")
    need(len(quantized) == 76, "QUANTIZED_COUNT")
    centers = [list(v) for v in struct.iter_unpack("<128i", body[:6144])]
    radii = list(struct.unpack("<12Q", body[6144:6240]))
    need(len(result["centers_i32_decimal"]) == len(centers) == 12, "CENTER_COUNT")
    for row in range(12):
        need(len(result["centers_i32_decimal"][row]) == 128, "CENTER_WIDTH")
        reported = [dec(v, MAX_Q) for v in result["centers_i32_decimal"][row]]
        need(reported == centers[row] == quantized[row], "TEACHER_CENTER")
        bump(trace, "teacher_center_values_compared", 128)
    need(len(result["distance_rows_decimal"]) == len(result["minimum_distances_decimal"]) == len(result["nearest_protection_index"]) == len(result["radii_decimal"]) == 12, "DISTANCE_RESULT_SHAPE")
    report["construction_distance_rows_decimal"] = []
    report["minimum_distances_decimal"] = []
    report["nearest_protection_index"] = []
    report["radii_decimal"] = []
    for row in range(12):
        need(len(result["distance_rows_decimal"][row]) == 64, "DISTANCE_ROW_WIDTH")
        values = []
        report["construction_distance_rows_decimal"].append(values)
        for column in range(64):
            value = distance(quantized[row], quantized[12 + column], trace, "construction")
            values.append(str(value))
            need(value == dec(result["distance_rows_decimal"][row][column], MAX_D2), "DISTANCE_MISMATCH")
            bump(trace, "construction_distances_compared")
        distances = [int(v) for v in values]
        best, best_index = distances[0], 0
        for column in range(1, 64):
            bump(trace, "minimum_comparisons")
            if distances[column] < best:
                best, best_index = distances[column], column
        need(best > 0, "TEACHER_PROTECTION_COLLISION")
        radius = best // 4
        bump(trace, "radius_divisions")
        need(radius < best and radius <= (1 << 55), "RADIUS_BOUND")
        need(best == dec(result["minimum_distances_decimal"][row], MAX_D2) and best_index == result["nearest_protection_index"][row], "MINIMUM_MISMATCH")
        need(radius == radii[row] == dec(result["radii_decimal"][row], 1 << 55), "RADIUS_MISMATCH")
        report["minimum_distances_decimal"].append(str(best))
        report["nearest_protection_index"].append(best_index)
        report["radii_decimal"].append(str(radius))
    need(result["collision_teacher_indices"] == [], "COLLISION_LIST")
    flat = [v for row in quantized[:12] for v in row]
    rebuilt = struct.pack("<1536i", *flat) + struct.pack("<12Q", *radii) + body[6240:]
    need(rebuilt == body, "BODY_REBUILD_BYTES")
    report["reconstructed_body_identity"] = check_identity(rebuilt, BODY, trace, "REBUILT_BODY")
    report["absolute_patch_identity"] = {"bytes": PATCH[0], "sha256": PATCH[1]}
    report["queries"] = []
    for index, query in enumerate(quantized):
        bump(trace, "queries_attempted")
        values, inside = [], []
        report["queries"].append({"anchor_index": index, "distance_decimal": values, "inside_cells": inside, "route": None})
        for cell in range(12):
            value = distance(query, centers[cell], trace, "query")
            values.append(str(value))
            bump(trace, "query_closed_ball_comparisons")
            if value <= radii[cell]:
                inside.append(cell)
        route = 1 if inside else 0
        report["queries"][-1]["route"] = route
        bump(trace, "queries_returned")
        need(route == (1 if index < 12 else 0), "QUERY_ROUTE")
        bump(trace, "queries_validated")
    expected = {"quant_words_attempted": 9728, "quant_words_returned": 9728, "quant_words_validated": 9728, "quant_divmods": 9728,
                "vectors_attempted": 76, "vectors_returned": 76, "teacher_center_values_compared": 1536,
                "construction_pairs_attempted": 768, "construction_pairs_returned": 768, "construction_coordinates_validated": 98304,
                "construction_arithmetic_returned": 294912, "construction_distances_compared": 768, "minimum_comparisons": 756, "radius_divisions": 12,
                "query_pairs_attempted": 912, "query_pairs_returned": 912, "query_coordinates_validated": 116736,
                "query_arithmetic_returned": 350208, "query_closed_ball_comparisons": 912,
                "queries_attempted": 76, "queries_returned": 76, "queries_validated": 76}
    need(all(trace.get(key) == value for key, value in expected.items()), "ACCOUNTING")
    report["checks"] = {"teacher_center_values_equal": 1536, "construction_distances_equal": 768, "radii_equal": 12, "body_bytes_equal": 7776,
                        "teacher_queries_route_one": 12, "protection_queries_route_zero": 64,
                        "protect_quantized_words_compared_to_production_output": 0,
                        "protect_quantized_words_independently_computed": 8192}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--freeze-sha", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    wall0 = time.perf_counter()
    report = {"schema": SCHEMA, "status": "entered", "accepted": False, "execution_language": "CPython standard-library integers",
              "reference_js_executed": False, "trace": {}, "errors": [], "inputs_before": {}, "inputs_after": {},
              "model_calls": 0, "tokenizer_calls": 0, "new64_reads": 0, "npz_reads": 0, "production_constructor_calls": 0, "native_gated_module_executed": False}
    trace = report["trace"]
    base = Path(args.inputs)
    out = Path(args.out)
    checked = []
    def alarm_handler(signum, frame):
        raise AuditFailure("WALL_BUDGET")
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (524288, 524288))
        signal.signal(signal.SIGALRM, alarm_handler)
        signal.alarm(30)
        out.mkdir(parents=False, exist_ok=False)
        need(len(args.freeze_sha) == 64 and all(c in "0123456789abcdef" for c in args.freeze_sha), "FREEZE_SHA")
        freeze_raw = read_bounded(base / "SOURCE_INPUT_FREEZE_V1.json", 32768, trace)
        freeze_identity = identity(freeze_raw, trace)
        need(freeze_identity["sha256"] == args.freeze_sha, "FREEZE_PIN")
        freeze = parse(freeze_raw, trace)
        report["freeze_identity"] = freeze_identity
        checked.append((base / "SOURCE_INPUT_FREEZE_V1.json", freeze_identity))
        own = Path(__file__)
        own_raw = read_bounded(own, 32768, trace)
        own_pin = identity(own_raw, trace)
        need(own_pin == freeze["source"], "SOURCE_PIN")
        report["source_identity"] = own_pin
        checked.append((own, own_pin))
        need(freeze["input_pins"] == {name: {"bytes": n, "sha256": sha} for name, (n, sha) in PINS.items()}, "FREEZE_INPUTS")
        raws = {}
        for name, pin in PINS.items():
            raw = read_bounded(base / name, pin[0], trace)
            actual_pin = check_identity(raw, pin, trace, name)
            report["inputs_before"][name] = actual_pin
            checked.append((base / name, actual_pin))
            raws[name] = raw
        bump(trace, "audit_calls_attempted")
        perform(raws, report)
        bump(trace, "audit_calls_returned")
        need(time.perf_counter() - wall0 < 30, "LATE_WALL_TERMINAL")
        report["status"] = "completed"
    except BaseException as error:
        report["status"] = "failed"
        report["errors"].append({"type": type(error).__name__, "message": str(error)[:512]})
    finally:
        signal.alarm(0)
        for path, pin in checked:
            try:
                raw = read_bounded(path, pin["bytes"], trace)
                actual_pin = identity(raw, trace)
                report["inputs_after"][path.name] = actual_pin
                need(actual_pin == pin, "POST_IDENTITY_" + path.name)
            except BaseException as error:
                report["errors"].append({"type": type(error).__name__, "message": str(error)[:512]})
                report["status"] = "failed"
        if time.perf_counter() - wall0 >= 30:
            report["errors"].append({"type": "AuditFailure", "message": "LATE_POST_IDENTITY_WALL"})
            report["status"] = "failed"
        report["accepted"] = report["status"] == "completed" and not report["errors"]
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["cost"] = {"wall_seconds": time.perf_counter() - wall0, "process_user_seconds": usage.ru_utime, "process_system_seconds": usage.ru_stime,
                          "max_rss_KiB": usage.ru_maxrss, "scope": "same process through post-identity reads; excludes final JSON encoding/write/fsync/stdout and process exit"}
        report["runtime"] = {"python": sys.version, "executable": sys.executable, "platform": sys.platform}
        report["scope"] = "one fixed independent integer audit; cached independently quantized 76 vectors reused for 76 full twelve-ball queries; no extra word quantization or production replay"
        encoded = (json.dumps(report, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        if len(encoded) > OUTPUT_CAP:
            raise AuditFailure("OUTPUT_CAP")
        with open(out / "INDEPENDENT_RESULT_V1.json", "xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        summary = {"schema": SCHEMA, "accepted": report["accepted"], "result": {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()},
                   "checks": report.get("checks"), "cost": report["cost"], "errors": report["errors"]}
        line = json.dumps(summary, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        need(len(line.encode("utf-8")) <= 4096, "STDOUT_CAP")
        print(line, flush=True)
    return 0 if report["accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
