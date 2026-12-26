"""Frozen paired costs of accepted old/new uncorrected renewal APIs."""

import argparse
import gc
import hashlib
import json
import math
import os
import platform
import re
import statistics
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path

PROCESS_STARTED = time.perf_counter()
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
for thread_key in THREAD_KEYS:
    os.environ[thread_key] = "1"

import numpy as np
import scipy
from threadpoolctl import threadpool_info, threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from moving_boundary import quadrature_grid
from renewal_vjp.manual import RenewalProfile
from renewal_vjp.manual import evaluate as old_evaluate

from aggregate_renewal.forward import AggregateProfile
from aggregate_renewal.forward import evaluate as new_evaluate
from aggregate_renewal.manual import vjp as new_vjp


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(item) for item in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    return value


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(clean(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def error_record(error):
    return {
        "exception_type": type(error).__name__,
        "error": str(error),
        "traceback": traceback.format_exc(),
    }


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def host_observation():
    try:
        load = list(os.getloadavg())
    except (AttributeError, OSError):
        load = None
    try:
        affinity = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        affinity = None
    pools = [
        {
            key: item.get(key)
            for key in ("internal_api", "user_api", "prefix", "num_threads", "version")
        }
        for item in threadpool_info()
    ]
    return {
        "utc": datetime.now(UTC).isoformat(),
        "logical_cpu_count": os.cpu_count(),
        "affinity_count": affinity,
        "load_average": load,
        "threadpools": pools,
        "single_thread_verified": bool(pools)
        and all(item["num_threads"] == 1 for item in pools),
    }


def memory_info(tape, backward):
    arrays = {
        "times": tape.profile.times,
        "grid": tape.profile.grid,
        "weights": tape.profile.weights,
        "boundary": tape.boundary,
        "intensity": tape.intensity,
    }
    arrays["density" if hasattr(tape, "density") else "reset_flux"] = (
        tape.density if hasattr(tape, "density") else tape.reset_flux
    )
    seen, unique_bytes = set(), 0
    for value in arrays.values():
        owner = value
        while isinstance(owner.base, np.ndarray):
            owner = owner.base
        if id(owner) not in seen:
            unique_bytes += owner.nbytes
            seen.add(id(owner))
    return {
        "named_array_bytes": {name: value.nbytes for name, value in arrays.items()},
        "unique_retained_array_bytes": unique_bytes,
        "estimated_array_bytes": tape.profile.estimated_array_bytes,
        "old_saved_mass_bytes_during_replay": None
        if backward is None
        else backward.get("saved_mass_bytes"),
        "new_saved_density_bytes_from_forward": None
        if backward is None
        else backward.get("saved_density_bytes"),
        "peak_rss": None,
        "interpretation": "Named arrays with different lifetimes; not peak RSS.",
    }


def snapshot(case, tape, backward):
    count = float(np.trapezoid(tape.intensity, tape.profile.times))
    gradient = None
    if backward is not None:
        parts = backward["gradients"]
        gradient = np.r_[
            parts["boundary"],
            *[
                parts[name]
                for name in ("initial_margin", "reset_margin", "drift", "sigma")
            ],
        ]
    return {
        "intensity": tape.intensity,
        "count": count,
        "objective": float(
            case["u"] @ tape.intensity + case["count_coefficient"] * count
        ),
        "gradient": gradient,
        "memory": memory_info(tape, backward),
    }


def compare(protocol, reference, actual):
    spec = protocol["preflight"]
    checks, errors = {}, {}
    for name in ("intensity", "count", "objective", "gradient"):
        if actual[name] is None:
            continue
        old, new = np.asarray(reference[name]), np.asarray(actual[name])
        prefix = "gradient" if name == "gradient" else "forward"
        checks[name] = bool(
            old.shape == new.shape
            and np.isfinite(new).all()
            and np.isfinite(old).all()
            and np.allclose(
                old,
                new,
                atol=spec[prefix + "_atol"],
                rtol=spec[prefix + "_rtol"],
            )
        )
        errors[name] = float(np.max(abs(old - new))) if old.shape == new.shape else None
    return {
        "checks": checks,
        "maximum_absolute_errors": errors,
        "passed": all(checks.values()),
    }


def invoke(case, arm, metric):
    if metric == "manual_vjp":
        tape = case["tapes"][arm]
    else:
        call = old_evaluate if arm == "old" else new_evaluate
        tape = call(case["profiles"][arm], case["boundary"], *case["physical"])
    backward = None
    if metric != "forward":
        backward = (
            tape.vjp(case["v"])
            if arm == "old"
            else new_vjp(tape, case["v"], count_upstream=0.0)
        )
    return tape, backward


def prepare_case(protocol, intervals, order, record):
    spec = protocol["inputs"]
    times = np.arange(intervals + 1) * (spec["macro_times"][-1] / intervals)
    boundary = np.interp(times, spec["macro_times"], spec["macro_boundary"])
    difference = np.diff(times)
    tau = np.r_[
        difference[0] / 2, (difference[:-1] + difference[1:]) / 2, difference[-1] / 2
    ]
    u = tau * (
        np.cos(2 * np.pi * times / times[-1])
        - 0.3 * np.sin(4 * np.pi * times / times[-1])
    )
    coefficient = protocol["objective"]["count_coefficient"]
    case = {
        "boundary": boundary,
        "physical": tuple(
            spec[name] for name in ("initial_margin", "reset_margin", "drift", "sigma")
        ),
        "u": u,
        "v": u + coefficient * tau,
        "count_coefficient": coefficient,
        "profiles": {},
        "tapes": {},
    }
    record.update(
        {
            "intervals": intervals,
            "times": times,
            "boundary": boundary,
            "count_weights": tau,
            "signed_intensity_weights": u,
            "effective_upstream": case["v"],
            "profile_order": order,
            "profile_construction_ns": {},
            "backward_tape_setup_ns": {},
            "preflight_backward_ns": {},
            "snapshots": {},
        }
    )
    kwargs = {
        key: spec[key]
        for key in ("nodes", "cutoff", "mass_tolerance", "array_budget_bytes")
    }
    for arm in order:
        constructor = RenewalProfile if arm == "old" else AggregateProfile
        started = time.perf_counter_ns()
        case["profiles"][arm] = constructor(times, spec["refractory"], **kwargs)
        record["profile_construction_ns"][arm] = time.perf_counter_ns() - started
    for arm in order:
        started = time.perf_counter_ns()
        tape, _ = invoke(case, arm, "forward")
        record["backward_tape_setup_ns"][arm] = time.perf_counter_ns() - started
        case["tapes"][arm] = tape
        started = time.perf_counter_ns()
        _, backward = invoke(case, arm, "manual_vjp")
        record["preflight_backward_ns"][arm] = time.perf_counter_ns() - started
        record["snapshots"][arm] = snapshot(case, tape, backward)
    case["reference"] = record["snapshots"]["old"]
    record["comparison"] = compare(
        protocol, case["reference"], record["snapshots"]["new"]
    )
    record["passed"] = record["comparison"]["passed"]
    record["timing_eligible"] = record["passed"]
    return case


def timed_pair(protocol, case, metric, order):
    results, durations, failures = {}, {}, {}
    gc.collect()
    for arm in order:
        started = time.perf_counter_ns()
        try:
            results[arm] = invoke(case, arm, metric)
        except Exception as error:  # noqa: BLE001 - retain both arms of a failed pair
            durations[arm] = time.perf_counter_ns() - started
            failures[arm] = error_record(error)
        else:
            durations[arm] = time.perf_counter_ns() - started
    comparisons, memories, observed_outputs = {}, {}, {}
    for arm, (tape, backward) in results.items():
        try:
            observed = snapshot(case, tape, backward)
            comparisons[arm] = compare(protocol, case["reference"], observed)
            memories[arm] = observed["memory"]
            observed_outputs[arm] = observed
        except Exception as error:  # noqa: BLE001 - retain output-validation failures with the pair
            failures[arm] = {"phase": "output_validation", **error_record(error)}
    cross_arm = None
    if "old" in observed_outputs and "new" in observed_outputs:
        cross_arm = compare(protocol, observed_outputs["old"], observed_outputs["new"])
    return {
        "order": order,
        "duration_ns": durations,
        "failures": failures,
        "comparisons_to_preflight": comparisons,
        "cross_arm_comparison": cross_arm,
        "memory": memories,
        "passed": not failures
        and len(comparisons) == len(order)
        and all(item["passed"] for item in comparisons.values())
        and (cross_arm is None or cross_arm["passed"]),
    }


def block_statistics(pairs):
    old = [item["duration_ns"]["old"] for item in pairs]
    new = [item["duration_ns"]["new"] for item in pairs]
    ratio = [a / b for a, b in zip(old, new, strict=True)]
    q1, q3 = np.quantile(ratio, [0.25, 0.75], method="linear")
    strata = {}
    for first in ("old", "new"):
        selected = [item for item in pairs if item["order"][0] == first]
        strata[first + "_first"] = {
            "pairs": len(selected),
            "median_old_ns": statistics.median(
                item["duration_ns"]["old"] for item in selected
            ),
            "median_new_ns": statistics.median(
                item["duration_ns"]["new"] for item in selected
            ),
            "median_paired_old_over_new": statistics.median(
                item["duration_ns"]["old"] / item["duration_ns"]["new"]
                for item in selected
            ),
        }
    return {
        "median_old_ns": statistics.median(old),
        "median_new_ns": statistics.median(new),
        "paired_old_over_new": ratio,
        "median_paired_old_over_new": statistics.median(ratio),
        "paired_ratio_range": [min(ratio), max(ratio)],
        "paired_ratio_quartiles": [q1, q3],
        "paired_ratio_iqr": q3 - q1,
        "arm_order_strata": strata,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("source commit must be a full published SHA")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    manifest_path = HERE / "paired_performance_frozen_sources.json"
    protocol_path = HERE / "paired_performance_protocol_v1.json"
    result = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "platform": platform.platform(),
            "bytecode_disabled": sys.dont_write_bytecode,
            "thread_environment": {key: os.environ[key] for key in THREAD_KEYS},
            "module_setup_seconds": time.perf_counter() - PROCESS_STARTED,
        },
        "preflights": [],
        "blocks": [],
        "errors": [],
        "passed": False,
        "performance_claim_valid": False,
    }
    write(args.output_dir / "started.json", result)

    def partial():
        temporary = args.output_dir / "summary.partial.json.tmp"
        write(temporary, result)
        temporary.replace(args.output_dir / "summary.partial.json")

    def emit(name, item):
        write(args.output_dir / (name + ".json"), item)
        partial()
        print(
            json.dumps({"record": name, "passed": bool(item.get("passed", False))}),
            flush=True,
        )

    frozen, protocol = None, None
    before, manifest_before = None, None
    try:
        frozen = json.loads(manifest_path.read_text())
        manifest_before = digest(manifest_path)
        before = {name: digest(ROOT / name) for name in frozen["source_sha256"]}
        result["source_hashes_before"] = before
        result["manifest_sha256_before"] = manifest_before
        if before != frozen["source_sha256"]:
            raise ValueError("frozen performance source manifest mismatch")
        protocol = json.loads(protocol_path.read_text())
        result["protocol"] = protocol
        if any(
            before.get(name) != value
            for name, value in protocol["scientific_source_sha256"].items()
        ):
            raise ValueError(
                "scientific source identity differs from published protocol"
            )
        prerequisites = []
        for requirement in protocol["required_qualification_results"]:
            path = ROOT / requirement["path"]
            identity = digest(path)
            observed = json.loads(path.read_text())
            item = {
                "path": requirement["path"],
                "sha256": identity,
                "source_commit": observed.get("source_commit"),
                "passed": identity == requirement["sha256"]
                and observed.get("source_commit") == requirement["source_commit"]
                and observed.get("passed") is True
                and observed.get("source_unchanged") is True,
            }
            prerequisites.append(item)
        result["qualification_results"] = prerequisites
        if not all(item["passed"] for item in prerequisites):
            raise ValueError(
                "required published scientific qualification is missing or changed"
            )
        with threadpool_limits(limits=1):
            result["host_before"] = host_observation()
            if not result["host_before"]["single_thread_verified"]:
                raise ValueError("effective single-thread BLAS could not be verified")
            result["common_grid_cache_before"] = quadrature_grid.cache_info()._asdict()
            if result["common_grid_cache_before"]["currsize"] != 0:
                raise ValueError(
                    "cold common grid requires a fresh process with an empty grid cache"
                )
            started = time.perf_counter_ns()
            grid = quadrature_grid(
                protocol["inputs"]["nodes"], protocol["inputs"]["cutoff"]
            )
            result["cold_common_grid_ns"] = time.perf_counter_ns() - started
            result["common_grid_cache_after"] = quadrature_grid.cache_info()._asdict()
            del grid
            cases = {}
            eligible = set()
            for index, intervals in enumerate(protocol["inputs"]["intervals"]):
                item = {
                    "intervals": intervals,
                    "passed": False,
                    "timing_eligible": False,
                }
                result["preflights"].append(item)
                try:
                    order = ["old", "new"] if index % 2 == 0 else ["new", "old"]
                    case = prepare_case(protocol, intervals, order, item)
                    if item["passed"]:
                        cases[intervals] = case
                        eligible.add(intervals)
                except Exception as error:  # noqa: BLE001 - retain rejected timing points
                    item["failure"] = error_record(error)
                emit(f"preflight_N{intervals}", item)
            wall_budget = protocol["timing"]["wall_budget_seconds"]
            for block_index, specification in enumerate(protocol["timing"]["blocks"]):
                intervals, metric = specification["intervals"], specification["metric"]
                block = {
                    "index": block_index,
                    "intervals": intervals,
                    "metric": metric,
                    "host_before": host_observation(),
                    "warmups": [],
                    "pairs": [],
                    "complete": False,
                    "passed": False,
                    "statistics": None,
                }
                result["blocks"].append(block)
                prefix = f"block_{block_index:02d}_N{intervals}_{metric}"
                if intervals not in eligible:
                    block["skipped_reason"] = (
                        "point ineligible after preflight or output failure"
                    )
                elif time.perf_counter() - PROCESS_STARTED >= wall_budget:
                    block["skipped_reason"] = "wall budget exhausted before block"
                elif not block["host_before"]["single_thread_verified"]:
                    block["skipped_reason"] = "effective thread count changed"
                    eligible.discard(intervals)
                else:
                    case = cases[intervals]
                    for index, arm in enumerate(
                        protocol["setup"]["warmup_order_per_block"]
                    ):
                        item = timed_pair(protocol, case, metric, [arm])
                        block["warmups"].append(item)
                        emit(f"{prefix}_warmup_{index:02d}", item)
                        if not item["passed"]:
                            eligible.discard(intervals)
                            break
                    if intervals in eligible:
                        for index, order in enumerate(specification["pair_orders"]):
                            if time.perf_counter() - PROCESS_STARTED >= wall_budget:
                                block["stop_reason"] = (
                                    "wall budget exhausted between complete pairs"
                                )
                                break
                            item = timed_pair(protocol, case, metric, order)
                            block["pairs"].append(item)
                            emit(f"{prefix}_pair_{index:02d}", item)
                            if not item["passed"]:
                                eligible.discard(intervals)
                                block["stop_reason"] = (
                                    "output or call failure retained without retry"
                                )
                                break
                    block["complete"] = len(block["pairs"]) == len(
                        specification["pair_orders"]
                    )
                    block["passed"] = block["complete"] and all(
                        item["passed"] for item in block["warmups"] + block["pairs"]
                    )
                    if block["passed"]:
                        block["statistics"] = block_statistics(block["pairs"])
                block["host_after"] = host_observation()
                block["passed"] = (
                    block["passed"] and block["host_after"]["single_thread_verified"]
                )
                if not block["passed"]:
                    block["statistics"] = None
                emit(prefix, block)
            result["host_after"] = host_observation()
    except Exception as error:  # noqa: BLE001 - failed setup or unexpected runtime still leaves evidence
        result["errors"].append(error_record(error))
    after, manifest_after = None, None
    integrity_errors = []
    if frozen is not None:
        try:
            after = {name: digest(ROOT / name) for name in frozen["source_sha256"]}
        except Exception as error:  # noqa: BLE001 - missing sources must not erase the summary
            integrity_errors.append(
                {"phase": "source_hashes_after", **error_record(error)}
            )
    try:
        manifest_after = digest(manifest_path)
    except Exception as error:  # noqa: BLE001 - missing manifest must not erase the summary
        integrity_errors.append({"phase": "manifest_after", **error_record(error)})
    if protocol is not None:
        for requirement in protocol["required_qualification_results"]:
            try:
                if digest(ROOT / requirement["path"]) != requirement["sha256"]:
                    raise ValueError(
                        "qualification result changed: " + requirement["path"]
                    )
            except Exception as error:  # noqa: BLE001 - keep qualification identity failures
                integrity_errors.append(
                    {"phase": "qualification_after", **error_record(error)}
                )
    result.update(
        {
            "source_hashes_after": after,
            "source_unchanged": before is not None and before == after,
            "manifest_sha256_after": manifest_after,
            "manifest_unchanged": manifest_before is not None
            and manifest_before == manifest_after,
            "post_run_integrity_errors": integrity_errors,
            "finished_utc": datetime.now(UTC).isoformat(),
            "process_body_seconds": time.perf_counter() - PROCESS_STARTED,
            "interpretation": "Descriptive shared-host paired API costs at checked J/count/VJP quality; different auxiliary diagnostics and tape lifetimes. Named bytes are not peak RSS. No full-network training or cusp performance claim.",
        }
    )
    result["passed"] = bool(
        not result["errors"]
        and not integrity_errors
        and result["source_unchanged"]
        and result["manifest_unchanged"]
        and protocol is not None
        and len(result["preflights"]) == len(protocol["inputs"]["intervals"])
        and all(item["passed"] for item in result["preflights"])
        and len(result["blocks"]) == len(protocol["timing"]["blocks"])
        and all(item["passed"] for item in result["blocks"])
    )
    result["performance_claim_valid"] = result["passed"]
    partial()
    write(args.output_dir / "summary.json", result)
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "blocks": len(result["blocks"]),
                "source_unchanged": result["source_unchanged"],
            }
        ),
        flush=True,
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
