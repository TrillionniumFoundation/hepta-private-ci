#!/usr/bin/env python3
"""One frozen reflected-profile qualification, retaining failures and costs."""
from time import perf_counter, process_time

START, CPU_START = perf_counter(), process_time()

import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys

import mpmath
import numpy as np
import scipy

from reference import analytic, grid_oracle, phase_reference, reset_weights, transition_reference


BOUNDARIES = [-0.45, -0.25, -0.05]
FIELD_MAP = {"call": "c", "call_dy": "cp", "call_dyy": "cpp", "hit": "h",
             "hit_dy": "hp", "hit_dyy": "hpp", "risk_shape": "psi",
             "one_minus_hit": "one_minus_h",
             "risk_shape_dy": "psip", "risk_shape_dyy": "psipp",
             "intercept": "i", "reset_cost": "k", "amplitude": "amplitude",
             "mfpt_reset": "mfpt", "event_rate": "rate",
             "reset_cost_db": "k_db", "event_rate_db": "rate_db", "call_scale": "call_scale"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit("nonempty output refused; no implicit retry")
    out.mkdir(parents=True, exist_ok=True)
    binary = args.binary.resolve()
    checks, calls, observations = [], [], {}

    def check(name, condition, **detail):
        checks.append({"name": name, "passed": bool(condition), **detail})

    def close(name, observed, expected, tolerance):
        error = float(np.max(np.abs(np.asarray(observed) - np.asarray(expected))))
        check(name, math.isfinite(error) and error <= tolerance,
              error=error, tolerance=tolerance)
        return error

    def native(name, command):
        record = {"name": name, "argv": command, "status": "started",
                  "exit_code": None, "wall_seconds": None, "cpu_seconds": None,
                  "native_work_until_successful_parse": None}
        calls.append(record)
        calls_path = out / "CALLS.json"
        calls_path.write_text(json.dumps(calls, indent=2) + "\n")
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = perf_counter()
        proc = None
        try:
            proc = subprocess.run([str(binary), *command], capture_output=True, text=True)
            record.update(status="returned", exit_code=proc.returncode)
        except Exception as error:
            record.update(status="exception", error=repr(error),
                          native_work_until_successful_parse=None)
            raise
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record.update(wall_seconds=perf_counter()-started,
                          cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
            if proc is not None:
                (out / (name + ".stdout")).write_text(proc.stdout)
                (out / (name + ".stderr")).write_text(proc.stderr)
                record.update(stdout_sha256=digest(out / (name + ".stdout")),
                              stderr_sha256=digest(out / (name + ".stderr")))
            else:
                record.update(stdout_sha256=None, stderr_sha256=None,
                              captured_output="unavailable; not represented as empty completed output")
            calls_path.write_text(json.dumps(calls, indent=2) + "\n")
        if proc.returncode:
            raise RuntimeError(f"native phase {name} failed; retained, not retried")
        return proc.stdout

    source_root = Path(__file__).resolve().parent
    sources = {p.name: digest(p) for p in source_root.iterdir()
               if p.is_file() and p.suffix in (".py", ".rs", ".json", ".md")}
    (out / "INPUT_IDENTITY.json").write_text(json.dumps({
        "binary_sha256": digest(binary), "binary_bytes": binary.stat().st_size,
        "source_hashes": sources, "profile": "separate reflected-upper research profile",
        "execution_scope": "analytic/transition qualification only; no task model or training",
    }, indent=2) + "\n")
    failure = None
    try:
        fields = list(csv.DictReader(io.StringIO(native("fields", ["fields"]))))
        calls[-1]["native_work_until_successful_parse"] = {"law_calls": 0, "field_rows": len(fields)}
        check("field_row_count", len(fields) == 55, count=len(fields))
        expected_positions = [0, 1e-12, 1e-8, .005, .025, .25, .45, .65, 1, 1.975, 2]
        expected_grid = [(b, y) for b in [-.45, -.35, -.25, -.15, -.05] for y in expected_positions]
        check("field_registered_inputs", [(float(row["b"]), float(row["y"]))
                                         for row in fields] == expected_grid)
        field_results = []
        for index, raw in enumerate(fields):
            row = {key: float(value) for key, value in raw.items()}
            expected = analytic(row["b"], row["y"])
            errors = {}
            for key, ref_key in FIELD_MAP.items():
                value, ref = row[key], expected[ref_key]
                errors[key] = close(f"field_{index}_{key}", value, ref, 5e-13 * (1 + abs(ref)))
            if 0 < row["y"] <= 1e-8:
                for key, ref_key in (("call", "c"), ("call_dy", "cp"), ("risk_shape_dy", "psip"),
                                     ("one_minus_hit", "one_minus_h")):
                    relative = abs(row[key] / expected[ref_key] - 1)
                    check(f"near_boundary_relative_{index}_{key}", relative <= 3e-10,
                          error=relative, tolerance=3e-10)
            close(f"call_ode_{index}", .5 * row["call"] + .5 * row["call_dy"]
                  - .03125 * row["call_dyy"], row["y"] - .03125 * expected["cpp_zero"], 5e-12)
            close(f"hit_ode_{index}", .5 * row["hit"] + .5 * row["hit_dy"]
                  - .03125 * row["hit_dyy"], 0.0, 5e-12)
            close(f"risk_ode_{index}", .5 * row["risk_shape"] + .5 * row["risk_shape_dy"]
                  - .03125 * row["risk_shape_dyy"], .5 * row["hit"]**2
                  + .0625 * row["hit_dy"]**2, 5e-12)
            check(f"field_shape_{index}", row["call"] >= -1e-14 and row["call_dy"] >= -1e-14
                  and 0 < row["hit"] <= 1 + 1e-14 and row["reset_cost"] > 0
                  and 0 < row["amplitude"] <= 1 + 1e-14 and row["event_rate_db"] > 0)
            field_results.append({"row": row, "reference": expected, "absolute_error": errors})
        observations["fields"] = field_results

        rejection = json.loads(native("reject_escape", ["reject-escape"]))
        calls[-1]["native_work_until_successful_parse"] = {"law_calls": rejection["law_attempts"]}
        check("reject_nonzero_old_escape", rejection["status"] == "rejected"
              and rejection["reason"] == "NonzeroEscape" and rejection["state_unchanged"]
              and rejection["law_attempts"] == 0 and rejection["law_successes"] == 0)
        observations["reject_nonzero_escape"] = rejection

        grid_rows = [grid_oracle(level, b) for b in BOUNDARIES for level in range(6)]
        for row in grid_rows:
            tag = f"grid_{row['boundary']}_{row['level']}"
            close(tag + "_mass", row["stationary_mass"], 1.0, 1e-9)
            close(tag + "_flux", row["stationary_lower_flux"], row["observed"]["rate"], 1e-9)
            check(tag + "_positive_cfl", min(row["active_stationary"]) >= 0
                  and row["maximum_outgoing_probability"] <= 1)
            for key in ("mean_residual_scaled", "hit_residual_scaled", "occupation_residual_scaled"):
                check(tag + "_" + key, row[key] <= 2e-8, error=row[key], tolerance=2e-8)
        for b in BOUNDARIES:
            rows = [row for row in grid_rows if row["boundary"] == b]
            for prev, row in zip(rows, rows[1:]):
                row["previous_error_ratio"] = {
                    key: prev["absolute_error"][key] / value if value else None
                    for key, value in row["absolute_error"].items()}
            check(f"refinement_{b}", all(rows[-1]["absolute_error"][key]
                  < rows[0]["absolute_error"][key] for key in rows[0]["absolute_error"]))
        observations["grid_refinement"] = grid_rows

        law_rows = []
        for index, b in enumerate(BOUNDARIES):
            for mode in ("constant", "upper-edge"):
                argv = [mode, str(b)] + (["4096"] if mode == "constant" else [])
                row = json.loads(native(f"{mode}_{index}", argv))
                calls[-1]["native_work_until_successful_parse"] = {"law_calls": row["law_attempts"]}
                tag = f"{mode}_{b}"
                expected_steps = 4096 if mode == "constant" else 1
                check(tag + "_completed", row["completed_steps"] == expected_steps
                      and row["law_attempts"] == expected_steps and row["law_successes"] == expected_steps)
                check(tag + "_mass_positive_escape", row["maximum_mass_error"] <= 1e-10
                      and row["minimum_probability"] >= -1e-14 and row["maximum_escape"] == 0
                      and row["max_cell_disagreement"] <= 1e-14)
                phase = phase_reference(row["active"], row["age"], row["final_boundary"])
                close(tag + "_phase", [row["observation_call"], row["observation_risk"]], phase, 5e-12)
                if mode == "constant":
                    grid = next(g for g in grid_rows if g["level"] == 0 and g["boundary"] == b)
                    close(tag + "_stationary_active", row["active"], grid["active_stationary"], 5e-9)
                    close(tag + "_stationary_age", row["age"], grid["age_slot_stationary"], 5e-9)
                    close(tag + "_stationary_rate", row["tail_rate"], grid["observed"]["rate"], 1e-7)
                else:
                    initial = np.zeros(40)
                    initial[-1] = 1.0
                    active, age, events = transition_reference(initial, np.zeros(8), b, 0.0)
                    close(tag + "_active", row["active"], active, 5e-14)
                    close(tag + "_age", row["age"], age, 5e-14)
                    close(tag + "_events", row["last_events"], events, 5e-14)
                    close(tag + "_upper_return", row["returned_upper_total"], .3125, 5e-14)
                law_rows.append(row)

            matrix_rows = list(csv.DictReader(io.StringIO(native(f"matrix_{index}", ["matrix", str(b)]))))
            calls[-1]["native_work_until_successful_parse"] = {
                "law_calls": len({item["source"] for item in matrix_rows}),
                "basis": "one completed CLI loop per distinct source column"}
            check(f"matrix_{b}_rows", len(matrix_rows) == 48 * 48, count=len(matrix_rows))
            matrix = np.full((48, 48), np.nan)
            for item in matrix_rows:
                matrix[int(item["target"]), int(item["source"])] = float(item["probability"])
            oracle = np.zeros((48, 48))
            for source in range(48):
                initial = np.zeros(48)
                initial[source] = 1
                active, age, _ = transition_reference(initial[:40], initial[40:], b, 0.0)
                oracle[:, source] = np.r_[active, age]
            close(f"matrix_{b}_independent", matrix, oracle, 5e-14)
            close(f"matrix_{b}_column_mass", matrix.sum(axis=0), 1.0, 5e-14)
            check(f"matrix_{b}_nonnegative", bool(np.all(matrix >= 0)))

        moving = json.loads(native("moving", ["moving", "4096"]))
        calls[-1]["native_work_until_successful_parse"] = {"law_calls": moving["law_attempts"]}
        active, _ = reset_weights(0, -.25)
        age, boundary, total_events, tail_events = np.zeros(8), -.25, 0.0, 0.0
        for step in range(1, 4097):
            new_boundary = -.25 + .15 * math.sin(2 * math.pi * step / 512)
            active, age, event = transition_reference(active, age, new_boundary, (new_boundary-boundary)/.0125)
            boundary = new_boundary
            total_events += event
            if step > 3072:
                tail_events += event
        check("moving_work", moving["completed_steps"] == 4096 and moving["law_attempts"] == 4096
              and moving["law_successes"] == 4096 and moving["b3_interval_changes"] > 0)
        check("moving_mass_positive_escape", moving["maximum_mass_error"] <= 1e-10
              and moving["minimum_probability"] >= -1e-14 and moving["maximum_escape"] == 0)
        close("moving_active_independent", moving["active"], active, 5e-11)
        close("moving_age_independent", moving["age"], age, 5e-11)
        close("moving_events_independent", moving["event_count"], total_events, 5e-10)
        close("moving_tail_events", moving["tail_events"], tail_events, 5e-10)
        close("moving_phase", [moving["observation_call"], moving["observation_risk"]],
              phase_reference(active, age, boundary), 5e-11)
        law_rows.append(moving)
        observations["laws"] = law_rows
    except Exception as error:
        failure = repr(error)
        check("execution_completed", False, error=failure)

    (out / "CALLS.json").write_text(json.dumps(calls, indent=2) + "\n")
    known_law_calls = sum(call["native_work_until_successful_parse"]["law_calls"]
                         for call in calls if call["native_work_until_successful_parse"] is not None)
    unknown_calls = [call["name"] for call in calls if call["native_work_until_successful_parse"] is None]
    result = {"schema": "hcsn.reflected.qualification.v1", "passed": all(c["passed"] for c in checks),
              "checks": checks, "observations": observations, "failure": failure, "calls": calls,
              "work": {"native_commands": len(calls), "known_native_law_calls": known_law_calls,
                       "unknown_native_calls": unknown_calls, "planned_native_law_calls": 16531,
                       "planned_native_cell_updates": 132248, "planned_grid_linear_solves": 54,
                       "planned_independent_moving_cell_steps": 4096,
                       "task_model_forwards": 0, "training_updates": 0},
              "environment": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                              "mpmath": mpmath.__version__, "platform": platform.platform(),
                              "threads": {key: os.environ.get(key) for key in
                                          ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
              "scope": "fixed constants and grids; a separate reflected profile, not HCSNQ001 model compatibility"}
    target = out / "RESULTS.json"
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    timing = {"wall_seconds": perf_counter()-START, "parent_cpu_seconds": process_time()-CPU_START,
              "result_sha256": digest(target), "includes": "imports, native calls, all independent checks and result write",
              "excludes": "interpreter startup, compiler, transport, archive and this final receipt write"}
    (out / "TIMING.json").write_text(json.dumps(timing, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "failures": [c for c in checks if not c["passed"]], "timing": timing}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
