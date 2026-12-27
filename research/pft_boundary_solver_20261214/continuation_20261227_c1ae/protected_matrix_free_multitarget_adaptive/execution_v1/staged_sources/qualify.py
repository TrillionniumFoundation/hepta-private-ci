"""Execute only after review, source freeze and a matching external GO file."""

import time

DRIVER_STARTED = time.perf_counter()
CPU_STARTED = time.process_time()

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import sys


ROOT = Path(__file__).resolve().parent
FROZEN_FILES = ("adapter.py", "solver.py", "audit.py", "qualify.py", "PROTOCOL.json", "ARTIFICIAL_INPUTS.json")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def authorize(manifest_path):
    """No model import, target construction or numerical solve precedes this."""
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    required = protocol["execution_gate"]["required_authorization_value"]
    if manifest.get("authorization") != required:
        raise ValueError("explicit frozen GO authorization is missing")
    commit = manifest.get("source_commit", "")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("GO manifest must identify the frozen source commit")
    if manifest.get("protocol_sha256") != digest(protocol_raw):
        raise ValueError("GO protocol digest does not match")
    expected_files = manifest.get("files", {})
    if set(expected_files) != set(FROZEN_FILES):
        raise ValueError("GO manifest must bind exactly the declared source files")
    actual = {}
    for name in FROZEN_FILES:
        actual[name] = digest((ROOT / name).read_bytes())
        if actual[name] != expected_files[name]:
            raise ValueError("frozen source mismatch: " + name)
    return protocol, manifest, {
        "source_commit": commit,
        "protocol_sha256": digest(protocol_raw),
        "source_files_sha256": actual,
        "authorization_manifest_sha256": digest(manifest_raw),
        "source_binding_scope": "declared commit plus verified exact file bytes",
    }


def plain_case(case):
    model = case["model"]
    return {
        "name": case["name"],
        "z": model.z.tolist(),
        "base_logits": model.base_logits.tolist(),
        "groups": model.groups.tolist(),
        "theta0": case["theta0"].tolist(),
        "witness": case["witness"].tolist(),
        "target": case["target"].tolist(),
        "protected": case["protected"].tolist(),
        "witness_protection_residual": case["witness_protection_residual"],
        "witness_edit_norm": case["witness_edit_norm"],
        "source_fixture_sha256": case["source_fixture_sha256"],
        "artificial_inputs_sha256": case["artificial_inputs_sha256"],
        "model_input_identity": model.identity,
    }


