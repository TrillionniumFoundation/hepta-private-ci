"""Frozen external-outcome numeric Cell benchmark, with complete worker costs.

Run with --model CHECKPOINT --output NEW_RESULT.json. Every fixed arm runs in a
fresh CPU process; no weight editing, fitting, GPU training or model adoption.
"""

import time

_ENTRY_TIME = time.perf_counter()

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np

from .plant_task import TRACE_COLUMNS, audit_trace, make_scenario, run_scenario


PROTOCOL_SHA256 = "9253a80cda11b360344f696b4a1548cfeecb90532bd74532e7d961f534a31796"
INPUT_FREEZE_SHA256 = "e0cddf6bfd543e2bab37f6d70600325cc7b25a74e94b80d84c938d0ebd2f98d3"
SOURCE_DIR = Path(__file__).resolve().parent
REPOSITORY = SOURCE_DIR.parents[2]
PROTOCOL_PATH = REPOSITORY / "research/hcsn_foundation_20261227/cell_task_protocol.json"
INPUT_FREEZE_PATH = PROTOCOL_PATH.with_name("cell_task_input_freeze.json")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1 << 20), b""):
            digest.update(data)
    return digest.hexdigest()


def load_protocol():
    if sha256(PROTOCOL_PATH) != PROTOCOL_SHA256:
        raise ValueError("frozen task protocol bytes changed")
    return json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))


def load_input_freeze(protocol):
    if sha256(INPUT_FREEZE_PATH) != INPUT_FREEZE_SHA256:
        raise ValueError("pre-evaluation input freeze bytes changed")
    freeze = json.loads(INPUT_FREEZE_PATH.read_text(encoding="utf-8"))
    if (freeze.get("schema") != "hepta.hcsn.external-cell-task-input-freeze.v1"
            or freeze.get("protocol_sha256") != PROTOCOL_SHA256
            or freeze.get("plant_source_sha256") != sha256(SOURCE_DIR / "plant_task.py")
            or freeze.get("candidate_evaluations_at_freeze") != 0
            or freeze.get("scenario_count") != len(protocol["seeds"])
            or [row["seed"] for row in freeze["scenarios"]] != protocol["seeds"]):
        raise ValueError("input freeze identity mismatch")
    identities = [row["input_sha256"] for row in freeze["scenarios"]]
    aggregate = hashlib.sha256(("\n".join(identities) + "\n").encode()).hexdigest()
    if aggregate != freeze.get("aggregate_input_sha256"):
        raise ValueError("input freeze aggregate mismatch")
    return freeze


def source_identities():
    local = ("cell_task.py", "plant_task.py", "model.py", "program.py",
             "artifacts.py", "hcsn_adapter.py")
    paths = [SOURCE_DIR / name for name in local]
    paths.extend(SOURCE_DIR.parent / directory / filename for directory, filename in (
        ("fixed_upper_moving_implicit_edit_20261222", "implicit.py"),
        ("fixed_upper_moving_phase_20261222", "moving.py"),
        ("fixed_upper_geometry_20261222", "geometry.py"),
        ("fixed_upper_cost_20261222", "fixed_upper.py")))
    return {str(path.relative_to(REPOSITORY)): sha256(path) for path in paths}


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class KnownController:
    def __init__(self, arm, protocol):
        self.arm = arm
        self.settings = dict(protocol["baseline"])
        self.dt = protocol["plant"]["dt"]
        self.previous_signal = None
        self.velocity = 0.0

    def __call__(self, coordinates):
        signal, target, _, _ = coordinates
        if self.arm == "zero":
            return 0.0, {}
        setting = self.settings
        if self.previous_signal is not None:
            sample_velocity = (signal - self.previous_signal) / self.dt
            weight = setting["velocity_ema_new_weight"]
            self.velocity = (1 - weight) * self.velocity + weight * sample_velocity
        self.previous_signal = signal
        command = setting["kp"] * (target - signal) + setting["feedforward_stiffness"] * target
        if self.arm == "observed_pd":
            command -= setting["kd"] * self.velocity
        return command, {}


