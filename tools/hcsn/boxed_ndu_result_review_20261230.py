"""Read-only audit of saved boxed count/NDU evidence using only stdlib.

No program, qualifier, interval, native, ELF, oracle or scientific framework
is imported or executed. Saved-value arithmetic is not a new model run.
"""
import argparse
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research/hcsn_free_boundary_flow_20261230"
PROTOCOL = ROOT / "tools/hcsn/boxed_ndu_weight_program_20261230/PROTOCOL.json"
PROTOCOL_SHA = "16bc0e0700f953050eb84a45adec1ff8d2fe91b6f053c1577fb006ab7c81e869"
BASE_PATH = "research/hcsn_free_boundary_flow_20261230/cloud/colab_drift_weight/drift_weight.json"
BASE_SHA = "2ad37c5dd93cb7ca0f72f87280f3ca1840a4041339cbffdc72d481a98626f057"
ARCHIVE_SHA = "bf97615bea208e868acd908ae149b19e20e92d67eb38ad3fd122a8565966a37d"
RAW_SHA = "3fababd757b23a1aa5d9a1238fd6daee7bdb88242a1d5ef590ab9c7888e44a28"
GZIP_SHA = "cb4b2b4ec742c75e461cd440dad7772ccc56b3d05c1f14c1c8bc887a144024c8"
FAMILIES = (("neutral", Fraction(0)), ("constant_negative", Fraction(-1, 4)))
TARGETS = {"count": (Fraction(-1, 100), Fraction(1, 100), Fraction(-1, 40), Fraction(1, 40)),
           "ndu_F": (Fraction(1, 1000), Fraction(1, 400))}
