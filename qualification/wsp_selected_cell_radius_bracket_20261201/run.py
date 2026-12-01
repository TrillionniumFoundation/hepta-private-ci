"""Bind saved certificates and compare scalar radii; no array/solver/DP replay."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import traceback
from fractions import Fraction as F


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected, cap=8 << 20):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        if a.st_size > cap:
            raise ValueError("bounded complete input")
        raw = f.read(cap + 1)
        z = os.fstat(f.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(a) != identity(z) or len(raw) != a.st_size or pin(raw) != expected:
        raise ValueError("saved certificate whole identity")
    return raw


def rational(obj):
    if set(obj) == {"numerator_hex", "denominator_hex"}:
        n, d = int(obj["numerator_hex"], 16), int(obj["denominator_hex"], 16)
    elif set(obj) == {"numerator", "denominator"}:
        n, d = int(obj["numerator"]), int(obj["denominator"])
    else:
        raise ValueError("explicit saved rational encoding")
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > 16384:
        raise ValueError("bounded saved rational")
    return F(n, d)


def pair(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def sqrt_interval(x):
    """18-place directed rational enclosure, verified by exact squaring."""
    if x < 0:
        raise ValueError("nonnegative squared radius")
    scale = 10 ** 18
    lower_integer = math.isqrt(x.numerator * scale * scale // x.denominator)
    lower = F(lower_integer, scale)
    upper = lower if lower * lower == x else F(lower_integer + 1, scale)
    if not lower * lower <= x <= upper * upper:
        raise ArithmeticError("directed square-root enclosure")
    return lower, upper


def main():
    pp, ps, ip, op = sys.argv[1:]
    out = Path(op)
    out.mkdir(mode=0o700, exist_ok=False)
    result = {"schema": "hepta-fixed48-saved-radius-bracket-v1", "status": "FAILED",
              "stage": "SOURCE_AND_INPUT_AUTHENTICATION", "error": None}
    work = {"whole_inputs_read": 0, "saved_scalar_root_enclosures": 0,
            "new_matrix_products": 0, "new_projection_or_solver": 0,
            "new_final_head_words": 0, "new_model_or_DP_calls": 0}

    def budget():
        if time.process_time() - START_CPU > 5 or time.monotonic() - START_WALL > 10:
            raise TimeoutError("fixed saved-scalar budget")

    def write(name, value):
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(raw) > 1 << 20:
            raise ValueError("bounded scalar output")
        with (out / name).open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        return pin(raw)

    try:
        raw_protocol = Path(pp).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != ps:
            raise ValueError("protocol identity")
        p = json.loads(raw_protocol)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
            raise ValueError("not authorized by frozen protocol")
        if not sys.dont_write_bytecode or tuple(sys.version_info[:3]) != (3, 12, 14):
            raise ValueError("original stdlib interpreter contract")
        if set(os.sched_getaffinity(0)) != {5}:
            raise ValueError("one declared CPU")
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        for name, expected in p["source_files"].items():
            if Path(name).name != name:
                raise ValueError("flat source closure")
            read(Path(pp).parent / name, expected)
        input_raw = read(ip, p["input_manifest"], 65536)
        config = json.loads(input_raw)
        if set(config) != set(p["input_files"]):
            raise ValueError("complete fixed input catalog")
        if write("INPUTS.original.json", config) != pin(input_raw):
            raise ValueError("canonical original input manifest required")
        blobs, docs = {}, {}
        for name, expected in p["input_files"].items():
            blobs[name] = read(config[name], expected)
            work["whole_inputs_read"] += 1
            if name != "policy_source":
                docs[name] = json.loads(blobs[name])
            budget()
        new, audit, rb = (docs[k] for k in ("new_result", "new_witness", "new_readback"))
        old, binding, core, system = (docs[k] for k in ("old_dual_result", "old_dual_binding", "new_core_protocol", "system"))
        if new["status"] != "COMPLETE" or not new["projection_returned"] or audit["status"] != "RETURNED":
            raise ValueError("new original projection incomplete")
        if rb["status"] != "PASS" or not rb["external_reaped_exit0"] or not rb["owner_succeeded"] or not rb["cleanup_echild"]:
            raise ValueError("original external/readback chain incomplete")
        if rb["manifest"]["RESULT.json"] != pin(blobs["new_result"]) or rb["manifest"]["WITNESS.json"] != pin(blobs["new_witness"]):
            raise ValueError("same original archive members")
        if new["artifacts"]["WITNESS.json"] != pin(blobs["new_witness"]):
            raise ValueError("new result/witness coupling")
        if old["status"] != "COMPLETE" or not old["old_identity_pass"]:
            raise ValueError("old fixed dual identity not qualified")
        for k in ("matrix", "inner", "outer", "parent_q"):
            if binding["matrix_arrays"][k] != core["payload_pins"][k]:
                raise ValueError("same original matrix/RHS/parent payloads")
        if binding["vector_arrays"]["multipliers"] != core["payload_pins"]["multipliers"]:
            raise ValueError("same old nonnegative multipliers")
        if (binding["binding"]["row_identity_sha256"] != core["row_identity_sha256"]
                or binding["binding"]["rows"] != 657 or system["rows"] != 657
                or system["dimensions"] != 147 or system["fit"] != 53):
            raise ValueError("same finite recorded problem")
        for field, payload in (("matrix_sha256", "matrix"), ("inner_rhs_sha256", "inner"), ("outer_rhs_sha256", "outer")):
            if system[field] != core["payload_pins"][payload]["sha256"]:
                raise ValueError("SYSTEM payload identity")
        if binding["input_files"]["identities"] != pin(blobs["system"]):
            raise ValueError("same complete original SYSTEM")
        c = new["component"]
        if (c["status"] != "COMPLETE" or not c["accepted"] or c["rows"] != 657 or c["columns"] != 147
                or c["raw_delta"]["negative_rows"] or c["represented_delta"]["negative_rows"]
                or audit["rows_completed"] != 657 or audit["representation"]["completed"] != 147
                or rb["saved_rows_checked"] != 657 or rb["saved_repr_words_checked"] != 147):
            raise ValueError("complete saved INNER and final-word witness")
        result["stage"] = "SAVED_SCALAR_ARITHMETIC"
        a = old["aggregate"]
        alpha, beta, L = map(rational, (a["alpha"], a["beta"], a["dual_lower_bound"]))
        if L != alpha - beta / 2 or beta < 0 or L <= 0:
            raise ValueError("same old scalar dual identity")
        B0, R02 = rational(audit["B0"]), rational(audit["original_radius_squared"])
        U2 = rational(c["represented_delta"]["norm_squared"])
        maximum = rational(c["represented_delta"]["maximum_absolute_coordinate"])
        L2 = 2 * L
        if not 0 < R02 < L2 <= U2 <= B0 * B0 or not 0 <= maximum <= B0:
            raise ValueError("ordered original-radius and B0-domain scalars")
        if not c["represented_delta"]["within_B0_coordinate_box"] or not c["B0_l2_accepted"] or c["original_ball_accepted"]:
            raise ValueError("saved domain-gate consistency")
        intervals, root_values = {}, {}
        for label, value in (("lower_radius", L2), ("witness_radius", U2),
                             ("lower_ratio_to_R0", L2 / R02), ("witness_ratio_to_R0", U2 / R02)):
            lo, hi = sqrt_interval(value)
            root_values[label] = (lo, hi)
            intervals[label] = {"lower": pair(lo), "upper": pair(hi)}
            work["saved_scalar_root_enclosures"] += 1
        lo, hi = root_values["lower_radius"][0], root_values["witness_radius"][1]
        worlds = system["worlds"]
        decisions = {(row["world_index"], row["node"]) for row in system["identities"]}
        support_nodes = sum(w["support_nodes"] for w in worlds)
        result.update(stage="COMPLETE", bracket={"lower_squared": pair(L2), "witness_squared": pair(U2),
            "squared_norm_gap": pair(U2 - L2), "radius_gap_upper": pair(hi - lo),
            "B0": pair(B0), "original_R0_squared": pair(R02), "directed_root_intervals": intervals},
            coverage={"worlds": len(worlds), "rows": 657, "all_reported_support_nodes": support_nodes,
                "nodes_with_mutable_rows": len(decisions), "fixed_only_support_nodes": support_nodes - len(decisions),
                "old_lambda_positive_rows": a["positive_rows"], "old_lambda_unique_decisions": a["unique_decisions"],
                "all_old_worlds_record_support_unique": all(w["support_unique"] for w in worlds),
                "uniqueness_not_recomputed_by_this_run": True},
            same_problem_binding=binding["binding"],
            scope={"main_claim": "Radius bracket for the selected positive-support policy cell, conditional on original numerical/source premises.",
                "inner_sufficient_outer_necessary_for_selected_cell": True,
                "all_optimal_policy_extension_requires_independent_old_uniqueness_premise": True,
                "actual_saved_model_attainment_checked": False, "all_state_optimality_claim": False,
                "neural_network_global_optimality_claim": False, "new_quality_or_fresh_claim": False,
                "original_R0_gate_unchanged": True})
        budget()
        result["status"] = "COMPLETE"
    except BaseException:
        result.update(status="FAILED", error=traceback.format_exc())
    result["work"] = work
    result["cost_before_final_write"] = {"self_cpu_seconds": time.process_time() - START_CPU,
        "wall_seconds": time.monotonic() - START_WALL, "external_wait_required_for_full_process_cost": True}
    write("RESULT.json", result)
    print(json.dumps({"status": result["status"], "stage": result["stage"]}, sort_keys=True))
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
