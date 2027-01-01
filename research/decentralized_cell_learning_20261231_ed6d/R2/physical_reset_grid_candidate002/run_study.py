"""Frozen once-only execution of candidate and independent physical references."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from rational_intervals import Meter, Refusal
from reset_optimizer import Request, ResetOptimizer
from green_reference import exhaustive_green_reference


_written_original_bytes = 0


def write_original(path, value):
    global _written_original_bytes
    data = (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    if _written_original_bytes + len(data) > 16 * 1024 * 1024:
        raise RuntimeError("aggregate scientific JSON output limit")
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    _written_original_bytes += len(data)
    return {"name": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class FinalDeadlineMeter(Meter):
    def begin(self, name):
        if name == "final_gate":
            self.deadline = self.clock()
        super().begin(name)


def run_primary(case):
    control = case["control"]
    cls = FinalDeadlineMeter if control == "expired_final" else Meter
    meter = cls(maximum=0 if control == "zero_budget" else 200000)
    if control == "expired_initial":
        meter.deadline = time.monotonic()
    optimizer = None
    delivered = None
    error = None
    state = "OPTIMAL"
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        request = Request.parse(case["input"])
        optimizer = ResetOptimizer(request, meter)
        delivered = optimizer.solve()
    except Refusal as exc:
        state, error = exc.code, str(exc)
    except Exception:
        state, error = "UNEXPECTED_EXCEPTION", traceback.format_exc()
    return {
        "id": case["id"], "state": state, "error": error, "delivered": delivered,
        "provisional": None if optimizer is None else optimizer.provisional,
        "numeric_trace": [] if optimizer is None else optimizer.events,
        "work": meter.snapshot(), "cpu_ns": time.process_time_ns() - cpu,
        "wall_ns": time.perf_counter_ns() - wall,
    }


def run(root):
    started_wall, started_cpu = time.perf_counter_ns(), time.process_time_ns()
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if protocol["status"] != "FROZEN_NOT_EXECUTED":
        raise RuntimeError("protocol is not frozen")
    output = root / "execution001"
    output.mkdir(mode=0o700)
    start = write_original(output / "START.json", {
        "schema": "hepta.physical-reset-grid.start.v1",
        "pid": os.getpid(), "utc_unix_ns": time.time_ns(), "single_execution": True,
        "protocol_sha256": hashlib.sha256((root / "PROTOCOL.json").read_bytes()).hexdigest(),
        "python": sys.version, "argv": sys.argv, "automatic_retry": False,
        "real_model_calls": 0, "training_steps": 0, "owner_writes": 0,
    })
    candidates, references, checks = [], [], []
    candidate_receipt = reference_receipt = None
    failure = None

    def check(condition, name):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    try:
        for case in protocol["cases"]:
            case_result = run_primary(case)
            candidates.append(case_result)
            if case_result["state"] == "UNEXPECTED_EXCEPTION":
                raise RuntimeError("unexpected candidate failure retained: " + case["id"])
        candidate_receipt = write_original(output / "CANDIDATES.json", candidates)
        reread = (output / "CANDIDATES.json").read_bytes()
        check(hashlib.sha256(reread).hexdigest() == candidate_receipt["sha256"], "candidate_seal_readback")
        sealed_candidates = json.loads(reread)
        check(sealed_candidates == candidates, "candidate_seal_payload_equal")
        for case, result in zip(protocol["cases"], sealed_candidates, strict=True):
            check(result["state"] == case["expected"], case["id"] + ":expected_state")
            if result["state"] == "OPTIMAL":
                check(result["delivered"] is not None, case["id"] + ":delivered")
                check(result["delivered"]["parameter_written"] is False, case["id"] + ":no_parameter_write")
                gain = result["delivered"]["gain"]
                check(Fraction(gain["lower"]) >= 0, case["id"] + ":protected_gain")
            else:
                check(result["delivered"] is None, case["id"] + ":no_delivery")
        final_refusal = next(r for r in sealed_candidates if r["id"] == "P_expired_final_deadline")
        check(final_refusal["provisional"] is not None, "final_deadline_retains_provisional")
        check(final_refusal["work"]["attempted"].get("final_gate") == 1, "final_deadline_attempt_recorded")
        check(final_refusal["work"]["completed"].get("final_gate", 0) == 0, "final_deadline_not_completed")
        for case, candidate in zip(protocol["cases"], sealed_candidates, strict=True):
            if not case["reference"]:
                continue
            meter = Meter(maximum=5000000, deadline=time.monotonic() + 480)
            record = {"id": case["id"], "rows": [], "state": "STARTED"}
            references.append(record)
            wall, cpu = time.perf_counter_ns(), time.process_time_ns()
            try:
                reference = exhaustive_green_reference(Request.parse(case["input"]), meter, record["rows"])
                record.update(reference)
            finally:
                record["work"] = meter.snapshot()
                record["cpu_ns"] = time.process_time_ns() - cpu
                record["wall_ns"] = time.perf_counter_ns() - wall
            if candidate["state"] == "OPTIMAL":
                returned = candidate["delivered"]
                check(record["state"] == "OPTIMAL", case["id"] + ":reference_optimal")
                check(record["selected"] == returned["new_index"], case["id"] + ":same_grid_argmax")
                check((record["feasible_minimum"], record["feasible_maximum"]) ==
                      (returned["feasible_minimum"], returned["feasible_maximum"]),
                      case["id"] + ":same_feasible_interval")
                a, b = returned["objective"], record["objective"]
                check(max(Fraction(a["lower"]), Fraction(b["lower"])) <=
                      min(Fraction(a["upper"]), Fraction(b["upper"])),
                      case["id"] + ":independent_objective_overlap")
            elif candidate["state"].startswith("INFEASIBLE_"):
                check(record["state"] == "INFEASIBLE", case["id"] + ":reference_infeasible")
            elif candidate["state"] == "UNCERTAIN_PROTECTION":
                check(record["state"] == "OPTIMAL", case["id"] + ":precision_refusal_not_infeasibility")
            else:
                check(record["state"] == "BASELINE_NOT_FEASIBLE", case["id"] + ":no_silent_clamp")
        expected_points = {"D_single_feasible_age": 256, "E_lower_endpoint": 64,
                           "F_upper_endpoint": 256, "G_signed_low_reward": 64,
                           "H_flat_retains_old": 157}
        for name, expected in expected_points.items():
            value = next(r for r in sealed_candidates if r["id"] == name)
            check(value["delivered"]["new_index"] == expected, name + ":analytic_endpoint_or_tie")
        check(len(candidates) == 19 and len(references) == 13, "complete_frozen_scope")
    except Exception:
        failure = traceback.format_exc()
    if candidate_receipt is None:
        candidate_receipt = write_original(output / "CANDIDATES_PARTIAL.json", candidates)
    reference_receipt = write_original(output / "REFERENCES.json", references)
    result = {
        "schema": "hepta.physical-reset-grid.result.v1",
        "state": "PASSED" if failure is None else "FAILED",
        "failure": failure, "start": start, "candidates": candidate_receipt,
        "references": reference_receipt, "checks": checks,
        "checks_passed": sum(x["passed"] for x in checks),
        "candidate_cases": len(candidates), "reference_cases": len(references),
        "candidate_deliveries": sum(x["delivered"] is not None for x in candidates),
        "candidate_refusals": sum(x["delivered"] is None and x["state"] != "UNEXPECTED_EXCEPTION" for x in candidates),
        "candidate_unexpected_failures": sum(x["state"] == "UNEXPECTED_EXCEPTION" for x in candidates),
        "reference_grid_rows": sum(len(x["rows"]) for x in references),
        "scientific_cpu_ns_through_reference_persistence": time.process_time_ns() - started_cpu,
        "scientific_wall_ns_through_reference_persistence": time.perf_counter_ns() - started_wall,
        "max_rss_kib_self": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "new_scientific_execution": 1, "automatic_retries": 0,
        "HIA_calls": 0, "Rust_calls": 0, "model_calls": 0, "training_steps": 0,
        "owner_writes": 0, "production_adoptions": 0,
        "limits": "Exact fixed regenerative model and encoded reset grid only; no BP benchmark or task-usefulness claim.",
    }
    result_receipt = write_original(output / "RESULT.json", result)
    print(json.dumps({"state": result["state"], "result": result_receipt,
                      "checks_passed": result["checks_passed"], "cases": len(candidates),
                      "reference_cases": len(references), "reference_grid_rows": result["reference_grid_rows"],
                      "output_directory": str(output), "failure": failure}, sort_keys=True), flush=True)
    return 0 if failure is None else 1


if __name__ == "__main__":
    raise SystemExit(run(Path(sys.argv[1])))
