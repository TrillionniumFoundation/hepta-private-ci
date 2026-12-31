"""One frozen boxed count/NDU qualification; no scientific imports before binding."""

import argparse
from collections.abc import Mapping
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import resource
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE_RESULT = "research/hcsn_free_boundary_flow_20261230/cloud/colab_drift_weight/drift_weight.json"
BASE_SHA = "2ad37c5dd93cb7ca0f72f87280f3ca1840a4041339cbffdc72d481a98626f057"
FAMILIES = (("neutral", Fraction(0)), ("constant_negative", Fraction(-1, 4)))
TARGETS = {"count": (Fraction(-1, 100), Fraction(1, 100), Fraction(-1, 40), Fraction(1, 40)),
           "ndu_F": (Fraction(1, 1000), Fraction(1, 400))}
G = ((Fraction(2), Fraction(1)), (Fraction(1), Fraction(2, 3)))


def serial(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if hasattr(value, "lo") and hasattr(value, "hi"):
        return {"lo": serial(value.lo), "hi": serial(value.hi)}
    if isinstance(value, Mapping):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


def ratio(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("malformed exact ratio")
    return Fraction(int(value["numerator"]), int(value["denominator"]))


class Checks:
    def __init__(self, result):
        self.result, self.names = result, set()

    def __call__(self, name, passed, details=None):
        if name in self.names:
            raise RuntimeError("duplicate check: " + name)
        self.names.add(name)
        item = {"name": name, "passed": bool(passed)}
        if details is not None:
            item["details"] = serial(details)
        self.result["check_records"].append(item)
        if not item["passed"]:
            self.result["failures"].append(item)
        return item["passed"]


@contextmanager
def phase(result, name):
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        result["cost"]["phases"].append({"name": name, "wall_seconds": time.perf_counter() - wall,
                                          "cpu_seconds": time.process_time() - cpu})


def bind_sources(result, check):
    path = HERE / "PROTOCOL.json"
    raw = path.read_bytes()
    protocol = json.loads(raw)
    result["protocol"] = {"sha256": hashlib.sha256(raw).hexdigest(), "frozen": protocol.get("frozen")}
    good = check("protocol/frozen", protocol.get("frozen") is True)
    good = check("protocol/contract", protocol["schema"] == "hepta.hcsn.boxed-ndu-weight-protocol.v1"
        and protocol["families"] == [{"name": name, "a": str(a)} for name, a in FAMILIES]
        and protocol["targets"] == {k: [str(d) for d in v] for k, v in TARGETS.items()}
        and protocol["base_result"] == {"path": BASE_RESULT, "sha256": BASE_SHA}
        and protocol["expected_cases"] == 12 and protocol["expected_no_change"] == 4
        and protocol["relative_error_gate"] == "1/4") and good
    sources = protocol["source_sha256"]
    good = check("protocol/source_count", len(sources) == protocol["expected_bound_inputs_excluding_protocol"]
                 and {str((HERE / n).relative_to(ROOT)) for n in ("program.py", "qualify.py", "README.md")} <= set(sources)
                 and sources.get(BASE_RESULT) == BASE_SHA) and good
    for relative, expected in sorted(sources.items()):
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("invalid source path")
        path = (ROOT / path).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError("source escapes repository")
        data = path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        result["source_records"].append({"path": relative, "expected_sha256": expected,
                                       "actual_sha256": actual, "bytes": len(data)})
        good = check("source/" + relative, actual == expected) and good
    if not good:
        raise RuntimeError("source/protocol gate failed before scientific imports")
    return protocol


# An independent exact endpoint implementation. Only sqrt is rounded, at Q256.
def interval(record):
    return ratio(record["lo"]), ratio(record["hi"])


def point(value):
    return Fraction(value), Fraction(value)


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def neg(a):
    return -a[1], -a[0]


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    values = [x * y for x in a for y in b]
    return min(values), max(values)


def div(a, b):
    if b[0] <= 0 <= b[1]:
        raise ValueError("reference denominator spans zero")
    return mul(a, (1 / b[1], 1 / b[0]))


def square(a):
    return (Fraction(0) if a[0] <= 0 <= a[1] else min(x*x for x in a), max(x*x for x in a))


def sqrt256(a, counters):
    if a[0] < 0:
        raise ValueError("negative reference square root")
    counters["sqrt_interval_attempts"] += 1
    unit = 1 << 256
    bounds = []
    for x in a:
        counters["isqrt_calls"] += 1
        k = math.isqrt(x.numerator * unit * unit // x.denominator)
        low = Fraction(k, unit)
        bounds.append((low, low if low * low == x else Fraction(k + 1, unit)))
    counters["sqrt_interval_completed"] += 1
    return bounds[0][0], bounds[1][1]


def reference_readouts(family, counters):
    terms = family["oracle"]["terms"]
    totals = {}
    for total, key, weighted in (("M", "F", False), ("Ma", "Fa", False), ("Mb", "Fb", False),
                                  ("S2", "F", True), ("S2a", "Fa", True), ("S2b", "Fb", True)):
        value = point(0)
        for n, term in enumerate(terms, 1):
            value = add(value, mul(point(2*n-1 if weighted else 1), interval(term[key])))
        totals[total] = value
    mean = div(totals["M"], point(8))
    variance = div(sub(totals["S2"], square(totals["M"])), point(64))
    variance = max(Fraction(0), variance[0]), min(Fraction(1, 4), variance[1])
    if variance[0] > variance[1]:
        raise ValueError("empty proven variance intersection")
    root = sqrt256(add(point(1), variance), counters)
    fvalue = sub(mean, div(sub(root, point(1)), point(10)))
    gradients = {}
    for coordinate in ("a", "b"):
        mgrad = div(totals["M" + coordinate], point(8))
        vgrad = div(sub(totals["S2" + coordinate], mul(point(2),
                    mul(totals["M"], totals["M" + coordinate]))), point(64))
        gradients[coordinate] = sub(mgrad, div(vgrad, mul(point(20), root)))
    curvature = interval(family["oracle"]["curvature"])
    return {"count": {"value": totals["M"], "gradient": {"a": totals["Ma"], "b": totals["Mb"]},
                       "curvature": curvature, "target_range": (Fraction(0), Fraction(8))},
            "ndu_F": {"value": fvalue, "gradient": gradients,
                       "curvature": add(mul(point(Fraction(21, 160)), curvature), point(Fraction(1, 360))),
                       "target_range": (Fraction(-1, 80), Fraction(1))}}


def verify_readout(label, actual, reference, check):
    for key in ("value", "curvature"):
        check(label + "/contains_reference/" + key,
              actual[key].lo <= reference[key][0] <= reference[key][1] <= actual[key].hi)
    for key in ("a", "b"):
        enclosure, expected = actual["gradient"][key], reference["gradient"][key]
        check(label + "/contains_reference/gradient_" + key,
              enclosure.lo <= expected[0] <= expected[1] <= enclosure.hi)
    check(label + "/range", actual["target_range"] == reference["target_range"])
    check(label + "/positive_curvature", actual["curvature"].lo > 0)


def energy(delta):
    return sum((G[i][j] * delta[i] * delta[j] for i in range(2) for j in range(2)), Fraction(0))


def active_set_reference(a, d, readout, counters):
    """Enumerate interior and four faces, rather than the author's line projection."""
    g = tuple((readout["gradient"][key].lo + readout["gradient"][key].hi) / 2 for key in ("a", "b"))
    old = (a, Fraction(0))
    if d == 0:
        return {"parameters": old, "delta": (Fraction(0), Fraction(0)), "energy": Fraction(0), "candidate_count": 1}
    candidates = []

    def consider(delta):
        counters["active_set_candidate_attempts"] += 1
        if sum((g[i] * delta[i] for i in range(2)), Fraction(0)) == d and all(
                Fraction(-1, 4) <= old[i] + delta[i] <= Fraction(1, 4) for i in range(2)):
            candidates.append(delta)
            counters["active_set_candidate_feasible"] += 1

    inverse_g = (2*g[0]-3*g[1], -3*g[0]+6*g[1])
    denominator = sum((g[i]*inverse_g[i] for i in range(2)), Fraction(0))
    if denominator > 0:
        consider(tuple(d*v/denominator for v in inverse_g))
    for j in range(2):
        other = 1-j
        for face in (Fraction(-1, 4), Fraction(1, 4)):
            delta = [Fraction(0), Fraction(0)]
            delta[j] = face-old[j]
            remainder = d-g[j]*delta[j]
            if g[other] != 0:
                delta[other] = remainder/g[other]
                consider(tuple(delta))
            elif remainder == 0:
                unconstrained = -G[other][j]*delta[j]/G[other][other]
                delta[other] = min(Fraction(1, 4)-old[other], max(Fraction(-1, 4)-old[other], unconstrained))
                consider(tuple(delta))
    if not candidates:
        return None
    best = min(candidates, key=lambda delta: (energy(delta), delta))
    return {"parameters": tuple(old[i]+best[i] for i in range(2)), "delta": best,
            "energy": energy(best), "candidate_count": len(candidates)}


def nearest_even(value):
    scaled = value * (1 << 32)
    lower = scaled.numerator // scaled.denominator
    return min((lower, lower+1), key=lambda q: (abs(Fraction(q)-scaled), q % 2))


def words(payload):
    return tuple(int.from_bytes(payload[i:i+8], "little") for i in (0, 8))


def decode_response(payload, a, d, readout_name, readout):
    if len(payload) != 16:
        raise ValueError("parameter record must have exactly 16 bytes")
    signed = tuple(int.from_bytes(payload[i:i+8], "little", signed=True) for i in (0, 8))
    parameters = tuple(Fraction(v, 1 << 32) for v in signed)
    delta = parameters[0]-a, parameters[1]
    corners = [ga*delta[0] + gb*delta[1] - d
               for ga in (readout["gradient"]["a"].lo, readout["gradient"]["a"].hi)
               for gb in (readout["gradient"]["b"].lo, readout["gradient"]["b"].hi)]
    residual = min(corners), max(corners)
    linear = max(abs(v) for v in residual)
    e = energy(delta)
    remainder = readout["curvature"].hi * e
    bound = linear + remainder
    target = readout["value"].lo+d, readout["value"].hi+d
    lower, upper = readout["target_range"]
    gates = {"candidate_in_parameter_box": all(Fraction(-1, 4) <= v <= Fraction(1, 4) for v in parameters),
             "target_interval_in_readout_range": lower <= target[0] <= target[1] <= upper,
             "response_error_within_tolerance": bound <= abs(d)/4}
    gain = (d-bound)*Fraction(40, 41) if readout_name == "ndu_F" else None
    if readout_name == "ndu_F":
        gates["strict_positive_ndu_gain"] = d == 0 or gain > 0
    return {"parameters": dict(zip(("a", "b"), parameters)), "delta": dict(zip(("a", "b"), delta)),
            "signed_q32": dict(zip(("a", "b"), map(str, signed))), "energy": e,
            "linear_response_residual": {"lo": residual[0], "hi": residual[1]},
            "linear_residual_bound": linear, "curvature_remainder_bound": remainder,
            "response_error_bound": bound, "target_interval": {"lo": target[0], "hi": target[1]},
            "gain_lower": gain, "checks": gates}


def verify_candidate(label, a, d, readout_name, readout, record, counters, check):
    candidate = record["candidate"]
    if not check(label + "/encodable", candidate is not None and isinstance(candidate.get("pair_hex"), str)):
        return None
    payload = bytes.fromhex(candidate["pair_hex"])
    actual = decode_response(payload, a, d, readout_name, readout)
    check(label + "/candidate_storage", candidate["pair_sha256"] == hashlib.sha256(payload).hexdigest()
          and candidate["signed_q32"] == actual["signed_q32"]
          and candidate["u64_words_hex"] == [format(v, "016x") for v in words(payload)]
          and all(ratio(candidate["parameters"][key]) == actual["parameters"][key]
                  and ratio(candidate["delta"][key]) == actual["delta"][key] for key in ("a", "b")))
    old = int(a*(1 << 32)).to_bytes(8, "little", signed=True) + bytes(8)
    check(label + "/old_storage", record["old"]["pair_hex"] == old.hex()
          and ratio(record["old"]["parameters"]["a"]) == a
          and ratio(record["old"]["parameters"]["b"]) == 0)
    check(label + "/energy", ratio(candidate["energy"]) == actual["energy"])
    check(label + "/linear_residual", all(ratio(record["linear_response_residual"][key])
          == actual["linear_response_residual"][key] for key in ("lo", "hi")))
    check(label + "/bounds", all(ratio(record[key]) == actual[key] for key in
          ("linear_residual_bound", "curvature_remainder_bound", "response_error_bound"))
          and ratio(record["response_tolerance"]) == abs(d)/4)
    check(label + "/target", all(ratio(record["target_interval"][key])
          == actual["target_interval"][key] for key in ("lo", "hi")))
    check(label + "/gates", record["checks"] == actual["checks"])
    status = "no_change" if d == 0 else ("accepted" if all(actual["checks"].values()) else "rejected")
    check(label + "/decision", record["status"] == status and record["applied"]
          == (candidate if status == "accepted" else record["old"]))
    if readout_name == "ndu_F":
        check(label + "/ndu_gain", ratio(record["gain_lower"]) == actual["gain_lower"])
    nominal = record["nominal"]["parameters"]
    check(label + "/nearest_even", all(int(actual["signed_q32"][key])
          == nearest_even(ratio(nominal[key])) for key in ("a", "b")))
    optimum = active_set_reference(a, d, readout, counters)
    check(label + "/independent_active_set_optimum", optimum is not None and all(
          ratio(nominal[key]) == optimum["parameters"][i] for i, key in enumerate(("a", "b"))))
    return {"actual": actual, "independent_box_optimum": optimum}


def native_sequence(native, label, a, d, readout_name, readout, record, expected, check, output):
    old, new = bytes.fromhex(record["old"]["pair_hex"]), bytes.fromhex(record["candidate"]["pair_hex"])
    buffer, first = bytearray(old), len(native.call_records)
    output["status"] = "started"
    try:
        applied = native.call(buffer, 16, words(old), words(new), label + "/apply")
        check(label + "/apply", int(applied["raw_return_word"]) == 0 and applied["abi_error"] == 0
              and applied["program_return"] == 0 and bytes(buffer) == new and applied["before_hex"] == old.hex())
        actual = decode_response(bytes(buffer), a, d, readout_name, readout)
        output["actual_after_apply"] = serial(actual)
        check(label + "/actual_bounds", actual == expected and all(actual["checks"].values()))
        stale = native.call(buffer, 16, words(old), words(new), label + "/stale")
        check(label + "/stale", int(stale["raw_return_word"]) == 1 and stale["abi_error"] == 0
              and stale["program_return"] == 1 and stale["before_hex"] == stale["after_hex"] == new.hex())
        extent = native.call(buffer, 15, words(new), words(old), label + "/extent15")
        check(label + "/extent15", int(extent["raw_return_word"]) == 2 and extent["abi_error"] == 0
              and extent["program_return"] == 2 and extent["before_hex"] == extent["after_hex"] == new.hex())
    finally:
        try:
            restored = native.call(buffer, 16, words(new), words(old), label + "/rollback")
            check(label + "/rollback", int(restored["raw_return_word"]) == 0 and restored["abi_error"] == 0
                  and restored["program_return"] == 0 and bytes(buffer) == old)
        finally:
            output.update(call_labels=[v["label"] for v in native.call_records[first:]],
                          final_hex=bytes(buffer).hex(), restored=bytes(buffer) == old)
    output["status"] = "completed"


def rejection_controls(program, source, prepared, protocol, result, check):
    specifications = [
        ("prepare_float_a", TypeError, lambda c: program.prepare(0.0, source, counters=c)),
        ("prepare_outside", ValueError, lambda c: program.prepare(Fraction(1, 8), source, counters=c)),
        ("prepare_bad_source", ValueError, lambda c: program.prepare(Fraction(0), None, counters=c)),
        ("program_float_a", TypeError, lambda c: program.program(0.0, Fraction(1, 100), prepared, counters=c)),
        ("program_wrong_base", ValueError, lambda c: program.program(Fraction(-1, 4), Fraction(1, 100), prepared, counters=c)),
        ("program_readout", ValueError, lambda c: program.program(Fraction(0), Fraction(1, 100), prepared, readout="unknown", counters=c)),
        ("program_bool_target", TypeError, lambda c: program.program(Fraction(0), True, prepared, counters=c)),
        ("program_count_target", ValueError, lambda c: program.program(Fraction(0), Fraction(1), prepared, counters=c)),
        ("program_ndu_negative", ValueError, lambda c: program.program(Fraction(0), Fraction(-1, 1000), prepared, readout="ndu_F", counters=c)),
        ("program_float_target", TypeError, lambda c: program.program(Fraction(0), 0.01, prepared, counters=c)),
        ("program_bad_prepared", TypeError, lambda c: program.program(Fraction(0), Fraction(1, 100), None, counters=c)),
        ("load_source_none", TypeError, lambda c: program.load_source(None, counters=c)),
    ]
    check("rejections/frozen_names", [name for name, _, _ in specifications] == protocol["rejection_names"])
    for name, expected_type, operation in specifications:
        counters = program.new_counters()
        item = {"name": name, "status": "started", "counters": counters}
        result["rejections"].append(item)
        actual_type = None
        try:
            unexpected = operation(counters)
            item["unexpected_return_type"] = type(unexpected).__name__
        except Exception as exc:
            actual_type = type(exc)
            item["exception"] = {"type": type(exc).__name__, "message": str(exc)}
        check("reject/" + name + "/exception", actual_type is expected_type)
        check("reject/" + name + "/before_work", counters == protocol["rejection_counter_expectations"][name])
        item["status"] = "completed"


def run(result, check):
    with phase(result, "source_binding"):
        protocol = bind_sources(result, check)
    with phase(result, "scientific_imports"):
        program = importlib.import_module("tools.hcsn.boxed_ndu_weight_program_20261230.program")
        native_module = importlib.import_module("tools.hcsn.drift_weight_program_20261230.native")
    counters = program.new_counters()
    reference_counts = {"sqrt_interval_attempts": 0, "sqrt_interval_completed": 0,
                        "isqrt_calls": 0, "active_set_candidate_attempts": 0,
                        "active_set_candidate_feasible": 0}
    result["execution_counts"].update(program=counters, independent_reference=reference_counts,
                                     native_load_wrapper={"attempts": 0, "completed": 0})
    with phase(result, "source_result_load"):
        source = program.load_source(ROOT / BASE_RESULT, counters=counters)
        original = json.loads((ROOT / BASE_RESULT).read_bytes())
        check("base/schema_and_pass", original["schema"] == "hepta.hcsn.drift-weight-program-result.v1"
              and original["all_passed"] is True and original["checks"] == 316)
        check("base/families", [f["family"] for f in original["families"]] == [name for name, _ in FAMILIES])
    prepared_by_name = {}
    for family, original_family, (name, a) in zip(result["families"], original["families"], FAMILIES):
        family["status"] = "preparing"
        with phase(result, "prepare/" + name):
            prepared = program.prepare(a, source, counters=counters)
            prepared_by_name[name] = prepared
            family["prepared"] = serial({"a": prepared.a, "source_sha256": prepared.source_sha256,
                                          "statistics": prepared.statistics, "readouts": prepared.readouts})
        check("prepare/" + name + "/identity", prepared.a == a and prepared.source_sha256 == BASE_SHA)
        with phase(result, "independent_readout_composition/" + name):
            reference = reference_readouts(original_family, reference_counts)
            family["independent_readouts"] = serial(reference)
            for readout in TARGETS:
                verify_readout("prepare/" + name + "/" + readout,
                               prepared.readouts[readout], reference[readout], check)
        family["status"] = "prepared"
    native = None
    try:
        with phase(result, "native_load"):
            result["execution_counts"]["native_load_wrapper"]["attempts"] += 1
            native = native_module.NativePair(ROOT)
            result["execution_counts"]["native_load_wrapper"]["completed"] += 1
            result["execution_counts"]["native"] = native.counts
            result["native"]["call_records"] = native.call_records
            result["native"]["elf_sha256"] = native_module.ELF_SHA256
        with phase(result, "wrapper33_control"):
            buffer = bytearray(range(33))
            before = bytes(buffer)
            record = native.call(buffer, 33, words(before[:16]), (0, 0), "global/wrapper33")
            result["native"]["global_control"] = record
            check("native/wrapper33", int(record["raw_return_word"]) == 1 << 32
                  and record["abi_error"] == 1 and record["program_return"] is None
                  and record["before_hex"] == record["after_hex"] == before.hex() and bytes(buffer) == before)
        process_proposals(program, native, prepared_by_name, source, protocol, result, reference_counts, counters, check)
    finally:
        if native is not None:
            result["cost"]["native_call_with_ctypes_ns_sum"] = sum(
                row["native_call_with_ctypes_ns"] for row in native.call_records)
            with phase(result, "native_cleanup"):
                native.close()
    finish_checks(native, protocol, result, counters, reference_counts, check)


def process_proposals(program, native, prepared_by_name, source, protocol, result, reference_counts, counters, check):
    for family, (name, a) in zip(result["families"], FAMILIES):
        prepared = prepared_by_name[name]
        accepted_by_readout = dict.fromkeys(TARGETS, 0)
        with phase(result, "proposals_and_native/" + name):
            for index, case in enumerate(family["cases"]):
                d, readout_name = ratio(case["d"]), case["readout"]
                readout = prepared.readouts[readout_name]
                label = "case/" + name + "/" + str(index) + "/" + readout_name
                case["status"] = "started"
                proposal = program.program(a, d, prepared, readout=readout_name, counters=counters)
                case["proposal"] = proposal
                check(label + "/readout_identity", proposal["readout"] == readout_name)
                recomputed = verify_candidate(label, a, d, readout_name, readout,
                                              proposal, reference_counts, check)
                case["independent_recompute"] = serial(recomputed)
                first_calls = native.counts["call_attempts"]
                if proposal["status"] == "accepted":
                    accepted_by_readout[readout_name] += 1
                    case["native"] = {}
                    native_sequence(native, label + "/native", a, d, readout_name, readout,
                                    proposal, recomputed["actual"], check, case["native"])
                else:
                    case["native"] = {"status": "not_called_rejected"}
                check(label + "/dispatch", native.counts["call_attempts"] - first_calls
                      == (4 if proposal["status"] == "accepted" else 0))
                case["status"] = "completed"
            for readout_name in TARGETS:
                check("family/" + name + "/" + readout_name + "/nonvacuity", accepted_by_readout[readout_name] >= 1)
                zero = next(item for item in family["no_change"] if item["readout"] == readout_name)
                zero["status"] = "started"
                first_calls = native.counts["call_attempts"]
                zero["proposal"] = program.program(a, Fraction(0), prepared, readout=readout_name, counters=counters)
                zero["independent_recompute"] = serial(verify_candidate("no_change/" + name + "/" + readout_name,
                    a, Fraction(0), readout_name, prepared.readouts[readout_name], zero["proposal"], reference_counts, check))
                check("no_change/" + name + "/" + readout_name + "/no_native", native.counts["call_attempts"] == first_calls)
                zero["status"] = "completed"
            family["accepted_by_readout"] = accepted_by_readout
            family["status"] = "completed"
    with phase(result, "input_rejections"):
        rejection_controls(program, source, prepared_by_name["neutral"], protocol, result, check)


def finish_checks(native, protocol, result, counters, reference_counts, check):
    accepted = sum(sum(family["accepted_by_readout"].values()) for family in result["families"])
    result["accepted_count"], result["rejected_count"] = accepted, 12-accepted
    expected_counts = {key: accepted if value == "$accepted" else 12-accepted if value == "$rejected" else value
                       for key, value in protocol["valid_counter_expectations"].items()}
    check("counts/program", counters == expected_counts)
    check("counts/native", native.counts == {"load_attempts": 1, "load_completed": 1,
          "call_attempts": 1+4*accepted, "call_completed": 1+4*accepted})
    check("counts/native_records", len(native.call_records) == len({row["label"] for row in native.call_records}) == 1+4*accepted)
    check("counts/reference_sqrt", reference_counts["sqrt_interval_attempts"]
          == reference_counts["sqrt_interval_completed"] == 2 and reference_counts["isqrt_calls"] == 4)
    check("structure/families", len(result["families"]) == 2 and all(f["status"] == "completed" for f in result["families"]))
    cases = [c for f in result["families"] for c in f["cases"]]
    zeroes = [c for f in result["families"] for c in f["no_change"]]
    check("structure/cases", len(cases) == 12 and all(c["status"] == "completed" for c in cases))
    check("structure/no_change", len(zeroes) == 4 and all(c["status"] == "completed" for c in zeroes))
    check("structure/rejections", len(result["rejections"]) == 12 and all(c["status"] == "completed" for c in result["rejections"]))
    result["environment"]["forbidden_modules_loaded"] = [name for name in ("numpy", "scipy", "mpmath", "torch") if name in sys.modules]
    check("environment/no_scientific_frameworks", not result["environment"]["forbidden_modules_loaded"])


def initial_result():
    return {"schema": "hepta.hcsn.boxed-ndu-weight-result.v1", "check_records": [], "failures": [],
        "protocol": None, "source_records": [], "run_completed": False,
        "families": [{"family": name, "a": serial(a), "status": "not_run",
            "cases": [{"readout": readout, "d": serial(d), "status": "not_run"}
                      for readout, targets in TARGETS.items() for d in targets],
            "no_change": [{"readout": readout, "d": serial(Fraction(0)), "status": "not_run"}
                          for readout in TARGETS]} for name, a in FAMILIES],
        "rejections": [], "native": {"call_records": []}, "execution_counts": {},
        "zero_work_claims": dict.fromkeys(("base_oracle_replays", "new_nonzero_b_forward", "quadrature",
            "backward", "gradient_descent", "real_checkpoint_read", "real_checkpoint_write"), 0),
        "environment": {"python": platform.python_version(), "python_full": sys.version,
                        "platform": platform.platform(), "machine": platform.machine(), "byteorder": sys.byteorder},
        "cost": {"phases": [], "native_call_with_ctypes_ns_sum": 0, "nested_times_must_not_be_added": True,
            "scope": "After CLI/output reservation and initial metadata, through source binding, retained-interval composition, Q32/box proposals, independent endpoint/active-set controls and native calls. Excludes startup, final JSON serialization, scheduling, transfer and research."},
        "scope": "Two fixed b=0 bases, count and synthetic Y=N/8 NDU F readouts, exact-design rational risk/utility coefficients. Strict finite-response/positive-gain bounds are not measured edited-point values or original-task checkpoint gains."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = args.output.open("x", encoding="utf-8")
    except FileExistsError:
        parser.error("output exists; choose a new path")
    result = initial_result()
    check = Checks(result)
    wall, cpu = time.perf_counter(), time.process_time()
    with handle:
        try:
            run(result, check)
            result["run_completed"] = True
        except Exception as exc:
            result["exception"] = {"type": type(exc).__name__, "message": str(exc),
                "traceback": traceback.format_exc().replace(str(ROOT), "<repo>")}
            check("execution/exception", False, result["exception"])
        finally:
            result["cost"]["total_wall_seconds"] = time.perf_counter()-wall
            result["cost"]["total_cpu_seconds"] = time.process_time()-cpu
            result["cost"]["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
            result["cost"]["final_json_serialization_included"] = False
            result["environment"]["forbidden_modules_loaded"] = [name for name in ("numpy", "scipy", "mpmath", "torch") if name in sys.modules]
            result["checks"] = len(result["check_records"])
            result["checks_passed"] = result["checks"]-len(result["failures"])
            result["all_passed"] = result["run_completed"] and not result["failures"]
            json.dump(serial(result), handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
    print(json.dumps({"schema": result["schema"], "checks": result["checks"],
                      "failures": len(result["failures"]), "all_passed": result["all_passed"],
                      "accepted_count": result.get("accepted_count"), "output": str(args.output)}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