class StemController:
    """A model sees only public coordinates; per-scenario phase states reset."""

    def __init__(self, stem, state_readout):
        self.stem = stem
        self.state_readout = state_readout
        self.state = None
        self.shadow = stem.initial_state() if state_readout else None

    def __call__(self, coordinates):
        if not self.state_readout:
            features = self.stem.field("CTRL", coordinates)
            return float(features[0]), dict(features=features)
        actual = self.stem.step("CTRL", coordinates, self.state)
        self.state = actual["state"]
        shadow = self.stem.cell.step(self.shadow, 0.0, actual["outputs"][1])
        self.shadow = shadow.state
        phases = [self.state[key] for key in ("x", "v", "b")]
        phases.extend(self.shadow.as_tuple())
        command = self.state["x"] - self.shadow.x
        return command, dict(features=actual["outputs"], phases=phases)


def _summary(rows):
    keys = ("tracking_mse", "safety_cost", "impulse_used", "impulse_fraction",
            "total_task_cost", "final_absolute_error", "maximum_absolute_position",
            "nonzero_actuation_steps", "sensor_saturation_steps")
    return {key: dict(mean=float(np.mean([row[key] for row in rows])),
                      median=float(np.median([row[key] for row in rows])),
                      minimum=float(min(row[key] for row in rows)),
                      maximum=float(max(row[key] for row in rows))) for key in keys}


def _save_scenario(path, scenario, arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays, targets=scenario.targets,
                            standardized_noise=scenario.standardized_noise, forces=scenario.forces,
                            initial_state=np.array([scenario.initial_position, scenario.initial_velocity]),
                            sensor=np.array([scenario.noise_sigma, scenario.delay_ticks]))
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=path.name, bytes=path.stat().st_size, sha256=sha256(path))


def run_worker(arm, model_path, output):
    protocol = load_protocol()
    frozen_inputs = load_input_freeze(protocol)
    if arm not in protocol["arms"]:
        raise ValueError("unknown frozen comparison arm")
    before = source_identities()
    rows, artifacts, audits = [], [], []
    stem = None
    start = time.perf_counter()
    error = None
    model_identity = None
    try:
        if arm.startswith("structured_"):
            from .model import StructuredStem
            stem = StructuredStem(model_path)
            model_identity = dict(manifest_sha256=sha256(Path(model_path) / "manifest.json"),
                                  model_digest=stem.model_digest,
                                  parameter_count=stem.reader.manifest["counts"]["parameter_scalars"],
                                  label=stem.metadata["label"],
                                  compiler_source_sha256=stem.metadata["compiler_source_sha256"])
        elif arm.startswith("analytic_"):
            from .model import AnalyticStem
            stem = AnalyticStem()
        setup_seconds = time.perf_counter() - start
        for index in range(len(protocol["seeds"])):
            scenario = make_scenario(protocol, index)
            if scenario.identity() != frozen_inputs["scenarios"][index]["input_sha256"]:
                raise ValueError("generated scenario differs from its pre-evaluation freeze")
            controller = (StemController(stem, arm.endswith("_state")) if stem is not None
                          else KnownController(arm, protocol))
            stage_start = time.perf_counter()
            metrics, arrays = run_scenario(scenario, controller, protocol)
            audit = audit_trace(scenario, arrays, protocol)
            if stem is not None:
                if arm.endswith("_state"):
                    command = arrays["phases"][:, 0] - arrays["phases"][:, 3]
                else:
                    command = arrays["features"][:, 0]
                if not np.array_equal(command, arrays["trace"][:, 5]):
                    raise ValueError("saved proposal does not match the declared model readout")
            artifact = _save_scenario(output.parent / f"scenario_{scenario.seed}.npz", scenario, arrays)
            metrics["simulation_audit_and_artifact_seconds"] = time.perf_counter() - stage_start
            rows.append(metrics)
            artifacts.append(artifact)
            audits.append(audit)
        if source_identities() != before:
            raise ValueError("task/model source changed during worker execution")
    except Exception as exception:
        setup_seconds = time.perf_counter() - start if not rows else setup_seconds
        error = dict(type=type(exception).__name__, message=str(exception))
    finally:
        if stem is not None and hasattr(stem, "reader"):
            stem.reader.close()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report = dict(
        schema="hepta.hcsn.external-cell-task-arm.v1", arm=arm,
        status="completed" if error is None else "failed", error=error,
        protocol_sha256=PROTOCOL_SHA256, source_sha256=before,
        input_freeze_sha256=sha256(INPUT_FREEZE_PATH),
        aggregate_input_sha256=frozen_inputs["aggregate_input_sha256"],
        model=model_identity, scenarios=rows, summary=_summary(rows) if rows else {},
        completed_scenarios=len(rows), requested_scenarios=len(protocol["seeds"]),
        complete_population=error is None and len(rows) == len(protocol["seeds"]),
        independent_trace_audits=audits, trace_columns=list(TRACE_COLUMNS),
        phase_columns=["actual_x", "actual_v", "actual_b", "shadow_x", "shadow_v", "shadow_b"],
        diagnostic_zero_fill="features/phases without a true presence mask are unavailable, not measured zeros",
        artifacts=artifacts, setup_and_integrity_scan_seconds=setup_seconds,
        worker_entry_to_report_seconds=time.perf_counter() - _ENTRY_TIME,
        process_cpu_at_report_seconds=usage.ru_utime + usage.ru_stime,
        process_maxrss_at_report=usage.ru_maxrss,
        maxrss_unit="KiB on Linux; bytes on macOS",
        cost_note="parent spawn-to-exit ledger includes final report serialization; OS page cache uncontrolled",
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     scipy=importlib.metadata.version("scipy"), platform=platform.platform(),
                     device="CPU", gradient_steps=0, optimizer_steps=0, weight_edits=0),
        external_outcome="actual computed transitions of the independent simulated plant",
        semantic_generalization_measured=False, global_ndu_advantage_established=False,
        production_adoption_authorized=False)
    write_json(output, report)
    return 0 if report["complete_population"] else 2


