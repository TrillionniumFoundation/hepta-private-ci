"""Exact cross-world diagnostic of TWO ALREADY OBSERVED stored Q147 points.

No proposal search, NN, hidden/readout, value DP, gradient, new graph, or model
file is executed/written. An exact line-segment feasibility certificate concerns
only the convex segment between the two old stored deltas, not all Q147 edits.
"""
import time
ENTRY = time.monotonic()
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback
from fractions import Fraction as F

sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact(w):
    exponent = (w >> 52) & 2047
    need(exponent != 2047, "finite original F64 word")
    mantissa = w & ((1 << 52) - 1)
    shift = -1074 if exponent == 0 else exponent - 1075
    if exponent:
        mantissa |= 1 << 52
    if w >> 63:
        mantissa = -mantissa
    return F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)


def word(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def scalar(v):
    if not v:
        return {"coefficient_hex": "0", "exponent": 0}
    n, d = v.numerator, v.denominator
    need(d & (d - 1) == 0, "dyadic result")
    k = (abs(n) & -abs(n)).bit_length() - 1
    return {"coefficient_hex": ("-" if n < 0 else "") + format(abs(n) >> k, "x"),
            "exponent": k - (d.bit_length() - 1)}


def unscalar(v):
    n, k = int(v["coefficient_hex"], 16), v["exponent"]
    return F(n << k) if k >= 0 else F(n, 1 << -k)


def ratio(v):
    return {"numerator": str(v.numerator), "denominator": str(v.denominator)}


def save(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        need(f.write(raw) == len(raw), "complete write")
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, "complete readback")
    return pin(raw)


def children_cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def timeout(signum, frame):
    raise TimeoutError("fixed diagnostic wall watchdog")


def main():
    need(sys.flags.optimize == 0 and len(sys.argv) == 3, "unoptimized frozen invocation")
    protocol_path = Path(sys.argv[1])
    protocol_raw = protocol_path.read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], "frozen protocol SHA")
    protocol = json.loads(protocol_raw)
    need(protocol["status"] == "FROZEN_FIXED_DIAGNOSTIC", "frozen protocol")
    need(pin(Path(__file__).read_bytes()) == protocol["source"], "exact source bytes")
    need(Path(sys.executable).resolve() == Path(protocol["python"]["path"]), "qualified Python path")
    need(pin(Path(sys.executable).read_bytes()) == protocol["python"]["pin"], "qualified Python bytes")
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.01, 25 - (time.monotonic() - ENTRY)))
    child_initial = children_cpu()
    output = Path(protocol["output"])
    output.mkdir(exist_ok=False)
    reserve = output / "receipt-reserve.bin"
    data = {"schema": "hepta.cross-world-existing-points.exact-diagnostic.v1", "points": {},
            "cross_slacks": {}, "segment": None, "error": None, "new_QR_NN_DP_graphs": 0,
            "new_weight_artifacts": 0,
            "work": {"existing_parameter_RNE_mul": 0, "existing_parameter_RNE_add": 0,
                     "exact_affine_products": 0, "norm_products": 0, "segment_row_bounds": 0}}
    data_pin = None
    try:
        volume = os.statvfs(output)
        need(volume.f_bavail * volume.f_frsize >= 2 * 1024**3, "two GiB actual headroom")
        reserved = hashlib.shake_256(b"hepta.cross-world-old-points.reserve.v1").digest(1024**2)
        with reserve.open("xb") as f:
            os.posix_fallocate(f.fileno(), 0, len(reserved))
            need(f.write(reserved) == len(reserved), "full reserve write")
            f.flush()
            os.fsync(f.fileno())
        need(reserve.stat().st_blocks * 512 >= len(reserved) and reserve.read_bytes() == reserved,
             "physical reserve and readback")
        save(output / "PROTOCOL_COPY.json", protocol)
        inputs = {}
        for name, info in protocol["inputs"].items():
            p = Path(info["path"])
            need(not p.is_symlink(), "regular original file")
            raw = p.read_bytes()
            need(pin(raw) == info["pin"], "original input: " + name)
            inputs[name] = raw
        model = json.loads(inputs["model"])["network"]
        q_words = [word(x) for row, b in zip(model["w2"][:3], model["b2"][:3]) for x in [*row, b]]
        need(len(q_words) == 147, "complete original Q147")
        q0 = [exact(w) for w in q_words]
        radius_squared = sum((q*q for q in q0), F(0)) / 4
        data["work"]["norm_products"] += 147
        reader_path = Path(protocol["inputs"]["reader"]["path"])
        spec = importlib.util.spec_from_file_location("pinned_existing_parameter_RNE", reader_path)
        rn = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rn)
        need(pin(reader_path.read_bytes()) == protocol["inputs"]["reader"]["pin"], "stable reader")
        deltas, wires, old_reports = {}, {}, {}
        for world in protocol["world_order"]:
            report = json.loads(inputs[world + "_report"])
            plan = report["composed"]["planning"]
            need(report["accepted"] is False and report["parent_retained_complete_bytes_verified"] is True,
                 "original qualified abstention remains unchanged")
            need(report["session_parent_sha256"] == protocol["inputs"]["model"]["pin"]["sha256"],
                 "same original anchor")
            point_words = [int(w, 16) for w in plan["solver"]["point_words"]]
            need(len(point_words) == 147 and plan["solver"]["numerical_kkt_met"] is True,
                 "existing complete finite proposal only")
            stored_words = [rn.exact_add(q, rn.exact_mul(rn.POS_ONE, d)) for q, d in zip(q_words, point_words)]
            data["work"]["existing_parameter_RNE_mul"] += 147
            data["work"]["existing_parameter_RNE_add"] += 147
            delta = [exact(w) - q for w, q in zip(stored_words, q0)]
            norm = sum((d*d for d in delta), F(0))
            data["work"]["norm_products"] += 147
            budget = plan["candidate_budget"]
            need(norm == unscalar(budget["head_anchor_squared_distance"]) and
                 radius_squared == unscalar(budget["head_budget_squared"]) and
                 budget["head_budget_pass"] and norm <= radius_squared, "same actual stored original ball")
            wire = inputs[world + "_P"]
            need(wire[:8] == b"HNPLAN01", "semantic P wire magic")
            dim, count = struct.unpack_from("<II", wire, 8)
            need(dim == 147 and count == protocol["row_counts"][world] and
                 len(wire) == 16 + count * 148 * 8, "complete frozen rows")
            need(report["generated_summary"]["problem_wire_hex"] == wire.hex(), "original report-to-P join")
            deltas[world] = delta
            wires[world] = wire
            old_reports[world] = plan["stored_candidate_halfspaces"]
            data["points"][world] = {"old_solver_words": [format(w, "016x") for w in point_words],
                "old_stored_Q147_words": [format(w, "016x") for w in stored_words],
                "old_stored_delta": [scalar(d) for d in delta], "squared_norm": scalar(norm),
                "original_radius_squared": scalar(radius_squared), "old_accepted": False}
        slacks = {}
        for constraints in protocol["world_order"]:
            wire = wires[constraints]
            rows = [struct.unpack_from("<148Q", wire, 16 + i*148*8)
                    for i in range(protocol["row_counts"][constraints])]
            coefficients = [[exact(w) for w in row[1:]] for row in rows]
            rhs = [exact(row[0]) for row in rows]
            for point in protocol["world_order"]:
                values = [sum((a*d for a, d in zip(row, deltas[point])), F(0)) - b
                          for row, b in zip(coefficients, rhs)]
                data["work"]["exact_affine_products"] += len(rows) * 147
                negatives = [i for i, v in enumerate(values) if v < 0]
                minimum = min(range(len(values)), key=lambda i: values[i])
                if point == constraints:
                    old = old_reports[point]
                    need(old["negative_rows"] == negatives and old["negative_row_count"] == len(negatives)
                         and old["minimum_row"] == minimum and
                         unscalar(old["minimum_slack"]) == values[minimum], "entire diagonal reproduces old native exact result")
                slacks[(constraints, point)] = values
                data["cross_slacks"][constraints + "__" + point] = {
                    "constraint_world": constraints, "point_world": point, "rows": len(values),
                    "negative_rows": negatives, "negative_count": len(negatives), "minimum_row": minimum,
                    "minimum_slack": scalar(values[minimum]), "minimum_approximate": float(values[minimum]),
                    "all_slacks": [scalar(v) for v in values], "all_semantic_rows_satisfied": not negatives}
        left, right = protocol["world_order"]
        lower, upper = F(0), F(1)
        lower_witness = {"domain": "t>=0"}
        upper_witness = {"domain": "t<=1"}
        constant_negative, bounds = [], []
        for world in protocol["world_order"]:
            for i, (s0, s1) in enumerate(zip(slacks[(world, left)], slacks[(world, right)])):
                slope = s1 - s0
                item = {"world": world, "row": i, "s0": scalar(s0), "slope": scalar(slope)}
                if slope > 0:
                    boundary = -s0/slope
                    item.update(kind="lower", boundary=ratio(boundary))
                    if boundary > lower:
                        lower, lower_witness = boundary, item
                elif slope < 0:
                    boundary = -s0/slope
                    item.update(kind="upper", boundary=ratio(boundary))
                    if boundary < upper:
                        upper, upper_witness = boundary, item
                else:
                    item["kind"] = "constant_nonnegative" if s0 >= 0 else "constant_negative"
                    if s0 < 0:
                        constant_negative.append(item)
                bounds.append(item)
                data["work"]["segment_row_bounds"] += 1
        feasible = not constant_negative and lower <= upper
        data["segment"] = {"definition": "delta(t)=(1-t)*stored_delta_IID_000+t*stored_delta_IID_001, 0<=t<=1",
            "real_segment_intersection_nonempty": feasible, "lower": ratio(lower), "upper": ratio(upper),
            "lower_witness": lower_witness, "upper_witness": upper_witness,
            "constant_negative_witnesses": constant_negative, "complete_row_bounds": bounds,
            "endpoint_original_radius_pass": True,
            "real_convex_segment_radius_proof": "Squared norm is convex; both stored endpoint deltas meet same original ball.",
            "new_F64_point_constructed": False, "new_candidate_verified": False,
            "general_Q147_infeasibility_claimed": False,
            "all_truly_safe_policies_infeasible_claimed": False}
        need(data["work"] == protocol["exact_complete_work"], "fixed complete diagnostic extent")
        for name, info in protocol["inputs"].items():
            need(pin(Path(info["path"]).read_bytes()) == info["pin"], "all inputs unchanged: " + name)
        need(pin(Path(__file__).read_bytes()) == protocol["source"] and
             protocol_path.read_bytes() == protocol_raw, "source/protocol unchanged")
    except BaseException:
        data["error"] = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    try:
        data_pin = save(output / "COMPLETE_DATA.json", data)
        reserve.unlink(missing_ok=True)
    except BaseException:
        data["error"] = (data["error"] or "") + "\nPERSISTENCE: " + traceback.format_exc()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    own = usage.ru_utime + usage.ru_stime
    child_delta = children_cpu() - child_initial
    wall = time.monotonic() - ENTRY
    finite = all(math.isfinite(x) and x >= 0 for x in (own, child_delta, wall))
    passed = data["error"] is None and data_pin is not None and finite and child_delta == 0 and own <= 5 and wall <= 20
    result = {"status": "PASS_FIXED_EXACT_DIAGNOSTIC" if passed else "FAILED_PRESERVED",
        "data": data_pin, "error": data["error"], "work": data["work"],
        "CPU_through_snapshot": own, "initial_children_CPU": child_initial, "children_CPU_delta": child_delta,
        "wall_through_snapshot": wall, "peak_RSS_kib": usage.ru_maxrss,
        "new_QR_NN_DP_graphs": 0, "new_weight_artifacts": 0,
        "cost_scope": "Whole process CPU and entry wall through imports, full original-file hashes, exact diagnostic, complete data fsync/readback, post-source checks and reserve release. Final small RESULT/fsync/stdout tail excluded and observed separately."}
    result_pin = save(output / "RESULT.json", result)
    final = resource.getrusage(resource.RUSAGE_SELF)
    final_cpu = final.ru_utime + final.ru_stime
    final_wall = time.monotonic() - ENTRY
    passed = passed and final_cpu <= 5 and final_wall <= 20 and children_cpu() == child_initial
    summary = {k: {j:v for j,v in value.items() if j != "all_slacks"} for k,value in data["cross_slacks"].items()}
    print(json.dumps({"status": "PASS_FIXED_EXACT_DIAGNOSTIC" if passed else "FAILED_PRESERVED",
        "result": result_pin, "post_persist_CPU": final_cpu, "post_persist_wall": final_wall,
        "cross_summary": summary, "real_segment_nonempty": None if data["segment"] is None else data["segment"]["real_segment_intersection_nonempty"]}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