def write_bytes(path, raw):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def encode_json(value):
    def numpy_scalar_default(item):
        # Lazy import keeps the original authorization-before-model-import order.
        import numpy as np

        if isinstance(item, np.generic):
            return item.item()
        raise TypeError(f"Object of type {item.__class__.__name__} is not JSON serializable")

    return (
        json.dumps(
            value, indent=2, sort_keys=True, allow_nan=False,
            default=numpy_scalar_default,
        ) + "\n"
    ).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--runtime-label", choices=("colab", "kaggle", "local"), required=True)
    args = parser.parse_args()
    protocol, manifest, source_identity = authorize(args.authorization_manifest)
    if platform.system() != "Linux":
        raise ValueError("this qualification declares Linux RSS units and runtime profile")
    if args.output_dir.exists():
        raise ValueError("a new output directory is required; old results are never overwritten")
    args.output_dir.mkdir(parents=True)

    # Imports and all subsequent numerical work follow the authorization gate.
    import numpy as np
    from threadpoolctl import threadpool_info, threadpool_limits
    from adapter import Ledger, construct_case, fixed_readout_baseline, load_frozen_input
    from audit import audit_case, guard_checks
    from solver import solve

    ledger = Ledger(protocol["solver"]["maximum_total_oracle_calls"])
    fixture_path = args.fixture or (
        ROOT / protocol["source_binding"]["fixture_default_relative_path"]
    )
    results = []
    fixtures = []
    guards = {"checks": {}}
    error = None
    with threadpool_limits(limits=1, user_api="blas"):
        blas = [
            {key: row.get(key) for key in (
                "user_api", "internal_api", "num_threads", "prefix", "version", "architecture"
            )}
            for row in threadpool_info()
        ]
        active_blas = [row for row in blas if row["user_api"] == "blas"]
        if any(row["num_threads"] != 1 for row in active_blas):
            raise ValueError("BLAS thread setting does not match the declared single-thread profile")
        try:
            frozen_input = load_frozen_input(fixture_path, protocol, ledger)
            source_identity["inherited_fixture_sha256"] = frozen_input[-1]
            for case_spec in protocol["cases"]:
                case = construct_case(case_spec, protocol, frozen_input, ledger)
                fixtures.append(plain_case(case))
                model = case["model"]
                before = ledger.snapshot()
                with ledger.phase(case["name"] + ".nonlinear_solver"):
                    solution = solve(
                        model, case["theta0"], case["target"], case["protected"],
                        protocol["solver"],
                    )
                after_solver = ledger.snapshot()
                case_result = {
                    "name": case["name"],
                    "expected_status": case_spec["expected_status"],
                    "solver": solution,
                    "baseline": None,
                    "audit": None,
                    "cost_snapshots": {
                        "before_solver": before,
                        "after_solver": after_solver,
                    },
                }
                results.append(case_result)
                with ledger.phase(case["name"] + ".fixed_readout_baseline"):
                    baseline = fixed_readout_baseline(
                        model, case["theta0"], case["target"], case["protected"], protocol
                    )
                after_baseline = ledger.snapshot()
                case_result["baseline"] = baseline
                case_result["cost_snapshots"]["after_baseline"] = after_baseline
                with ledger.phase(case["name"] + ".independent_audit"):
                    audit = audit_case(case, solution, baseline, protocol, case_spec)
                after_audit = ledger.snapshot()
                case_result["audit"] = audit
                case_result["cost_snapshots"]["after_independent_audit"] = after_audit
                if case_spec.get("run_fixed_guards", False):
                    with ledger.phase("fixed_invalid_input_guards"):
                        guards = guard_checks(model, case["theta0"], protocol)
        except Exception as failure:
            # Preserve partial scientific evidence and report failure; no retry,
            # alternate target or changed threshold is attempted.
            error = {"type": type(failure).__name__, "message": str(failure)}

    check_values = list(guards["checks"].values())
    for case_result in results:
        if case_result["audit"] is not None:
            check_values.extend(case_result["audit"]["checks"].values())
    completed_count = sum(row["audit"] is not None for row in results)
    completed = completed_count == len(protocol["cases"])
    required_checks = len(check_values)
    passed_checks = sum(bool(value) for value in check_values)
    success = bool(
        error is None and completed and required_checks > 0 and all(check_values)
        and len(guards["checks"]) == 2
    )
    output = {
        "schema": "hepta.pft.protected-matrix-free-multitarget-adaptive-results.v1",
        "source_identity": source_identity,
        "execution": {
            "declared_runtime": args.runtime_label,
            "physical_host_count": 1,
            "scientific_process_count": 1,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.system(),
            "blas": blas,
            "case_order": [row["name"] for row in protocol["cases"]],
            "per_case_order": "witness, nonlinear solver, fixed readout baseline, independent audit",
            "comparison_scope": "single sequential local qualification, not a speed benchmark",
        },
        "cases": results,
        "fixed_guard_checks": guards,
        "started_case_count": len(results),
        "completed_case_count": completed_count,
        "required_check_count": required_checks,
        "passed_check_count": passed_checks,
        "all_required_checks_passed": success,
        "aggregate_is_not_an_additional_check": True,
        "exception": error,
        "cost_ledger_through_scientific_work": ledger.snapshot(),
        "excluded_claims": protocol["excluded_claims"],
        "qualification_scope": "Residual-scaled damping development comparison on the same already-exposed fixed artificial case; no new held-out or independent task evidence and no success is presumed.",
        "representation_capacity_demonstrated": success,
        "acceptance_semantics": "All declared audits, true nonlinear endpoint/protection conditions, and the fixed-U residual lower-bound separation gate must pass. A failed scientific condition is retained without retry.",
    }
    serialization_started = time.perf_counter()
    fixture_bytes = encode_json(fixtures)
    result_bytes = encode_json(output)
    identity_bytes = encode_json(source_identity)
    serialization_seconds = time.perf_counter() - serialization_started
    writing_started = time.perf_counter()
    write_bytes(args.output_dir / "FROZEN_INPUTS.json", fixture_bytes)
    write_bytes(args.output_dir / "RESULTS.json", result_bytes)
    write_bytes(args.output_dir / "SOURCE_HASHES.json", identity_bytes)
    writing_seconds = time.perf_counter() - writing_started
    hash_started = time.perf_counter()
    artifacts = {
        name: {
            "bytes": len(raw),
            "sha256": digest(raw),
        }
        for name, raw in (
            ("FROZEN_INPUTS.json", fixture_bytes),
            ("RESULTS.json", result_bytes),
            ("SOURCE_HASHES.json", identity_bytes),
        )
    }
    hashing_seconds = time.perf_counter() - hash_started
    measurement = {
        "schema": "hepta.pft.protected-matrix-free-multitarget-adaptive-measure.v1",
        "source_identity": source_identity,
        "internal_wall_through_results_write_and_hash_seconds": time.perf_counter() - DRIVER_STARTED,
        "process_cpu_through_results_write_and_hash_seconds": time.process_time() - CPU_STARTED,
        "peak_process_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "results_and_fixture_serialization_seconds": serialization_seconds,
        "results_and_fixture_write_fsync_seconds": writing_seconds,
        "artifact_hashing_seconds": hashing_seconds,
        "artifacts": artifacts,
        "complete_scientific_ledger": ledger.snapshot(),
        "excluded_from_internal_wall": (
            "Interpreter startup before the first timer, source/data staging, "
            "this MEASURE file's own serialization/write and final process exit. "
            "The execution owner must retain an external whole-process receipt."
        ),
    }
    write_bytes(args.output_dir / "MEASURE.json", encode_json(measurement))
    print(json.dumps({
        "all_required_checks_passed": success,
        "completed_case_count": completed_count,
        "required_check_count": required_checks,
        "passed_check_count": passed_checks,
        "source_commit": manifest["source_commit"],
        "exception": error,
    }, sort_keys=True))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
