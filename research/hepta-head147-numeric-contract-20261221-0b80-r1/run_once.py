"""One bounded synthetic Fraction/IEEE qualification; no solver or model."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time


EVENT = "wsp0b80-head147-numeric-contract-toy-v1"
EXPECTED_CASE_IDS = [
    "binary64_sequential_sum_parent_argmax",
    "observed_gap_error_identity",
    "rounded_observed_gap_extra_term",
    "strict_tie_half_min_subnormal",
    "stored_f64_radius_is_independent",
    "qp_exact_optimum_2d", "qp_feasible_positive_gap_2d",
    "qp_infeasible_primal_must_reject", "qp_negative_dual_must_reject",
    "qp_negative_A_sign_1d", "qp_zero_row_feasible",
    "qp_empty_set_zero_gap_must_reject",
]
SOURCE_ROOT = Path(__file__).resolve().parent
OUTPUT_CAP = 192 * 1024
FILE_CAP = 64 * 1024
COUNTS = {"check_cases_completed": 0, "float_additions_attempted": 0,
          "float_additions_completed": 0, "fraction_to_float_attempted": 0,
          "fraction_to_float_completed": 0, "qp_point_checks_attempted": 0,
          "qp_point_checks_completed": 0, "optimizer_iterations": 0,
          "model_forward": 0, "encoder": 0, "DP": 0, "new_worlds": 0,
          "native_hia_calls": 0, "random_draws": 0}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def cpu_seconds():
    u = resource.getrusage(resource.RUSAGE_SELF)
    return u.ru_utime + u.ru_stime


def timeout_handler(signum, frame):
    raise TimeoutError("nine-second Python guard expired; no retry")


def exact(x):
    check(type(x) is float and math.isfinite(x), "finite builtin float required")
    return Fraction.from_float(x)


def parse_q(x):
    check(type(x) is str and len(x) <= 512, "bounded rational text required")
    q = Fraction(x)
    check(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 4096,
          "rational bit cap")
    return q


def word_float(word):
    check(type(word) is str and len(word) == 16 and
          all(c in "0123456789abcdef" for c in word), "exact F64 word required")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    check(math.isfinite(value), "nonfinite word rejected")
    return value


def float_word(value):
    check(type(value) is float and math.isfinite(value), "finite result required")
    return struct.pack(">d", value).hex()


def add(a, b):
    COUNTS["float_additions_attempted"] += 1
    result = a + b
    COUNTS["float_additions_completed"] += 1
    return result


def to_float(q):
    COUNTS["fraction_to_float_attempted"] += 1
    result = float(q)
    COUNTS["fraction_to_float_completed"] += 1
    return result


def dot(a, b):
    check(len(a) == len(b), "dot dimensions")
    return sum((x * y for x, y in zip(a, b)), Fraction(0))


def first_argmax(q):
    winner = 0
    for i in range(1, len(q)):
        if q[i] > q[winner]:
            winner = i
    return winner


def qp_point(row):
    COUNTS["qp_point_checks_attempted"] += 1
    A = [[parse_q(x) for x in line] for line in row["A"]]
    b, d, delta, lam = (list(map(parse_q, row[k])) for k in ("b", "d", "delta", "lambda"))
    n, m = len(d), len(A)
    check(1 <= n <= 2 and 1 <= m <= 3 and len(b) == m and len(lam) == m
          and len(delta) == n and all(len(line) == n for line in A), "QP fixture shape")
    slack = [dot(line, delta) - bi for line, bi in zip(A, b)]
    primal = all(x >= 0 for x in slack)
    dual = all(x >= 0 for x in lam)
    u = [sum((A[i][j] * lam[i] for i in range(m)), Fraction(0)) for j in range(n)]
    diff = [x - y for x, y in zip(delta, d)]
    residual = [x - y for x, y in zip(diff, u)]
    P = dot(diff, diff) / 2
    D = dot(lam, [bi - dot(line, d) for line, bi in zip(A, b)]) - dot(u, u) / 2
    algebra_gap = P - D
    residual_gap = dot(residual, residual) / 2 + dot(lam, slack)
    check(algebra_gap == residual_gap, "exact primal-dual identity")
    e = row["expected"]
    check(primal == e["primal_feasible"] and dual == e["dual_feasible"], "feasibility rejection mismatch")
    for name, value in (("P", P), ("D", D), ("algebra_gap", algebra_gap)):
        check(value == parse_q(e[name]), "known exact " + name + " mismatch")
    qualifies = primal and dual
    distance2 = None
    optimum_objective = None
    if qualifies:
        check(algebra_gap >= 0, "feasible pair has negative gap")
        optimum = list(map(parse_q, row["known_optimum"]))
        check(len(optimum) == n and all(dot(line, optimum) >= bi for line, bi in zip(A, b)),
              "known optimum must be feasible")
        optimum_diff = [x - y for x, y in zip(optimum, d)]
        optimum_objective = dot(optimum_diff, optimum_diff) / 2
        check(optimum_objective == D, "fixture optimum independently equals dual lower bound")
        distance2 = dot([x - y for x, y in zip(delta, optimum)],
                        [x - y for x, y in zip(delta, optimum)])
        check(distance2 <= 2 * algebra_gap, "known-point strong-convex distance check")
    else:
        check(row["known_optimum"] is None, "reject fixture cannot assert a distance guarantee")
    COUNTS["qp_point_checks_completed"] += 1
    return {"id": row["id"], "primal_feasible": primal, "dual_feasible": dual,
            "qualifies_primal_dual_bound": qualifies, "P": str(P), "D": str(D),
            "algebra_gap": str(algebra_gap), "residual_gap": str(residual_gap),
            "slack": list(map(str, slack)), "stationarity_residual": list(map(str, residual)),
            "optimality_gap_upper": str(algebra_gap) if qualifies else None,
            "known_optimum_objective": str(optimum_objective) if optimum_objective is not None else None,
            "known_optimum_distance_squared": str(distance2) if distance2 is not None else None,
            "distance_squared_upper": str(2 * algebra_gap) if qualifies else None,
            "check_passed": True}


def run_fixtures(fixtures, write_file, rows):
    check(fixtures["case_count"] == 12 and len(fixtures["qp_cases"]) == 7, "fixed fixture inventory")
    w = {k: word_float(v) for k, v in fixtures["binary64_words"].items()}
    parent0 = add(add(w["one"], w["half_ulp_at_one"]), w["minus_one"])
    candidate0 = add(add(w["one"], w["minus_one"]), w["half_ulp_at_one"])
    competitor = w["competitor"]
    half_subnormal = exact(w["min_subnormal"]) / 2
    rounded_half = to_float(half_subnormal)
    radius = Fraction(3, 1 << 54)
    planned_weight = Fraction(1) + radius
    rounded_weight = to_float(planned_weight)
    output_values = {"parent_action0": parent0, "candidate_action0": candidate0,
                     "action1": competitor, "rounded_half_min_subnormal": rounded_half,
                     "rounded_radius_candidate": rounded_weight}
    words = {k: float_word(v) for k, v in output_values.items()}
    ordered = list(fixtures["expected_stored_words"])
    packed = b"".join(bytes.fromhex(words[k]) for k in ordered)
    path = write_file("TOY_WORDS.f64be", packed)
    stored = path.read_bytes()
    check(stored == packed and len(stored) == 40, "toy F64 stored-byte readback")
    check(words == fixtures["expected_stored_words"],
          "declared IEEE words not observed; actual=" + json.dumps(words, sort_keys=True))
    saved = {k: word_float(stored[8*i:8*i+8].hex()) for i, k in enumerate(ordered)}
    def record(row):
        check(row["id"] == EXPECTED_CASE_IDS[len(rows)], "fixed check order")
        rows.append(row)
        COUNTS["check_cases_completed"] += 1

    exact0 = exact(w["one"]) + exact(w["half_ulp_at_one"]) + exact(w["minus_one"])
    actual_parent = [saved["parent_action0"], saved["action1"]]
    exact_parent = [exact0, exact(saved["action1"])]
    check(exact0 == Fraction(1, 1 << 53) and actual_parent[0] == 0.0
          and first_argmax(actual_parent) == 1 and first_argmax(exact_parent) == 0,
          "sequential parent argmax toy")
    record({"id": EXPECTED_CASE_IDS[0], "exact_action0": str(exact0),
            "actual_words": words, "actual_parent_argmax": 1, "ideal_parent_argmax": 0,
            "actual_checkpoint_claim": False, "check_passed": True})

    actual_candidate = [saved["candidate_action0"], saved["action1"]]
    ep = [exact(actual_parent[i]) - exact_parent[i] for i in range(2)]
    ec = [exact(actual_candidate[i]) - exact_parent[i] for i in range(2)]
    m = exact(actual_parent[1]) - exact(actual_parent[0])
    actual_gap = exact(actual_candidate[1]) - exact(actual_candidate[0])
    residual = ec[1] - ec[0] - ep[1] + ep[0]
    check(m == Fraction(1, 1 << 54) and residual == -Fraction(1, 1 << 53)
          and actual_gap == m + residual == -Fraction(1, 1 << 54), "error identity toy")
    record({"id": EXPECTED_CASE_IDS[1], "delta": "0", "observed_parent_gap_exact": str(m),
            "error_difference": str(residual), "actual_candidate_gap_exact": str(actual_gap),
            "candidate_argmax": first_argmax(actual_candidate), "same_producer_claim": False,
            "check_passed": True})

    gap_exact = exact(w["one"]) - (-exact(w["half_ulp_at_one"]))
    gap_rounded = add(w["one"], w["half_ulp_at_one"])
    extra = gap_exact - exact(gap_rounded)
    check(extra == Fraction(1, 1 << 53), "extra observed-gap rounding term")
    record({"id": EXPECTED_CASE_IDS[2], "exact_observed_gap": str(gap_exact),
            "rounded_gap_word": float_word(gap_rounded), "missing_term": str(extra), "check_passed": True})

    candidate_tie_gap = Fraction(0)
    exact_guard_accepts = candidate_tie_gap >= half_subnormal
    rounded_guard_accepts = candidate_tie_gap >= exact(saved["rounded_half_min_subnormal"])
    tie_winner = first_argmax([0.0, 0.0])
    check(half_subnormal > 0 and half_subnormal == Fraction(1, 1 << 1075)
          and saved["rounded_half_min_subnormal"] == 0.0 and not exact_guard_accepts
          and rounded_guard_accepts and tie_winner == 0,
          "strict margin must not underflow")
    record({"id": EXPECTED_CASE_IDS[3], "exact_margin": str(half_subnormal),
            "rounded_margin_word": words["rounded_half_min_subnormal"],
            "exact_strict_guard_accepts_zero_gap": exact_guard_accepts,
            "rounded_nonstrict_guard_accepts_zero_gap": rounded_guard_accepts,
            "parent_anchor_index": 1, "unsafe_smaller_index": 0,
            "zero_gap_first_legal_winner": tie_winner, "check_passed": True})

    stored_delta = exact(saved["rounded_radius_candidate"]) - exact(w["one"])
    check((planned_weight - 1) ** 2 == radius ** 2 and stored_delta ** 2 > radius ** 2,
          "storage must independently check parent-centered radius")
    record({"id": EXPECTED_CASE_IDS[4], "parent_word": float_word(w["one"]),
            "planned_delta": str(radius), "stored_delta": str(stored_delta),
            "radius_squared": str(radius**2), "stored_delta_squared": str(stored_delta**2),
            "continuous_point_in_ball": True, "stored_point_in_ball": False, "check_passed": True})
    for row in fixtures["qp_cases"]:
        record(qp_point(row))
    check([x["id"] for x in rows] == EXPECTED_CASE_IDS, "complete inventory")
    return rows


def main():
    guarded_start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(9)
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    protocol_path = Path(args.protocol)
    pb = protocol_path.read_bytes()
    check(len(pb) <= 64*1024 and digest(pb) == args.protocol_sha256, "protocol bytes")
    p = json.loads(pb)
    check(p["status"] == "FROZEN_APPROVED_ONCE" and p["event_id"] == EVENT, "frozen event approval")
    source = Path(__file__).read_bytes()
    check(digest(source) == p["source_sha256"], "runner source binding")
    input_bytes = 0
    for item in p["inputs"]:
        path = SOURCE_ROOT / item["path"]
        check(path.resolve().is_relative_to(SOURCE_ROOT) and not path.is_symlink(), "input containment")
        b = path.read_bytes()
        check(len(b) == item["bytes"] and digest(b) == item["sha256"], "input pin " + item["path"])
        input_bytes += len(b)
    check(input_bytes == p["input_bytes"] and len(p["inputs"]) == p["input_files"], "input accounting")
    profile = json.loads((SOURCE_ROOT / "PREPARATION_NUMERIC_PROFILE.json").read_bytes())
    actual = {"python_executable": sys.executable, "python_realpath": str(Path(sys.executable).resolve()),
              "python_binary_sha256": digest(Path(sys.executable).resolve().read_bytes()),
              "python_version": sys.version, "implementation": platform.python_implementation(),
              "machine": platform.machine(), "byteorder": sys.byteorder,
              "float_radix": sys.float_info.radix, "float_mant_dig": sys.float_info.mant_dig,
              "float_max_exp": sys.float_info.max_exp, "float_min_exp": sys.float_info.min_exp,
              "float_rounds": sys.float_info.rounds}
    check(all(actual[k] == profile[k] for k in actual), "numeric profile changed")
    check((actual["float_radix"], actual["float_mant_dig"], actual["float_max_exp"]) == (2,53,1024),
          "declared binary64 profile required")
    selected_cpu = profile["selected_cpu"]
    check(selected_cpu in os.sched_getaffinity(0), "frozen CPU unavailable")
    os.sched_setaffinity(0, {selected_cpu})
    check(os.sched_getaffinity(0) == {selected_cpu}, "one CPU affinity")
    output = Path(p["output_directory"])
    check(str(output) == "/tmp/wsp0b80-head147-numeric-contract-run-v1", "fixed output identity")
    output.mkdir(mode=0o700, exist_ok=False)
    written = []
    written_total = 0

    def write_file(name, data):
        nonlocal written_total
        check(Path(name).name == name and len(data) <= FILE_CAP, "output file cap")
        check(written_total + len(data) <= OUTPUT_CAP, "pre-write aggregate cap")
        path = output / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        written_total += len(data)
        written.append({"path": name, "bytes": len(data), "sha256": digest(data)})
        return path

    write_file("EVENT_STARTED.json", json_bytes({"event_id": EVENT, "protocol_sha256": digest(pb),
               "source_sha256": digest(source), "selected_cpu": selected_cpu, "retry_allowed": False}))
    success = False
    rows = []
    failure = None
    try:
        fixtures = json.loads((SOURCE_ROOT / "fixtures.json").read_bytes())
        run_fixtures(fixtures, write_file, rows)
        check(COUNTS["check_cases_completed"] == 12 and COUNTS["qp_point_checks_completed"] == 7
              and COUNTS["float_additions_completed"] == 5
              and COUNTS["fraction_to_float_completed"] == 2, "fixed completed cost counts")
        success = True
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    result = {"schema": "wsp.head147.numeric-contract.toy-result.v1", "event_id": EVENT,
              "status": "QUALIFIED_SYNTHETIC_ONLY" if success else "FAILED_PRESERVED_NO_RETRY",
              "protocol_sha256": digest(pb), "source_sha256": digest(source),
              "actual_profile": actual, "one_cpu_affinity": sorted(os.sched_getaffinity(0)),
              "rows": rows, "counts": dict(COUNTS), "failure": failure,
              "actual_checkpoint_or_producer_qualification": False,
              "continuous_surrogate_optimality_only": True,
              "cpu_seconds_before_outputs": cpu_seconds(),
              "guarded_wall_seconds_before_outputs": time.monotonic()-guarded_start,
              "maxrss_kib_before_outputs": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write_file("RESULT.json", json_bytes(result))
    write_file("OUTPUT_MANIFEST.json", json_bytes({"event_id": EVENT, "files": list(written),
               "scope": "manifest excludes itself; file and aggregate caps are checked before each write"}))
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check(time.monotonic()-guarded_start < 9, "late event cannot qualify")
    terminal = {"event_id": EVENT, "success": success, "counts": COUNTS,
                "output_bytes_including_manifest": written_total,
                "process_cpu_seconds_snapshot_after_fsync": cpu_seconds(),
                "python_guarded_wall_seconds_snapshot_after_fsync": time.monotonic()-guarded_start,
                "maxrss_kib_snapshot_after_fsync": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "timing_scope": "snapshot before terminal stdout flush and interpreter teardown; external timeout and tool exit retained"}
    print(json.dumps(terminal, sort_keys=True), flush=True)
    check(time.monotonic()-guarded_start < 9, "late terminal flush cannot qualify")
    signal.alarm(0)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