def paired_comparison(candidate, reference):
    """Negative deltas favor the candidate; all fixed scenarios remain visible."""
    if not candidate["complete_population"] or not reference["complete_population"]:
        return dict(available=False, reason="incomplete fixed population")
    first, second = candidate["scenarios"], reference["scenarios"]
    if [r["input_sha256"] for r in first] != [r["input_sha256"] for r in second]:
        raise ValueError("paired arms did not use identical exogenous inputs")
    delta = [a["total_task_cost"] - b["total_task_cost"] for a, b in zip(first, second)]
    return dict(available=True, candidate=candidate["arm"], reference=reference["arm"],
                cost_difference_by_seed=dict(zip(map(str, [r["seed"] for r in first]), delta)),
                mean_cost_difference=float(np.mean(delta)), median_cost_difference=float(np.median(delta)),
                wins=sum(value < -1e-12 for value in delta),
                losses=sum(value > 1e-12 for value in delta),
                ties=sum(abs(value) <= 1e-12 for value in delta),
                interpretation="descriptive paired finite-population comparison; no tuned winner or significance claim")


def _child_cpu():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return value.ru_utime + value.ru_stime


def run_all(model_path, output):
    protocol = load_protocol()
    frozen_inputs = load_input_freeze(protocol)
    model_path, output = Path(model_path).resolve(), Path(output).resolve()
    if output == model_path or model_path in output.parents:
        raise ValueError("task results must be outside the immutable checkpoint")
    if output.exists():
        raise FileExistsError("result path already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    work = output.with_name(output.name + ".workers")
    work.mkdir(exist_ok=False)
    before = source_identities()
    started, child_start = time.perf_counter(), _child_cpu()
    reports, costs, statuses = {}, {}, {}
    env = dict(os.environ)
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    for arm in protocol["arms"]:
        directory = work / arm
        directory.mkdir()
        report_path = directory / "report.json"
        command = [sys.executable, "-m", "tools.hcsn.foundation_20261227.cell_task",
                   "--model", str(model_path), "--output", str(report_path), "--worker-arm", arm]
        wall_start, cpu_start = time.perf_counter(), _child_cpu()
        timed_out = False
        with (directory / "stdout.txt").open("xb") as stdout, (directory / "stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=REPOSITORY, env=env, stdout=stdout, stderr=stderr)
            try:
                return_code = process.wait(timeout=protocol["runtime"]["worker_timeout_seconds"])
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                return_code = process.wait()
        costs[arm] = dict(spawn_to_exit_wall_seconds=time.perf_counter() - wall_start,
                          complete_child_cpu_seconds=_child_cpu() - cpu_start,
                          exit_code=return_code, timeout=timed_out,
                          includes="interpreter/imports, source checks, model full integrity scan, all scenarios, independent audit, raw NPZ and final JSON writes",
                          process_cold=True, os_cache_controlled=False)
        statuses[arm] = dict(exit_code=return_code, timeout=timed_out,
                             stdout_sha256=sha256(directory / "stdout.txt"),
                             stderr_sha256=sha256(directory / "stderr.txt"),
                             report_file=str(report_path.relative_to(output.parent)))
        if report_path.exists():
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("protocol_sha256") != PROTOCOL_SHA256 or report.get("source_sha256") != before:
                raise ValueError("worker source/protocol identity mismatch")
            for artifact in report["artifacts"]:
                path = directory / artifact["file"]
                if path.stat().st_size != artifact["bytes"] or sha256(path) != artifact["sha256"]:
                    raise ValueError("worker evidence identity mismatch")
            reports[arm] = report
            statuses[arm]["report_sha256"] = sha256(report_path)
    pairs = [(arm, "observed_pd") for arm in protocol["arms"] if arm != "observed_pd"]
    pairs += [("structured_drive", "analytic_drive"), ("structured_state", "analytic_state"),
              ("structured_state", "structured_drive"), ("analytic_state", "analytic_drive")]
    comparisons = [paired_comparison(reports[a], reports[b]) for a, b in pairs if a in reports and b in reports]
    complete = (set(reports) == set(protocol["arms"])
                and all(report["complete_population"] for report in reports.values())
                and all(value["exit_code"] == 0 and not value["timeout"] for value in statuses.values()))
    after = source_identities()
    source_unchanged = after == before
    report = dict(
        schema="hepta.hcsn.external-cell-task-result.v1",
        execution_utc=datetime.now(timezone.utc).isoformat(), client_date="2026-12-27",
        model_directory=str(model_path), protocol_sha256=PROTOCOL_SHA256, protocol=protocol,
        input_freeze_sha256=sha256(INPUT_FREEZE_PATH),
        aggregate_input_sha256=frozen_inputs["aggregate_input_sha256"],
        source_sha256_before=before, source_sha256_after=after, source_unchanged=source_unchanged,
        all_fixed_arms_completed=complete, execution_qualified=complete and source_unchanged,
        arm_summaries={name: value["summary"] for name, value in reports.items()},
        arm_models={name: value["model"] for name, value in reports.items()},
        arm_statuses=statuses, complete_worker_costs=costs, paired_comparisons=comparisons,
        total_worker_cpu_seconds=_child_cpu() - child_start,
        total_orchestration_to_report_wall_seconds=time.perf_counter() - started,
        parent_process_cpu_at_report_seconds=time.process_time(),
        cost_boundary="every worker ledger is spawn-to-exit; parent ledger excludes its own final JSON write and launcher startup; no hardware or OS-cache equivalence claim",
        actual_worker_count=len(costs), fixed_scenario_count=len(protocol["seeds"]),
        fixed_steps_per_scenario=protocol["steps"], no_case_or_seed_dropped=complete,
        missing_cases_retained_as_failures=True,
        quality_gate="none; task costs and all negative differences are reported without changing the protocol",
        semantic_generalization_measured=False, global_ndu_advantage_established=False,
        production_cell_owner_integration_tested=False,
        task_outcome_kind="closed-loop outcomes in an independently implemented simulated physical environment")
    write_json(output, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--worker-arm", help=argparse.SUPPRESS)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if args.worker_arm is not None:
        return run_worker(args.worker_arm, args.model, output)
    report = run_all(args.model, output)
    print(json.dumps(dict(result=str(output), execution_qualified=report["execution_qualified"],
                          arms=report["arm_summaries"], comparisons=report["paired_comparisons"]),
                     sort_keys=True, allow_nan=False))
    return 0 if report["execution_qualified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