G = ((Fraction(2), Fraction(1)), (Fraction(1), Fraction(2, 3)))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON number: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def fraction(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("malformed exact rational")
    if any(type(v) is not str for v in value.values()):
        raise TypeError("rational components must be strings")
    n, d = int(value["numerator"]), int(value["denominator"])
    if d <= 0:
        raise ValueError("nonpositive rational denominator")
    q = Fraction(n, d)
    if str(q.numerator) != value["numerator"] or str(q.denominator) != value["denominator"]:
        raise ValueError("noncanonical rational")
    return q


def interval(value):
    a, b = (value["lo"], value["hi"]) if isinstance(value, dict) else value
    a, b = fraction(a), fraction(b)
    if a > b:
        raise ValueError("reversed interval")
    return a, b


def add(a, b):
    return a[0]+b[0], a[1]+b[1]


def sub(a, b):
    return a[0]-b[1], a[1]-b[0]


def mul(a, b):
    values = [x*y for x in a for y in b]
    return min(values), max(values)


def scale(a, s):
    return mul(a, (s, s))


def square(a):
    return (Fraction(0) if a[0] <= 0 <= a[1] else min(x*x for x in a), max(x*x for x in a))


def divide(a, b):
    if b[0] <= 0 <= b[1]:
        raise ValueError("division interval contains zero")
    return mul(a, (1/b[1], 1/b[0]))


def contains(outer, inner):
    return outer[0] <= inner[0] <= inner[1] <= outer[1]


def energy(delta):
    return sum((G[i][j]*delta[i]*delta[j] for i in range(2) for j in range(2)), Fraction(0))


def nearest_even(value):
    value *= 1 << 32
    low = value.numerator // value.denominator
    return min((low, low+1), key=lambda k: (abs(Fraction(k)-value), k % 2))


def payload(value, size):
    if type(value) is not str:
        raise TypeError("hex payload must be a string")
    raw = bytes.fromhex(value)
    if len(raw) != size or raw.hex() != value:
        raise ValueError("noncanonical hex or wrong payload length")
    return raw


def pair_parameters(raw):
    signed = [int.from_bytes(raw[i:i+8], "little", signed=True) for i in (0, 8)]
    return tuple(Fraction(v, 1 << 32) for v in signed), signed


def words(raw):
    return [str(int.from_bytes(raw[i:i+8], "little")) for i in (0, 8)]


def numeric(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("nonnegative finite timing required")
    return Fraction(value)


class Review:
    def __init__(self):
        self.records, self.exceptions, self.names = [], [], set()
        self.identities, self.cases, self.native_expected = [], [], []
        self.deviations, self.metrics = [], {}

    def check(self, name, passed, details=None):
        if name in self.names:
            raise ValueError("duplicate review check " + name)
        self.names.add(name)
        row = {"name": name, "passed": bool(passed)}
        if details is not None:
            row["details"] = details
        self.records.append(row)

    def section(self, name, operation):
        try:
            return operation()
        except Exception as exc:
            item = {"section": name, "type": type(exc).__name__, "message": str(exc),
                    "traceback": traceback.format_exc().replace(str(ROOT), "<repo>")}
            self.exceptions.append(item)
            self.check(name + "/exception", False, item)
            return None

    def read(self, path):
        raw = path.read_bytes()
        self.identities.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
        return raw


def sources(review, result):
    raw = review.read(PROTOCOL)
    review.check("protocol/identity", sha(raw) == PROTOCOL_SHA)
    protocol = strict_json(raw)
    review.check("protocol/frozen", protocol["frozen"] is True and len(protocol["source_sha256"]) == 11)
    review.check("result/protocol", result["protocol"] == {"sha256": PROTOCOL_SHA, "frozen": True})
    observed = result["source_records"]
    review.check("source/records_set", len(observed) == 11
                 and {v["path"] for v in observed} == set(protocol["source_sha256"]))
    base = None
    for name, expected in protocol["source_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid source path")
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError("source escapes repository")
        data = review.read(path)
        rows = [v for v in observed if v["path"] == name]
        review.check("source/" + name, sha(data) == expected and len(rows) == 1
                     and rows[0]["expected_sha256"] == rows[0]["actual_sha256"] == expected
                     and rows[0]["bytes"] == len(data))
        if name == BASE_PATH:
            review.check("base/identity", expected == BASE_SHA)
            base = strict_json(data)
    if base is None:
        raise ValueError("missing bound base result")
    return protocol, base


def prepared(review, label, family, original, a):
    saved = family["prepared"]
    stats, readouts = saved["statistics"], saved["readouts"]
    review.check(label + "/prepared_identity", fraction(saved["a"]) == a
                 and saved["source_sha256"] == BASE_SHA and stats["source_sha256"] == BASE_SHA)
    totals = {}
    for name, item, weighted in (("M", "F", False), ("Ma", "Fa", False), ("Mb", "Fb", False),
                                 ("S2", "F", True), ("S2a", "Fa", True), ("S2b", "Fb", True)):
        value = (Fraction(0), Fraction(0))
        for n, term in enumerate(original["oracle"]["terms"], 1):
            if term["n"] != n:
                raise ValueError("source cumulative term order mismatch")
            value = add(value, scale(interval(term[item]), Fraction(2*n-1 if weighted else 1)))
        totals[name] = value
    mean = scale(totals["M"], Fraction(1, 8))
    variance = scale(sub(totals["S2"], square(totals["M"])), Fraction(1, 64))
    for name, value in (("M", totals["M"]), ("S2", totals["S2"]), ("m", mean), ("v", variance)):
        review.check(label + "/statistics/" + name, contains(interval(stats[name]), value))
    root, stored_v = interval(stats["sqrt_1_plus_v"]), interval(stats["v"])
    review.check(label + "/sqrt_inclusion", root[0] > 0 and root[0]**2 <= 1+stored_v[0]
                 and root[1]**2 >= 1+stored_v[1])
    fvalue = sub(mean, scale(sub(root, (Fraction(1), Fraction(1))), Fraction(1, 10)))
    c_count = interval(original["oracle"]["curvature"])
    c_ndu = add(scale(c_count, Fraction(21, 160)), (Fraction(1, 360), Fraction(1, 360)))
    for name, expected in (("count", totals["M"]), ("ndu_F", fvalue)):
        item = readouts[name]
        review.check(label + "/" + name + "/value", contains(interval(item["value"]), expected))
        review.check(label + "/" + name + "/curvature", contains(interval(item["curvature"]),
                     c_count if name == "count" else c_ndu))
        limits = (Fraction(0), Fraction(8)) if name == "count" else (Fraction(-1, 80), Fraction(1))
        review.check(label + "/" + name + "/range", tuple(map(fraction, item["target_range"])) == limits)
        reference = family["independent_readouts"][name]
        for field in ("value", "curvature"):
            review.check(label + "/" + name + "/saved_reference/" + field,
                         contains(interval(item[field]), interval(reference[field])))
        for key in ("a", "b"):
            mj = scale(totals["M"+key], Fraction(1, 8))
            vj = scale(sub(totals["S2"+key], scale(mul(totals["M"], totals["M"+key]), Fraction(2))), Fraction(1, 64))
            expected_g = totals["M"+key] if name == "count" else sub(mj, divide(vj, scale(root, Fraction(20))))
            gi = interval(item["gradient"][key])
            review.check(label + "/" + name + "/gradient/" + key, contains(gi, expected_g)
                         and contains(gi, interval(reference["gradient"][key])))
    profile = stats["design_profile"]
    review.check(label + "/profile", fraction(profile["lambda"]) == Fraction(1, 10)
                 and fraction(profile["kappa"]) == Fraction(51, 50)
                 and fraction(profile["epsilon"]) == Fraction(1, 200) and stats["payoff"] == "Y=N_T/8")
    return readouts


def nominal_optimal(n, gradient, d, a):
    """Check exact stationarity on the feasible tangent interval, no solver call."""
    if sum((x*y for x, y in zip(n, gradient)), Fraction(0)) != d:
        return False
    lower, upper = (Fraction(-1, 4)-a, Fraction(-1, 4)), (Fraction(1, 4)-a, Fraction(1, 4))
    if not all(lo <= x <= hi for x, lo, hi in zip(n, lower, upper)):
        return False
    if d == 0:
        return n == (Fraction(0), Fraction(0))
    z = (-gradient[1], gradient[0])
    if z == (0, 0):
        return False
    ranges = [sorted(((lo-x)/direction, (hi-x)/direction))
              for x, direction, lo, hi in zip(n, z, lower, upper) if direction]
    lo, hi = max(v[0] for v in ranges), min(v[1] for v in ranges)
    cross = sum((n[i]*G[i][j]*z[j] for i in range(2) for j in range(2)), Fraction(0))
    return max(lo, min(hi, -cross/energy(z))) == 0


def response(raw, a, d, name, readout):
    parameters, signed = pair_parameters(raw)
    delta = parameters[0]-a, parameters[1]
    ga, gb = (interval(readout["gradient"][key]) for key in ("a", "b"))
    corners = [x*delta[0]+y*delta[1]-d for x in ga for y in gb]
    residual, e = (min(corners), max(corners)), energy(delta)
    linear, remainder = max(map(abs, residual)), interval(readout["curvature"])[1]*e
    bound = linear+remainder
    target = tuple(v+d for v in interval(readout["value"]))
    limits = tuple(map(fraction, readout["target_range"]))
    gates = {"candidate_in_parameter_box": all(Fraction(-1, 4) <= v <= Fraction(1, 4) for v in parameters),
             "target_interval_in_readout_range": limits[0] <= target[0] <= target[1] <= limits[1],
             "response_error_within_tolerance": bound <= abs(d)/4}
    gain = Fraction(40, 41)*(d-bound) if name == "ndu_F" else None
    if name == "ndu_F":
        gates["strict_positive_ndu_gain"] = d == 0 or gain > 0
    return {"parameters": parameters, "signed": signed, "delta": delta, "energy": e,
            "residual": residual, "linear": linear, "remainder": remainder, "bound": bound,
            "target": target, "gain": gain, "gates": gates}


def response_record_matches(saved, value):
    return (all(fraction(saved["parameters"][k]) == value["parameters"][i]
                and fraction(saved["delta"][k]) == value["delta"][i] for i, k in enumerate(("a", "b")))
            and fraction(saved["energy"]) == value["energy"]
            and interval(saved["linear_response_residual"]) == value["residual"]
            and fraction(saved["linear_residual_bound"]) == value["linear"]
            and fraction(saved["curvature_remainder_bound"]) == value["remainder"]
            and fraction(saved["response_error_bound"]) == value["bound"]
            and interval(saved["target_interval"]) == value["target"]
            and saved["checks"] == value["gates"]
            and (saved["gain_lower"] is None if value["gain"] is None else fraction(saved["gain_lower"]) == value["gain"]))


def case_review(review, label, a, d, name, item, readout, protocol):
    record, candidate = item["proposal"], item["proposal"]["candidate"]
    if candidate is None:
        raise ValueError("normal qualification candidate is missing")
    raw = payload(candidate["pair_hex"], 16)
    value = response(raw, a, d, name, readout)
    old = int(a*(1 << 32)).to_bytes(8, "little", signed=True)+bytes(8)
    review.check(label + "/identity", item["status"] == "completed" and record["readout"] == name
                 and fraction(record["d"]) == d and record["source_sha256"] == BASE_SHA)
    review.check(label + "/old_bytes", payload(record["old"]["pair_hex"], 16) == old
                 and record["old"]["pair_sha256"] == sha(old))
    review.check(label + "/actual_storage", candidate["pair_sha256"] == sha(raw)
                 and candidate["signed_q32"] == dict(zip(("a", "b"), map(str, value["signed"])))
                 and candidate["u64_words_hex"] == [format(int(v), "016x") for v in words(raw)]
                 and candidate["int64_encodable"] is True)
    for i, key in enumerate(("a", "b")):
        review.check(label + "/actual/" + key, fraction(candidate["parameters"][key]) == value["parameters"][i]
                     and fraction(candidate["delta"][key]) == value["delta"][i])
    review.check(label + "/energy", fraction(candidate["energy"]) == value["energy"])
    for key, expected in (("linear_residual_bound", value["linear"]),
                          ("curvature_remainder_bound", value["remainder"]), ("response_error_bound", value["bound"]),
                          ("response_tolerance", abs(d)/4)):
        review.check(label + "/" + key, fraction(record[key]) == expected)
    review.check(label + "/linear_interval", interval(record["linear_response_residual"]) == value["residual"])
    review.check(label + "/target", interval(record["target_interval"]) == value["target"])
    review.check(label + "/gates", record["checks"] == value["gates"]
                 and record["gain_requirement_applies"] is (name == "ndu_F" and d != 0))
    gain_ok = record["gain_lower"] is None if value["gain"] is None else fraction(record["gain_lower"]) == value["gain"]
    review.check(label + "/gain", gain_ok)
    status = "no_change" if d == 0 else ("accepted" if all(value["gates"].values()) else "rejected")
    review.check(label + "/decision", record["status"] == status and record["applied"]
                 == (candidate if status == "accepted" else record["old"]))
    nominal = tuple(fraction(record["nominal"]["parameters"][k]) for k in ("a", "b"))
    n = nominal[0]-a, nominal[1]
    gradient = tuple(sum(interval(readout["gradient"][k]), Fraction(0))/2 for k in ("a", "b"))
    review.check(label + "/nominal_equality_and_optimality", nominal_optimal(n, gradient, d, a))
    review.check(label + "/nominal_energy", fraction(record["nominal"]["energy"]) == energy(n)
                 and fraction(record["nominal"]["midpoint_linear_response"]) == d)
    review.check(label + "/rounding", value["signed"] == [nearest_even(v) for v in nominal])
    recomputed = item["independent_recompute"]
    review.check(label + "/saved_independent_actual", response_record_matches(recomputed["actual"], value))
    optimum = recomputed["independent_box_optimum"]
    review.check(label + "/saved_independent_nominal", tuple(map(fraction, optimum["parameters"])) == nominal
                 and tuple(map(fraction, optimum["delta"])) == n and fraction(optimum["energy"]) == energy(n))
    expected_counts = dict.fromkeys(protocol["valid_counter_expectations"], 0)
    expected_counts.update(program_attempts=1, program_completed=1)
    expected_counts[status] = 1
    if d:
        expected_counts.update(box_solve_attempts=1, box_solve_completed=1, nominal_feasible=1)
    review.check(label + "/call_counts", record["counts_this_call"] == expected_counts
                 and all(type(v) is int for v in record["counts_this_call"].values()))
    review.cases.append({"label": label, "readout": name, "d": str(d), "status": status,
        "delta_a": str(value["delta"][0]), "delta_b": str(value["delta"][1]),
        "bound_exact": str(value["bound"]), "bound_ratio_approx": float(value["bound"]/abs(d)) if d else 0.0,
        "gain_lower_exact": str(value["gain"]) if value["gain"] is not None else None,
        "gain_lower_approx": float(value["gain"]) if value["gain"] is not None else None})
    if status == "accepted":
        review.native_expected.append((label + "/native", old, raw, item["native"], value))
    elif d:
        review.check(label + "/no_native", item["native"]["status"] == "not_called_rejected")


def native_review(review, result):
    before = bytes(range(33))
    expected = [("global/wrapper33", 33, 33, before, before, words(before[:16]), ["0", "0"], 1 << 32)]
    for label, old, new, saved, value in review.native_expected:
        entries = (("apply", old, new, old, new, 16, 0), ("stale", new, new, old, new, 16, 1),
                   ("extent15", new, new, new, old, 15, 2), ("rollback", new, old, new, old, 16, 0))
        labels = []
        for suffix, first, last, compare, replacement, extent, returned in entries:
            name = label + "/" + suffix
            labels.append(name)
            expected.append((name, 16, extent, first, last, words(compare), words(replacement), returned))
        review.check(label + "/restored", saved["status"] == "completed" and saved["restored"] is True
                     and payload(saved["final_hex"], 16) == old and saved["call_labels"] == labels)
        review.check(label + "/actual_after_apply", response_record_matches(saved["actual_after_apply"], value))
    records = result["native"]["call_records"]
    review.check("native/order", [row["label"] for row in records] == [row[0] for row in expected])
    review.check("native/global_copy", result["native"]["global_control"] == records[0])
    total_ns = 0
    for entry, row in zip(expected, records):
        label, allocation, extent, first, last, compare, replacement, returned = entry
        raw_return = int(row["raw_return_word"])
        review.check(label + "/saved_return", str(raw_return) == row["raw_return_word"] and raw_return == returned
                     and row["abi_error"] == returned >> 32
                     and row["program_return"] == (None if returned >> 32 else returned & ((1 << 32)-1)))
        review.check(label + "/saved_allocation", row["allocated_bytes"] == allocation and row["claimed_length"] == extent
                     and payload(row["before_hex"], allocation) == first and payload(row["after_hex"], allocation) == last
                     and row["before_sha256"] == sha(first) and row["after_sha256"] == sha(last)
                     and row["expected_u64"] == compare and row["replacement_u64"] == replacement)
        ns = row["native_call_with_ctypes_ns"]
        if type(ns) is not int or ns < 0:
            raise ValueError("invalid native timing")
        total_ns += ns
    review.check("native/timing_sum", total_ns == result["cost"]["native_call_with_ctypes_ns_sum"])
    review.metrics["native_calls_recomputed"] = len(expected)
    review.metrics["native_call_ns_sum"] = total_ns


def costs(review, result):
    cost = result["cost"]
    wall, cpu = numeric(cost["total_wall_seconds"]), numeric(cost["total_cpu_seconds"])
    phases = cost["phases"]
    names = ["source_binding", "scientific_imports", "source_result_load",
             "prepare/neutral", "independent_readout_composition/neutral",
             "prepare/constant_negative", "independent_readout_composition/constant_negative",
             "native_load", "wrapper33_control", "proposals_and_native/neutral",
             "proposals_and_native/constant_negative", "input_rejections", "native_cleanup"]
    review.check("cost/phase_order", [row["name"] for row in phases] == names)
    phase_wall = sum((numeric(row["wall_seconds"]) for row in phases), Fraction(0))
    phase_cpu = sum((numeric(row["cpu_seconds"]) for row in phases), Fraction(0))
    review.check("cost/nonoverlapping_phase_bounds", phase_wall <= wall and phase_cpu <= cpu)
    review.check("cost/native_nested", Fraction(review.metrics["native_call_ns_sum"], 10**9) <= wall
                 and cost["nested_times_must_not_be_added"] is True)
    review.check("cost/scope", cost["final_json_serialization_included"] is False
                 and "Excludes startup, final JSON serialization, scheduling, transfer and research" in cost["scope"])
    review.check("cost/rss", type(cost["peak_rss_bytes"]) is int and cost["peak_rss_bytes"] >= 0)
    review.metrics.update(qualification_wall_seconds=float(wall), qualification_cpu_seconds=float(cpu),
                          phase_wall_seconds=float(phase_wall), phase_cpu_seconds=float(phase_cpu),
                          peak_rss_bytes=cost["peak_rss_bytes"])


def totals_review(review, result, protocol):
    nonzero = [row for row in review.cases if Fraction(row["d"]) != 0]
    zeroes = [row for row in review.cases if Fraction(row["d"]) == 0]
    accepted = sum(row["status"] == "accepted" for row in nonzero)
    review.check("structure/recomputed_cases", len(nonzero) == 12 and len(zeroes) == 4)
    review.check("decision/totals", result["accepted_count"] == accepted and result["rejected_count"] == 12-accepted)
    for name, _ in FAMILIES:
        family = next(row for row in result["families"] if row["family"] == name)
        observed = {kind: sum(row["status"] == "accepted" and row["readout"] == kind
                            and row["label"].startswith("case/"+name+"/") for row in nonzero) for kind in TARGETS}
        review.check("decision/"+name+"/nonvacuity", family["accepted_by_readout"] == observed
                     and all(value >= 1 for value in observed.values()))
    records = result["check_records"]
    review.check("qualification/schema", result["schema"] == "hepta.hcsn.boxed-ndu-weight-result.v1")
    review.check("qualification/status", result["run_completed"] is True and result["all_passed"] is True
                 and result["failures"] == [])
    review.check("qualification/actual_checks", len(records) == result["checks"] == result["checks_passed"] == 291+5*accepted
                 and len({row["name"] for row in records}) == len(records) and all(row["passed"] is True for row in records))
    expected = {k: accepted if v == "$accepted" else 12-accepted if v == "$rejected" else v
                for k, v in protocol["valid_counter_expectations"].items()}
    counts = result["execution_counts"]
    review.check("counts/program_35", len(expected) == 35 and counts["program"] == expected
                 and all(type(v) is int and v >= 0 for v in counts["program"].values()))
    review.check("counts/native", counts["native"] == {"load_attempts": 1, "load_completed": 1,
                 "call_attempts": 1+4*accepted, "call_completed": 1+4*accepted}
                 and counts["native_load_wrapper"] == {"attempts": 1, "completed": 1})
    ref = counts["independent_reference"]
    review.check("counts/reference", ref["sqrt_interval_attempts"] == ref["sqrt_interval_completed"] == 2
                 and ref["isqrt_calls"] == 4 and all(type(v) is int and v >= 0 for v in ref.values())
                 and ref["active_set_candidate_feasible"] <= ref["active_set_candidate_attempts"])
    rejects = result["rejections"]
    review.check("rejections/names", len(rejects) == 12 and [row["name"] for row in rejects] == protocol["rejection_names"])
    for row in rejects:
        name = row["name"]
        review.check("reject/"+name, row["status"] == "completed"
                     and row["exception"]["type"] == protocol["expected_rejection_exception_types"][name]
                     and row["counters"] == protocol["rejection_counter_expectations"][name]
                     and all(type(v) is int and v >= 0 for v in row["counters"].values()))
    review.check("zero_work/scope", set(result["zero_work_claims"]) == set(protocol["zero_work_claims"])
                 and all(type(v) is int and v == 0 for v in result["zero_work_claims"].values()))
    env = result["environment"]
    review.check("environment", env["forbidden_modules_loaded"] == [] and env["machine"] == "x86_64"
                 and env["byteorder"] == "little" and env["platform"].startswith("Linux-"))
    review.metrics.update(accepted_recomputed=accepted, rejected_recomputed=12-accepted,
                          original_checks=result["checks"], original_failures=len(result["failures"]))


def artifacts(review, directory, result, protocol):
    environment = strict_json(review.read(directory / "environment.json"))
    summary = strict_json(review.read(directory / "result_summary.json"))
    manifest = strict_json(review.read(directory / "source_manifest.json"))
    expected = dict(protocol["source_sha256"])
    expected[str(PROTOCOL.relative_to(ROOT))] = PROTOCOL_SHA
    review.check("artifact/source_set", set(manifest) == set(expected) and len(manifest) == 12)
    identities = {row["path"]: row for row in review.identities}
    for name, digest in expected.items():
        evidence = identities[str((ROOT/name).resolve())]
        review.check("artifact/source/"+name, manifest[name] == {"sha256": digest, "bytes": evidence["bytes"]})
    review.check("artifact/environment", environment["python"] == result["environment"]["python"]
                 and environment["platform"] == result["environment"]["platform"]
                 and environment["installed_distribution_versions"] == {})
    review.check("artifact/summary", summary["returncode"] == 0 and summary["timed_out"] is False
                 and summary["result_exists"] is True and summary["all_succeeded"] is True
                 and summary["source_files"] == 12 and summary["archive_sha256"] == ARCHIVE_SHA)
    for name in ("stdout", "stderr"):
        raw = review.read(directory / ("qualification."+name+".txt"))
        review.check("artifact/"+name, sha(raw) == summary[name+"_sha256"])
    child = numeric(summary["qualification_elapsed_seconds"])
    driver = numeric(summary["driver_elapsed_seconds_before_summary_write"])
    review.check("cost/cloud_boundaries", numeric(result["cost"]["total_wall_seconds"]) <= child <= driver)
    review.metrics.update(child_elapsed_seconds=float(child), driver_elapsed_seconds=float(driver))


def family_review(review, result, base, protocol, index):
    name, a = FAMILIES[index]
    family = result["families"][index]
    review.check("family/"+name+"/shape", family["family"] == name and fraction(family["a"]) == a
                 and family["status"] == "completed" and len(family["cases"]) == 6 and len(family["no_change"]) == 2)
    readouts = prepared(review, "prepare/"+name, family, base["families"][index], a)
    def visit(label, item, d, kind):
        review.check(label+"/input", item["readout"] == kind and fraction(item["d"]) == d)
        case_review(review, label, a, d, kind, item, readouts[kind], protocol)
    number = 0
    for kind, targets in TARGETS.items():
        for d in targets:
            label = "case/"+name+"/"+str(number)+"/"+kind
            review.section(label, lambda: visit(label, family["cases"][number], d, kind))
            number += 1
    for number, kind in enumerate(TARGETS):
        label = "no_change/"+name+"/"+kind
        review.section(label, lambda: visit(label, family["no_change"][number], Fraction(0), kind))


def old_count_comparison(review, result, base):
    rows = []
    for i, (name, _) in enumerate(FAMILIES):
        old_cases = base["families"][i]["cases"]
        new_cases = result["families"][i]["cases"][:len(TARGETS["count"])]
        for old, new in zip(old_cases, new_cases):
            op, np = old["proposal"], new["proposal"]
            row = {"family": name, "d": str(fraction(op["d"])), "old_status": op["status"],
                "new_status": np["status"], "same_candidate_bytes": op["candidate"]["pair_hex"] == np["candidate"]["pair_hex"],
                "same_exact_bound": op["response_error_bound"] == np["response_error_bound"]}
            rows.append(row)
            review.check("old_count/"+name+"/"+row["d"]+"/target_identity", op["d"] == np["d"])
    review.metrics["old_count_comparison"] = rows


def audit(review, args):
    encoded = review.read(args.result)
    if args.result.suffix == ".gz":
        if sha(encoded) != args.gzip_sha:
            raise ValueError("compressed artifact SHA mismatch")
        raw = gzip.decompress(encoded)
        review.check("artifact/gzip_identity", sha(encoded) == args.gzip_sha)
    else:
        raw = encoded
    if sha(raw) != args.result_sha:
        raise ValueError("decompressed original result SHA mismatch")
    review.check("artifact/original_identity", sha(raw) == args.result_sha)
    review.metrics.update(raw_result_bytes=len(raw), raw_result_sha256=sha(raw),
                          input_bytes=len(encoded), input_sha256=sha(encoded))
    raw_path = args.result.with_suffix("") if args.result.suffix == ".gz" else args.result
    if raw_path != args.result and raw_path.exists():
        review.check("artifact/retained_raw_roundtrip", review.read(raw_path) == raw)
    result = strict_json(raw)
    bound = review.section("source_gate", lambda: sources(review, result))
    if bound is None:
        return result
    protocol, base = bound
    limit = protocol["execution_limits"]["artifact_member_limit_bytes"]
    if len(raw) > limit:
        review.deviations.append({"kind": "raw_artifact_member_limit_exceeded", "declared_limit_bytes": limit,
            "actual_raw_bytes": len(raw), "raw_sha256": sha(raw), "compressed_bytes": len(encoded),
            "treatment": "Original bytes retained and gzip identity checked; no fields removed and no scientific rerun."})
    review.check("result/families", [row["family"] for row in result["families"]] == [x[0] for x in FAMILIES])
    for index, (name, _) in enumerate(FAMILIES):
        review.section("family/"+name, lambda: family_review(review, result, base, protocol, index))
    review.section("totals", lambda: totals_review(review, result, protocol))
    review.section("native", lambda: native_review(review, result))
    review.section("costs", lambda: costs(review, result))
    review.section("old_count", lambda: old_count_comparison(review, result, base))
    review.section("cloud_artifacts", lambda: artifacts(review, args.result.parent, result, protocol))
    return result


def report_text(data):
    metrics = data["metrics"]
    lines = ["# 盒约束 count／合成 NDU 保存结果独立复核", "",
        "本工具仅以标准库读取原字节、冻结来源及保存值并做精确有理复核；没有重跑资格、模型、oracle 或 ELF。", "",
        "## 结论", "",
        "保存证据检查："+("通过。" if data["evidence_checks_all_passed"] else "存在失败或异常，不能判为通过。"),
        "检查数："+str(data["checks"])+"；失败数："+str(len(data["failures"]))+"；复核异常："+str(len(data["exceptions"]))+"。",
        "", "## 从记录独立导出的结果", "",
        "- 原资格检查数："+str(metrics.get("original_checks", "未验证")),
        "- 重算接受／拒绝："+str(metrics.get("accepted_recomputed", "未验证"))+" / "+str(metrics.get("rejected_recomputed", "未验证")),
        "- 完整 native 调用："+str(metrics.get("native_calls_recomputed", "未验证")),
        "- 原资格 wall / CPU 秒："+str(metrics.get("qualification_wall_seconds", "未验证"))+" / "+str(metrics.get("qualification_cpu_seconds", "未验证")),
        "- native 嵌套调用纳秒合计："+str(metrics.get("native_call_ns_sum", "未验证")), "",
        "下表小数仅用于显示；接受、响应界、增益和最优性检查使用精确 Fraction。", "",
        "| 案例 | d | 状态 | bound/abs(d) | U 增益下界 |", "|---|---:|---|---:|---:|"]
    for row in data["cases"]:
        gain = "—" if row["gain_lower_approx"] is None else format(row["gain_lower_approx"], ".12g")
        lines.append("| "+row["label"]+" | "+row["d"]+" | "+row["status"]+" | "+format(row["bound_ratio_approx"], ".12g")+" | "+gain+" |")
    lines += ["", "## 存储协议偏差", ""]
    if data["protocol_deviations"]:
        for item in data["protocol_deviations"]:
            lines.append("原始结果 "+str(item["actual_raw_bytes"])+" B，超过预声明 "+str(item["declared_limit_bytes"])+" B 单件阈值。原始 SHA："+item["raw_sha256"]+"。")
        lines.append("gzip 原字节解压身份已独立核对；压缩没有追溯消除原始大小偏差。因此 fully_conformant=false，不能把保存值通过写成全部协议均符合。")
    else:
        lines.append("未观察到本工具检查范围内的存储偏差。")
    old = metrics.get("old_count_comparison", [])
    accepted = [row for row in old if row["old_status"] == "accepted"]
    unchanged = [row for row in accepted if row["same_candidate_bytes"] and row["same_exact_bound"]]
    converted = [row for row in old if row["old_status"] == "rejected" and row["new_status"] == "accepted"]
    lines += ["", "## 与保留 count 结果的只读比较", "",
        "旧接受项 "+str(len(accepted))+" 个，其中候选字节和精确响应界均未改变 "+str(len(unchanged))+" 个；旧拒绝项在新方法中变为接受 "+str(len(converted))+" 个。旧记录未改写。",
        "", "## 范围与失败保留", "",
        "核对来源、矩和区间包含、名义等式及可行方向驻点、实际 Q32 四角残差、正增益、35 项计数、12 拒绝、完整回滚字节与真实费用边界。",
        "这些界属于两个固定基点及合成 Y=N/8 payoff；没有计算编辑点前向值，也没有证明原语音／图像任务收益或训练优势。",
        "原失败、所有复核失败及异常完整保存在相邻 JSON；源身份与原始结果 SHA 亦保留。"]
    for item in data["failures"]:
        lines.append("- 失败："+item["name"])
    for item in data["exceptions"]:
        lines.append("- 异常："+item["section"]+" / "+item["type"]+" / "+item["message"])
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, default=RESEARCH / "cloud/colab_boxed_ndu/boxed_ndu_weight.json.gz")
    parser.add_argument("--result-sha", default=RAW_SHA)
    parser.add_argument("--gzip-sha", default=GZIP_SHA)
    parser.add_argument("--output", type=Path, default=RESEARCH / "BOXED_NDU_SAVED_RESULT_REVIEW.json")
    parser.add_argument("--report", type=Path, default=RESEARCH / "BOXED_NDU_SAVED_RESULT_REVIEW.zh.md")
    args = parser.parse_args()
    if args.output.resolve() == args.report.resolve() or args.output.exists() or args.report.exists():
        parser.error("choose distinct new output/report paths; retained evidence is never overwritten")
    for path in (args.output, args.report):
        path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    review = Review()
    original = review.section("review_run", lambda: audit(review, args))
    forbidden = [name for name in sys.modules if name in ("numpy", "scipy", "mpmath", "torch")
                 or name.startswith("tools.hcsn.boxed_ndu_weight_program_20261230")
                 or name.startswith("tools.hcsn.drift_weight_program_20261230")]
    review.check("review/no_forbidden_imports", forbidden == [])
    failures = [row for row in review.records if not row["passed"]]
    data = {"schema": "hepta.hcsn.boxed-ndu-saved-result-review.v1", "checks": len(review.records),
        "evidence_checks_all_passed": not failures, "fully_conformant": not failures and not review.deviations,
        "check_records": review.records, "failures": failures, "exceptions": review.exceptions,
        "protocol_deviations": review.deviations, "metrics": review.metrics, "cases": review.cases,
        "file_identities": review.identities, "reviewer_source_sha256": sha(Path(__file__).read_bytes()),
        "qualification_exception": original.get("exception") if isinstance(original, dict) else None,
        "qualification_failures": original.get("failures") if isinstance(original, dict) else None,
        "review_wall_seconds": time.perf_counter()-started,
        "activities": {"saved_value_review_runs": 1, "model_forward_calls": 0, "oracle_calls": 0,
            "qualification_reruns": 0, "ELF_loads": 0, "native_calls": 0, "training_calls": 0,
            "fresh_special_function_calls": 0, "forbidden_target_modules_loaded": forbidden}}
    report = report_text(data).encode()
    data["report"] = {"path": str(args.report), "bytes": len(report), "sha256": sha(report)}
    with args.report.open("xb") as handle:
        handle.write(report)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"checks": data["checks"], "failures": len(failures),
                     "protocol_deviations": len(review.deviations), "output": str(args.output)}))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
