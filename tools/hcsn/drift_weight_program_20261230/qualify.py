"""Create-only qualification; no scientific imports before source binding.

Numerical reference agreement is diagnostic, not the rational inclusion proof.
Native writes use exclusively owned synthetic buffers, never checkpoints.
"""

import argparse
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD_RESULT = "research/hcsn_free_boundary_flow_20261230/cloud/rog_zero_slope/zero_slope.json"
FAMILIES = (("neutral", Fraction(0)), ("constant_negative", Fraction(-1, 4)))
TARGETS = (Fraction(-1, 100), Fraction(1, 100), Fraction(-1, 40), Fraction(1, 40))
WIDTH_LIMIT = Fraction(1, 10**30)
SCHEMA = "hepta.hcsn.drift-weight-program-result.v1"


def serial(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if hasattr(value, "lo") and hasattr(value, "hi"):
        return {"lo": serial(value.lo), "hi": serial(value.hi)}
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_diagnostic": repr(value)}
    return value


def ratio(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("malformed exact ratio record")
    return Fraction(int(value["numerator"]), int(value["denominator"]))


class Checks:
    def __init__(self, result):
        self.result, self.names = result, set()

    def __call__(self, name, passed, details=None):
        if name in self.names:
            raise RuntimeError("duplicate check name: " + name)
        self.names.add(name)
        record = {"name": name, "passed": bool(passed)}
        if details is not None:
            record["details"] = serial(details)
        self.result["check_records"].append(record)
        if not record["passed"]:
            self.result["failures"].append(record)
        return record["passed"]


@contextmanager
def phase(result, name):
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        result["cost"]["phases"].append({"name": name,
            "wall_seconds": time.perf_counter() - wall,
            "cpu_seconds": time.process_time() - cpu})


def protocol_and_sources(result, check):
    path = HERE / "PROTOCOL.json"
    raw = path.read_bytes()
    protocol = json.loads(raw)
    result["protocol"] = {"path": str(path.relative_to(ROOT)),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "schema": protocol.get("schema"), "frozen": protocol.get("frozen")}
    good = check("protocol/frozen", protocol.get("frozen") is True)
    expected_shape = (protocol.get("schema") == "hepta.hcsn.drift-weight-program-protocol.v1"
        and protocol.get("families") == [{"name": n, "a": str(a)} for n, a in FAMILIES]
        and protocol.get("targets") == [str(d) for d in TARGETS]
        and protocol.get("fixed_parameters") == {"x": "1/2", "sigma": "3/4", "T": "2",
            "r": "1/4", "K": 8, "b": "0"}
        and protocol["acceptance"]["parameter_box"] == ["-1/4", "1/4"]
        and protocol["acceptance"]["target_interval_inside"] == ["0", "8"]
        and Fraction(protocol["acceptance"]["maximum_relative_response_error"]) == Fraction(1, 4)
        and protocol["acceptance"]["gram"] == [["2", "1"], ["1", "2/3"]]
        and protocol["references"]["previous_result"] == OLD_RESULT
        and protocol["references"]["mpmath_working_dps"] == 100
        and Fraction(protocol["arithmetic"]["oracle_absolute_width_limit"]) == WIDTH_LIMIT
        and [protocol[k] for k in ("expected_families", "expected_cases",
            "expected_no_change_controls", "expected_primitive_controls", "expected_rejections")]
            == [2, 8, 2, 12, 14])
    good = check("protocol/fixed_contract", expected_shape) and good
    sources = protocol["source_sha256"]
    required = {str((HERE / name).relative_to(ROOT)) for name in
                ("interval.py", "oracle.py", "proposal.py", "native.py", "qualify.py", "README.md")}
    required.add(OLD_RESULT)
    good = check("protocol/source_set", type(sources) is dict and required <= set(sources)
        and len(sources) == protocol["expected_bound_inputs_excluding_protocol"] == 11) and good
    for relative, expected in sorted(sources.items()):
        actual, size, error = None, None, None
        try:
            target = (ROOT / relative).resolve()
            if Path(relative).is_absolute() or ".." in Path(relative).parts or not target.is_relative_to(ROOT):
                raise ValueError("source path escapes the repository")
            data = target.read_bytes()
            actual, size = hashlib.sha256(data).hexdigest(), len(data)
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)
        result["source_sha256"][relative] = actual
        result["source_records"].append({"path": relative, "expected_sha256": expected,
                                        "actual_sha256": actual, "bytes": size, "error": error})
        good = check("source/" + relative, error is None and actual == expected) and good
    if not good:
        raise RuntimeError("protocol/source gate failed before scientific imports")
    return protocol


class MPPoints:
    """Count explicit function/constant entries, not all MP arithmetic."""
    def __init__(self, context):
        self.mp, self.counts = context, {}

    def call(self, name, *args):
        self.counts[name + "_attempts"] = self.counts.get(name + "_attempts", 0) + 1
        value = +self.mp.pi if name == "pi" else getattr(self.mp, name)(*args)
        self.counts[name + "_completed"] = self.counts.get(name + "_completed", 0) + 1
        return value

    def rational(self, value):
        return self.mp.mpf(value.numerator) / value.denominator

    def decimal(self, value):
        return self.mp.nstr(value, 105, strip_zeros=False)


def decimal_inside(enclosure, decimal):
    return enclosure.lo <= Fraction(decimal) <= enclosure.hi


def mp_family(a, book):
    x, sigma, horizon = book.mp.mpf("0.5"), book.mp.mpf("0.75"), book.mp.mpf(2)
    am, root2 = book.rational(a), book.call("sqrt", book.mp.mpf(2))
    values_f, values_fa, terms = [], [], []
    for n in range(1, 9):
        y, u = n * x, horizon - book.mp.mpf(n - 1) / 4
        scale = sigma * book.call("sqrt", u)
        left = book.call("erfc", (y + am * u) / (scale * root2)) / 2
        reflected = book.call("exp", -2 * am * y / sigma**2) * book.call(
            "erfc", (y - am * u) / (scale * root2)) / 2
        f, fa = left + reflected, -2 * y * reflected / sigma**2
        values_f.append(f)
        values_fa.append(fa)
        terms.append({"n": n, "F": book.decimal(f), "Fa": book.decimal(fa)})
    curvature = 8 * book.call("exp", book.mp.mpf("-0.5")) / (
        sigma**2 * book.call("sqrt", 2 * book.call("pi")))
    return {"terms": terms, "M": book.decimal(book.call("fsum", values_f)),
            "Ma": book.decimal(book.call("fsum", values_fa)),
            "curvature": book.decimal(curvature), "working_dps": book.mp.dps,
            "scope": "point formulas; decimal containment is not an interval proof"}


def primitive_controls(iv, book, result, check, counters):
    specs = [("pi", ()), ("sqrt", (Fraction(2),)),
             ("sqrt", (Fraction(9, 16),))]
    specs += [("exp", (v,)) for v in (Fraction(0), Fraction(-64), Fraction(64), Fraction(-1, 2))]
    specs += [("erfc", (s, q)) for s, q in ((0, Fraction(0)),
              (1, Fraction(1, 2)), (-1, Fraction(1, 2)),
              (1, Fraction(64)), (-1, Fraction(64)))]
    for index, (kind, args) in enumerate(specs):
        label = "primitive/" + str(index) + "/" + kind
        before = dict(counters)
        entry = {"name": label, "kind": kind, "arguments": serial(args), "status": "started"}
        result["primitive_controls"].append(entry)
        if kind == "pi":
            enclosure, reference = iv.pi(counters=counters), book.call("pi")
        elif kind == "erfc":
            enclosure = iv.erfc_signed_square(*args, counters=counters)
            reference = book.call("erfc", args[0] * book.call("sqrt", book.rational(args[1])))
        else:
            enclosure = getattr(iv, kind)(args[0], counters=counters)
            reference = book.call(kind, book.rational(args[0]))
        decimal = book.decimal(reference)
        entry.update(interval=serial(enclosure), reference_decimal=decimal,
            counter_delta={k: counters[k] - before[k] for k in counters}, status="completed")
        check(label + "/decimal_inside", decimal_inside(enclosure, decimal))


def verify_family(name, a, value, reference, old, protocol, check):
    prefix = "family/" + name
    for key in ("M", "Ma", "Mb", "curvature"):
        check(prefix + "/width/" + key, 0 <= value[key].hi - value[key].lo <= WIDTH_LIMIT)
    check(prefix + "/M_range", 0 <= value["M"].lo <= value["M"].hi <= 8)
    check(prefix + "/Ma_negative", value["Ma"].hi < 0)
    check(prefix + "/curvature_positive", value["curvature"].lo > 0)
    check(prefix + "/term_count", len(value["terms"]) == len(reference["terms"])
          == len(old["mpmath"]["terms"]) == 8)
    check(prefix + "/expected_counters", value["execution_counts"]
          == protocol["expected_oracle_counts_by_family"][name])
    for key in ("M", "Ma", "curvature"):
        check(prefix + "/MP/" + key, decimal_inside(value[key], reference[key]))
    check(prefix + "/retained_integral/Mb", decimal_inside(
        value["Mb"], old["mpmath"]["values"]["M"]["decimal"]))
    for n, term in enumerate(value["terms"], 1):
        ref, saved = reference["terms"][n - 1], old["mpmath"]["terms"][n - 1]
        stem = prefix + "/term/" + str(n)
        check(stem + "/identity", term["n"] == ref["n"] == saved["n"] == n
              and term["y"] == Fraction(n, 2) and term["c"] == Fraction(n - 1, 4)
              and term["u"] == Fraction(2) - Fraction(n - 1, 4))
        for key in ("F", "Fa"):
            check(stem + "/MP/" + key, decimal_inside(term[key], ref[key]))
        check(stem + "/retained_integral/Fb", decimal_inside(
            term["Fb"], saved["cumulative_probability_b"]["decimal"]))
    for total, item in (("M", "F"), ("Ma", "Fa"), ("Mb", "Fb")):
        check(prefix + "/sum/" + total,
              value[total].lo == sum((t[item].lo for t in value["terms"]), Fraction(0))
              and value[total].hi == sum((t[item].hi for t in value["terms"]), Fraction(0)))


def decode_bound(payload, old_a, d, value):
    """Independent byte decode and exact endpoint/energy recomputation."""
    if len(payload) != 16:
        raise ValueError("a parameter pair must contain exactly 16 bytes")
    signed = [int.from_bytes(payload[i:i + 8], "little", signed=True) for i in (0, 8)]
    a, b = [Fraction(q, 2**32) for q in signed]
    da, db = a - old_a, b
    energy = 2 * (da**2 + da * db + db**2 / 3)
    endpoints_a = (value["Ma"].lo * da, value["Ma"].hi * da)
    endpoints_b = (value["Mb"].lo * db, value["Mb"].hi * db)
    low = min(endpoints_a) + min(endpoints_b) - d
    high = max(endpoints_a) + max(endpoints_b) - d
    linear = max(abs(low), abs(high))
    remainder = value["curvature"].hi * energy
    target = (value["M"].lo + d, value["M"].hi + d)
    checks = {"candidate_in_parameter_box":
              Fraction(-1, 4) <= a <= Fraction(1, 4) and Fraction(-1, 4) <= b <= Fraction(1, 4),
              "target_interval_in_count_range": 0 <= target[0] <= target[1] <= 8,
              "response_error_within_tolerance": linear + remainder <= abs(d) / 4}
    return {"parameters": {"a": a, "b": b}, "delta": {"a": da, "b": db},
            "signed_q32": {"a": str(signed[0]), "b": str(signed[1])},
            "energy": energy, "linear_response_residual": {"lo": low, "hi": high},
            "linear_residual_bound": linear, "curvature_remainder_bound": remainder,
            "response_error_bound": linear + remainder,
            "target_interval": {"lo": target[0], "hi": target[1]}, "checks": checks}


def nearest_even_independent(value):
    scaled = value * 2**32
    lower = scaled.numerator // scaled.denominator
    return min((lower, lower + 1), key=lambda q: (abs(Fraction(q) - scaled), q % 2))


def words(payload):
    return tuple(int.from_bytes(payload[i:i + 8], "little") for i in (0, 8))


def verify_proposal(label, a, d, record, value, check):
    candidate = record["candidate"]
    pair_hex = None if candidate is None else candidate["pair_hex"]
    if not check(label + "/encodable_candidate", isinstance(pair_hex, str)):
        check(label + "/unencodable_not_applied", record["status"] == "rejected"
              and record["applied"] == record["old"])
        return None
    payload = bytes.fromhex(pair_hex)
    computed = decode_bound(payload, a, d, value)
    check(label + "/candidate_storage", pair_hex == payload.hex()
          and candidate["pair_sha256"] == hashlib.sha256(payload).hexdigest()
          and candidate["signed_q32"] == computed["signed_q32"]
          and candidate["u64_words_hex"] == [format(v, "016x") for v in words(payload)]
          and all(ratio(candidate["parameters"][k]) == computed["parameters"][k]
                  and ratio(candidate["delta"][k]) == computed["delta"][k] for k in ("a", "b")))
    old_payload = int(a * 2**32).to_bytes(8, "little", signed=True) + bytes(8)
    check(label + "/old_storage", record["old"]["pair_hex"] == old_payload.hex()
          and ratio(record["old"]["parameters"]["a"]) == a
          and ratio(record["old"]["parameters"]["b"]) == 0)
    check(label + "/actual_energy", ratio(candidate["energy"]) == computed["energy"])
    check(label + "/linear_residual", all(ratio(record["linear_response_residual"][k])
          == computed["linear_response_residual"][k] for k in ("lo", "hi"))
          and ratio(record["linear_residual_bound"]) == computed["linear_residual_bound"])
    check(label + "/total_bound", all(ratio(record[k]) == computed[k] for k in
          ("curvature_remainder_bound", "response_error_bound"))
          and ratio(record["response_tolerance"]) == abs(d) / 4)
    check(label + "/target_interval", all(ratio(record["target_interval"][k])
          == computed["target_interval"][k] for k in ("lo", "hi")))
    status = "no_change" if d == 0 else ("accepted" if all(computed["checks"].values()) else "rejected")
    check(label + "/three_gates_and_decision", record["checks"] == computed["checks"]
          and record["status"] == status)
    check(label + "/applied_selection", record["applied"]
          == (candidate if status == "accepted" else record["old"]))
    nominal = record["nominal"]["parameters"]
    check(label + "/nearest_even_parameters", all(int(computed["signed_q32"][k])
          == nearest_even_independent(ratio(nominal[k])) for k in ("a", "b")))
    return computed


def native_sequence(native, label, a, d, proposal_record, oracle_value, recomputed, check, output):
    old = bytes.fromhex(proposal_record["old"]["pair_hex"])
    new = bytes.fromhex(proposal_record["candidate"]["pair_hex"])
    buffer, start_calls = bytearray(old), len(native.call_records)
    output["status"] = "started"
    try:
        applied = native.call(buffer, 16, words(old), words(new), label + "/apply")
        check(label + "/apply_return", applied["abi_error"] == 0 and applied["program_return"] == 0
              and int(applied["raw_return_word"]) == 0)
        check(label + "/apply_bytes", bytes(buffer) == new and applied["before_hex"] == old.hex())
        actual = decode_bound(bytes(buffer), a, d, oracle_value)
        output["actual_after_apply"] = serial(actual)
        check(label + "/actual_bound_and_box", actual == recomputed and all(actual["checks"].values()))
        stale = native.call(buffer, 16, words(old), words(new), label + "/stale")
        check(label + "/stale_rejection", stale["abi_error"] == 0 and stale["program_return"] == 1
              and int(stale["raw_return_word"]) == 1 and stale["before_hex"] == stale["after_hex"] == new.hex())
        extent = native.call(buffer, 15, words(new), words(old), label + "/extent15")
        check(label + "/extent_rejection", extent["abi_error"] == 0 and extent["program_return"] == 2
              and int(extent["raw_return_word"]) == 2 and extent["before_hex"] == extent["after_hex"] == new.hex())
    finally:
        try:
            rollback = native.call(buffer, 16, words(new), words(old), label + "/rollback")
            check(label + "/rollback", rollback["abi_error"] == 0 and rollback["program_return"] == 0
                  and int(rollback["raw_return_word"]) == 0 and bytes(buffer) == old)
        finally:
            output.update(call_labels=[r["label"] for r in native.call_records[start_calls:]],
                          final_hex=bytes(buffer).hex(), restored=bytes(buffer) == old)
    output["status"] = "completed"


def rejection_controls(iv, oracle, proposals, neutral, result, check):
    specs = [
        ("exp_float", "exp", TypeError, lambda c: iv.exp(0.0, counters=c)),
        ("exp_high", "exp", ValueError, lambda c: iv.exp(Fraction(65), counters=c)),
        ("exp_low", "exp", ValueError, lambda c: iv.exp(Fraction(-65), counters=c)),
        ("sqrt_negative", "sqrt", ValueError, lambda c: iv.sqrt(Fraction(-1), counters=c)),
        ("erfc_high", "erfc", ValueError, lambda c: iv.erfc_signed_square(1, Fraction(65), counters=c)),
        ("erfc_negative", "erfc", ValueError, lambda c: iv.erfc_signed_square(1, Fraction(-1), counters=c)),
        ("erfc_zero_sign", "erfc", ValueError, lambda c: iv.erfc_signed_square(0, Fraction(1), counters=c)),
        ("erfc_bad_sign", "erfc", ValueError, lambda c: iv.erfc_signed_square(2, Fraction(1), counters=c)),
        ("oracle_float", "oracle", TypeError, lambda c: oracle.evaluate(0.0, counters=c)),
        ("oracle_outside", "oracle", ValueError, lambda c: oracle.evaluate(Fraction(1, 8), counters=c)),
        ("proposal_float_base", "proposal", TypeError,
         lambda c: proposals.proposal(0.0, Fraction(1, 100), neutral, counters=c)),
        ("proposal_target", "proposal", ValueError,
         lambda c: proposals.proposal(Fraction(0), Fraction(1), neutral, counters=c)),
        ("proposal_wrong_source", "proposal", ValueError,
         lambda c: proposals.proposal(Fraction(-1, 4), Fraction(1, 100), neutral, counters=c)),
        ("proposal_bool_target", "proposal", TypeError,
         lambda c: proposals.proposal(Fraction(0), True, neutral, counters=c)),
    ]
    for name, kind, exception_type, operation in specs:
        constructor = proposals.new_counters if kind == "proposal" else (
            oracle.new_counters if kind == "oracle" else iv.new_counters)
        counters = constructor()
        expected = dict(counters)
        expected[{"oracle": "evaluate_attempts", "proposal": "proposal_attempts"}.get(
            kind, kind + "_attempts")] = 1
        if kind == "proposal":
            expected["input_rejected"] = 1
        record = {"name": name, "kind": kind, "expected_exception": exception_type.__name__,
                  "status": "started", "counters": counters}
        result["rejections"].append(record)
        caught = None
        try:
            record["unexpected_return"] = serial(operation(counters))
        except Exception as exc:
            caught = type(exc)
            record["exception"] = {"type": type(exc).__name__, "message": str(exc)}
        check("reject/" + name + "/exception", caught is exception_type)
        check("reject/" + name + "/before_work", counters == expected)
        record["status"] = "completed"


def run(result, check):
    with phase(result, "protocol_and_source_binding"):
        protocol = protocol_and_sources(result, check)
    with phase(result, "scientific_imports"):
        package = "tools.hcsn.drift_weight_program_20261230."
        iv, oracle, proposals, native_module = [importlib.import_module(package + name)
            for name in ("interval", "oracle", "proposal", "native")]
        mpmath = importlib.import_module("mpmath")
        result["environment"]["mpmath_loaded_version"] = mpmath.__version__
        result["environment"]["mpmath_distribution_version"] = importlib.metadata.version("mpmath")
    check("environment/mpmath_version_identity", result["environment"]["mpmath_loaded_version"]
          == result["environment"]["mpmath_distribution_version"])
    oracle_counts, primitive_counts, proposal_counts = oracle.new_counters(), iv.new_counters(), proposals.new_counters()
    book = MPPoints(mpmath.mp)
    result["execution_counts"].update(oracle=oracle_counts, primitive_controls=primitive_counts,
        proposal=proposal_counts, mpmath_explicit_entries=book.counts)
    with phase(result, "retained_integral_read"):
        old_raw = (ROOT / OLD_RESULT).read_bytes()
        old_result = json.loads(old_raw)
        check("retained_integral/schema", old_result["schema"] == "hepta.hcsn.zero-slope-oracle-result.v1")
        check("retained_integral/families", [f["family"] for f in old_result["families"]]
              == [name for name, _ in FAMILIES])
        old_by_name = {f["family"]: f for f in old_result["families"]}
        result["retained_integral_reference"] = {"path": OLD_RESULT,
            "sha256": hashlib.sha256(old_raw).hexdigest(), "bytes": len(old_raw),
            "quadrature_replayed": False, "reference_scope": "retained MP decimal strings only"}
    cached = {}
    with mpmath.workdps(100):
        result["environment"]["mpmath_working_dps_observed"] = mpmath.mp.dps
        check("environment/observed_working_dps", mpmath.mp.dps == 100)
        with phase(result, "primitive_interval_and_MP_controls"):
            primitive_controls(iv, book, result, check, primitive_counts)
        for family, (name, a) in zip(result["families"], FAMILIES):
            family["status"] = "oracle_started"
            with phase(result, "base_oracle_and_record/" + name):
                value = oracle.evaluate(a, counters=oracle_counts)
                family["oracle"] = serial(value)
                cached[name] = value
            with phase(result, "MP_point_reference/" + name):
                reference = mp_family(a, book)
                family["mpmath_reference"] = reference
            old = old_by_name[name]
            family["retained_integral_decimals"] = {
                "Mb": old["mpmath"]["values"]["M"]["decimal"],
                "Fb": [{"n": t["n"], "decimal": t["cumulative_probability_b"]["decimal"]}
                       for t in old["mpmath"]["terms"]]}
            with phase(result, "base_checks/" + name):
                check("family/" + name + "/source_base", value["a"] == a
                      and Fraction(str(old["a"])) == a)
                verify_family(name, a, value, reference, old, protocol, check)
            family["status"] = "base_completed"

    native = None
    result["execution_counts"]["native_load_wrapper"] = {"attempts": 0, "completed": 0}
    try:
        with phase(result, "native_library_load"):
            result["execution_counts"]["native_load_wrapper"]["attempts"] += 1
            native = native_module.NativePair(ROOT)
            result["execution_counts"]["native_load_wrapper"]["completed"] += 1
            result["execution_counts"]["native"] = native.counts
            result["native"]["call_records"] = native.call_records
            result["native"]["elf_sha256"] = native_module.ELF_SHA256
        with phase(result, "native_wrapper33_control"):
            buffer = bytearray(range(33))
            before = bytes(buffer)
            global_control = native.call(buffer, 33, words(before[:16]), (0, 0), "global/wrapper33")
            result["native"]["global_control"] = global_control
            check("native/global_wrapper33", global_control["abi_error"] == 1
                  and int(global_control["raw_return_word"]) >> 32 == 1
                  and global_control["program_return"] is None and bytes(buffer) == before
                  and global_control["before_hex"] == global_control["after_hex"] == before.hex())
        for family, (name, a) in zip(result["families"], FAMILIES):
            accepted_here = 0
            with phase(result, "proposal_and_native/" + name):
                for index, (case, d) in enumerate(zip(family["cases"], TARGETS)):
                    label = "case/" + name + "/" + str(index)
                    case["status"] = "started"
                    record = proposals.proposal(a, d, cached[name], counters=proposal_counts)
                    case["proposal"] = record
                    recomputed = verify_proposal(label, a, d, record, cached[name], check)
                    case["independent_recompute"] = serial(recomputed)
                    before_calls = native.counts["call_attempts"]
                    if record["status"] == "accepted":
                        accepted_here += 1
                        case["native"] = {}
                        native_sequence(native, label + "/native", a, d, record,
                                        cached[name], recomputed, check, case["native"])
                    else:
                        case["native"] = {"status": "not_called_rejected"}
                    check(label + "/native_dispatch", native.counts["call_attempts"] - before_calls
                          == (4 if record["status"] == "accepted" else 0))
                    case["status"] = "completed"
                family["accepted_count"] = accepted_here
                check("family/" + name + "/nonvacuity", accepted_here >= 1)
                zero = family["no_change"]
                before_calls = native.counts["call_attempts"]
                zero["status"] = "started"
                zero["proposal"] = proposals.proposal(a, Fraction(0), cached[name], counters=proposal_counts)
                zero["independent_recompute"] = serial(verify_proposal(
                    "no_change/" + name, a, Fraction(0), zero["proposal"], cached[name], check))
                check("no_change/" + name + "/no_native", native.counts["call_attempts"] == before_calls)
                zero["status"] = "completed"
                family["status"] = "completed"
        with phase(result, "precondition_rejections"):
            rejection_controls(iv, oracle, proposals, cached["neutral"], result, check)
    finally:
        if native is not None:
            result["cost"]["native_call_with_ctypes_ns_sum"] = sum(
                r["native_call_with_ctypes_ns"] for r in native.call_records)
            with phase(result, "native_temporary_cleanup"):
                native.close()

    accepted = sum(f["accepted_count"] for f in result["families"])
    result["accepted_count"] = accepted
    result["rejected_count"] = 8 - accepted
    expected_oracle = {k: sum(protocol["expected_oracle_counts_by_family"][name][k]
                       for name, _ in FAMILIES) for k in oracle.new_counters()}
    check("counts/oracle_aggregate", oracle_counts == expected_oracle)
    expected_proposal = {"proposal_attempts": 10, "proposal_completed": 10,
        "accepted": accepted, "rejected": 8 - accepted, "no_change": 2, "input_rejected": 0}
    check("counts/proposal_aggregate", proposal_counts == expected_proposal)
    check("counts/native_load_and_calls", native.counts == {"load_attempts": 1,
          "load_completed": 1, "call_attempts": 1 + 4 * accepted, "call_completed": 1 + 4 * accepted})
    check("counts/native_labels_unique", len({r["label"] for r in native.call_records})
          == len(native.call_records) == 1 + 4 * accepted)
    check("counts/MP_entries_completed", all(book.counts[k] == book.counts.get(
        k.removesuffix("_attempts") + "_completed") for k in book.counts if k.endswith("_attempts")))
    check("structure/families", len(result["families"]) == protocol["expected_families"]
          and all(f["status"] == "completed" for f in result["families"]))
    cases = [case for f in result["families"] for case in f["cases"]]
    check("structure/eight_cases", len(cases) == protocol["expected_cases"]
          and all(c["status"] == "completed" for c in cases))
    check("structure/no_change", len(result["families"]) == protocol["expected_no_change_controls"]
          and all(f["no_change"]["status"] == "completed" for f in result["families"]))
    check("structure/primitive_controls", len(result["primitive_controls"]) == protocol["expected_primitive_controls"]
          and all(r["status"] == "completed" for r in result["primitive_controls"]))
    check("structure/rejections", len(result["rejections"]) == protocol["expected_rejections"]
          and all(r["status"] == "completed" for r in result["rejections"]))
    result["environment"]["forbidden_modules_loaded"] = [name for name in ("numpy", "scipy", "torch") if name in sys.modules]
    check("environment/no_numpy_scipy_torch", not result["environment"]["forbidden_modules_loaded"])


def initial_result():
    return {"schema": SCHEMA, "check_records": [], "failures": [],
        "protocol": None, "source_sha256": {}, "source_records": [],
        "families": [{"family": name, "a": serial(a), "status": "not_run",
            "cases": [{"d": serial(d), "status": "not_run"} for d in TARGETS],
            "no_change": {"d": serial(Fraction(0)), "status": "not_run"}}
            for name, a in FAMILIES],
        "primitive_controls": [], "rejections": [], "native": {"call_records": []},
        "execution_counts": {}, "run_completed": False,
        "zero_work_claims": dict.fromkeys(("new_nonzero_b_forward", "backward",
            "gradient_descent", "quadrature", "real_checkpoint_read", "real_checkpoint_write"), 0),
        "environment": {"python": platform.python_version(), "python_full": sys.version,
            "platform": platform.platform(), "machine": platform.machine(),
            "byteorder": sys.byteorder, "mpmath_loaded_version": None,
            "mpmath_distribution_version": None, "mpmath_working_dps_observed": None,
            "thread_environment": {name: os.environ.get(name) for name in
                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}},
        "cost": {"phases": [], "native_call_with_ctypes_ns_sum": 0,
            "native_call_cost_is_nested_in_total": True,
            "scope": "timed section after CLI/output reservation and initial metadata; includes base oracles, MP controls, proposals and HIA; excludes process startup, final serialization, scheduling, transfer and research"},
        "count_scope": {"oracle": "actual frozen oracle entries and nested interval work",
            "primitive_controls": "separate valid interval-control calls and nested work",
            "mpmath": "explicit pi/sqrt/exp/erfc/fsum entries only; other arithmetic and formatting not individually counted",
            "rejections": "per-control counters; not added to valid-call counters",
            "native": "one loaded ELF, actual uint64 returns and complete private-buffer bytes"},
        "scope": "two b=0 bases; real finite-response bounds for quantized candidates, not observed nonzero-b values, original task gains, or model training"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = args.output.open("x", encoding="utf-8")
    except FileExistsError:
        parser.error("output already exists; choose a new result path")
    result = initial_result()
    check = Checks(result)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    with handle:
        try:
            run(result, check)
            result["run_completed"] = True
        except Exception as exc:
            result["exception"] = {"type": type(exc).__name__, "message": str(exc),
                "traceback": traceback.format_exc().replace(str(ROOT), "<repo>")}
            check("execution/exception", False, result["exception"])
        finally:
            result["cost"]["total_wall_seconds"] = time.perf_counter() - started_wall
            result["cost"]["total_cpu_seconds"] = time.process_time() - started_cpu
            result["cost"]["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
                1 if sys.platform == "darwin" else 1024)
            result["cost"]["final_json_serialization_included"] = False
            result["environment"]["forbidden_modules_loaded"] = [name for name in
                ("numpy", "scipy", "torch") if name in sys.modules]
            result["checks"] = len(result["check_records"])
            result["checks_passed"] = result["checks"] - len(result["failures"])
            result["all_passed"] = result["run_completed"] and not result["failures"]
            json.dump(serial(result), handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
    print(json.dumps({"schema": SCHEMA, "checks": result["checks"],
        "failures": len(result["failures"]), "all_passed": result["all_passed"],
        "accepted_count": result.get("accepted_count"), "output": str(args.output)}, ensure_ascii=False))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
