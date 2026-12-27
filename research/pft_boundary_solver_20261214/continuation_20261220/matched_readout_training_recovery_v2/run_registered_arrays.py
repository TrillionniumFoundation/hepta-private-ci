"""One fresh-process registered array-only worker. Never loads an LLM.

Actual case archives must be prepared only after this source is frozen/published.
Every invocation produces one fixed case/arm/repetition; failures are retained.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

# Set before importing NumPy/Torch in this fresh worker.
for _thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                         "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_thread_variable] = "1"

import numpy as np
from matched_readout import (ARMS, REGISTERED_SETTINGS, array_sha256, solve_arm,
                             process_memory)

SOURCE = Path(__file__).resolve().parent
CASE_LENGTHS = {"case_01": 9, "case_02": 17, "case_03": 33}
NUMERICAL_MODULE_SHA = "f1f7bc7693b62e97785620c01f8846bb74e10a64cc5420e673b4d03290b6c37a"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def durable_json(path: Path, value: object) -> None:
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def committed_bytes(repo: Path, commit: str, relative: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{relative}"],
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def validate_source(source: Path, commit: str) -> dict:
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError("source commit must be a full lowercase 40-character Git SHA")
    freeze_path = source / "SOURCE_FREEZE.json"
    frozen = json.loads(freeze_path.read_text())
    files = frozen.get("files")
    if not isinstance(files, dict):
        raise ValueError("SOURCE_FREEZE.files must map relative source paths to SHA256")
    required = {"matched_readout.py", "run_registered_arrays.py", "run_registered_study.py", "PROTOCOL.json",
                "THEORY_ZH.md", "README_ZH.md", "check_synthetic.py"}
    if not required <= set(files):
        raise ValueError("freeze omits required source/protocol/check files")
    repo = Path(subprocess.run(["git", "-C", str(source), "rev-parse", "--show-toplevel"],
                              check=True, capture_output=True, text=True).stdout.strip()).resolve()
    freeze_relative = str(freeze_path.relative_to(repo))
    if committed_bytes(repo, commit, freeze_relative) != freeze_path.read_bytes():
        raise ValueError("local source freeze differs from registered Git commit")
    for relative, expected in files.items():
        path = (source / relative).resolve()
        repo_relative = str(path.relative_to(repo))
        if sha256_file(path) != expected:
            raise ValueError(f"local frozen source hash mismatch: {relative}")
        if hashlib.sha256(committed_bytes(repo, commit, repo_relative)).hexdigest() != expected:
            raise ValueError(f"source commit hash mismatch: {relative}")
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    if {c["case_id"]: c["target_count_including_eos"] for c in protocol["cases"]} != CASE_LENGTHS:
        raise ValueError("case constants differ from registered protocol")
    plan = protocol["execution_plan"]
    if plan["repetitions"] != 3 or plan["total_registered_worker_runs"] != 27 or len(plan["order_by_repetition"]) != 3:
        raise ValueError("worker count/order differs from registered design")
    if any(len(order) != 3 or set(order) != set(ARMS) for order in plan["order_by_repetition"]):
        raise ValueError("each repetition must contain all three arms exactly once")
    expected_settings = {
        "rank_rtol": protocol["common_problem"]["rank_rtol"],
        "boundary_max_abs": protocol["common_quality_gates"]["boundary_max_abs"],
        "boundary_relative_frobenius": protocol["common_quality_gates"]["boundary_relative_frobenius"],
        "protection_max_abs": protocol["common_quality_gates"]["protection_max_abs"],
        "update_relative_difference": protocol["common_quality_gates"]["update_relative_difference_from_svd"],
        "energy_relative_difference": protocol["common_quality_gates"]["energy_relative_difference_from_svd"],
        "objective_gap_relative_to_initial": protocol["common_quality_gates"]["objective_gap_relative_to_max_one_initial_objective"],
        "lbfgs_lr": protocol["optimizer"]["lr"],
        "lbfgs_max_iter": protocol["optimizer"]["max_iter"],
        "lbfgs_max_eval": protocol["optimizer"]["max_eval_and_hard_closure_budget"],
        "lbfgs_history_size": protocol["optimizer"]["history_size"],
        "lbfgs_tolerance_grad": protocol["optimizer"]["tolerance_grad"],
        "lbfgs_tolerance_change": protocol["optimizer"]["tolerance_change"],
        "lbfgs_line_search": protocol["optimizer"]["line_search_fn"],
    }
    if asdict(REGISTERED_SETTINGS) != expected_settings:
        raise ValueError("source settings differ from registered protocol")
    if np.__version__ != protocol["optimizer"]["numpy_version"]:
        raise ValueError("NumPy version differs from registration")
    torch_spec = importlib.util.find_spec("torch")
    if torch_spec is None or torch_spec.origin is None:
        raise ValueError("registered Torch package is unavailable")
    if importlib.metadata.version("torch") != protocol["optimizer"]["torch_version"]:
        raise ValueError("Torch package version differs from registration")
    optimizer_source = Path(torch_spec.origin).resolve().parent / "optim" / "lbfgs.py"
    if sha256_file(optimizer_source) != protocol["optimizer"]["torch_lbfgs_source_sha256"]:
        raise ValueError("Torch L-BFGS source differs from registration")
    return {"source_commit": commit, "freeze_sha256": sha256_file(freeze_path),
            "protocol": protocol, "source_files": files,
            "publication": "Root must publish before execution; this worker verifies local committed bytes, not remote reachability."}


def validate_manifest(path: Path, expected_sha: str, registration: dict) -> dict:
    if sha256_file(path) != expected_sha:
        raise ValueError("input manifest SHA mismatch")
    manifest = json.loads(path.read_text())
    if manifest.get("schema") != "pft.matched-readout-inputs.v1":
        raise ValueError("input manifest schema mismatch")
    if manifest.get("registration_commit") != registration["source_commit"]:
        raise ValueError("input manifest refers to another source registration")
    if manifest.get("source_freeze_sha256") != registration["freeze_sha256"]:
        raise ValueError("input manifest refers to another source freeze")
    if manifest.get("rho") != 0.95 or manifest.get("probability_boundary_module_sha256") != NUMERICAL_MODULE_SHA:
        raise ValueError("input probability objective differs from registration")
    for key in ("parent_state_digest", "upstream_probability_input_sha256"):
        value = manifest.get(key)
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError(f"missing/invalid common provenance digest: {key}")
    cases = manifest.get("cases")
    if not isinstance(cases, dict) or set(cases) != set(CASE_LENGTHS):
        raise ValueError("manifest must contain exactly case_01/case_02/case_03")
    for case_id, count in CASE_LENGTHS.items():
        case = cases[case_id]
        if case.get("target_count_including_eos") != count:
            raise ValueError("case length differs from registration")
        if set(case.get("arrays_sha256", {})) != {"H", "P", "R", "targets", "writable"}:
            raise ValueError("manifest must bind all five arrays")
    if len({case["arrays_sha256"]["P"] for case in cases.values()}) != 1:
        raise ValueError("all cases must share exactly the same protected rows")
    return manifest


def read_case(manifest_path: Path, manifest: dict, case_id: str) -> tuple[dict, dict]:
    case = manifest["cases"][case_id]
    archive = (manifest_path.parent / case["archive"]).resolve()
    if sha256_file(archive) != case["archive_sha256"]:
        raise ValueError("actual case archive SHA mismatch")
    with np.load(archive, allow_pickle=False) as data:
        arrays = {name: np.array(data[name], copy=True) for name in ("H", "P", "R", "targets", "writable")}
    for name, value in arrays.items():
        if array_sha256(value) != case["arrays_sha256"][name]:
            raise ValueError(f"actual array hash mismatch: {name}")
    n = CASE_LENGTHS[case_id]
    H, P, R, targets, writable = (arrays[name] for name in ("H", "P", "R", "targets", "writable"))
    if H.dtype != np.float64 or P.dtype != np.float64 or R.dtype != np.float64:
        raise ValueError("registered H/P/R must be float64 before either optimizer")
    if targets.dtype != np.int64 or writable.dtype != np.int64:
        raise ValueError("registered targets/writable must be int64")
    if H.shape != (n, 128) or P.shape != (16, 128) or targets.shape != (n,):
        raise ValueError("actual case shape differs from registration")
    if writable.ndim != 1 or not np.array_equal(writable, np.unique(targets)):
        raise ValueError("writable IDs must be exactly sorted unique target IDs")
    if int(targets[-1]) != 0 or (targets < 0).any() or (targets >= 50304).any():
        raise ValueError("target IDs/EOS differ from registered model vocabulary")
    if R.shape != (n, len(writable)) or not all(np.isfinite(a).all() for a in (H, P, R)):
        raise ValueError("invalid probability boundary shape/finite values")
    return arrays, {"archive": str(archive), "archive_sha256": case["archive_sha256"],
                    "arrays_sha256": case["arrays_sha256"],
                    "parent_state_digest": manifest["parent_state_digest"],
                    "upstream_probability_input_sha256": manifest["upstream_probability_input_sha256"],
                    "boundary_derivation": "Frozen upstream probability provenance, not re-derived from an LLM by this worker."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--input-manifest", type=Path)
    parser.add_argument("--input-manifest-sha256")
    parser.add_argument("--case", choices=list(CASE_LENGTHS))
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--repetition", type=int, choices=range(3))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    registration = validate_source(SOURCE, args.source_commit)
    if args.check_only:
        print(json.dumps({"source_check_passed": True, "input_arrays_read": 0,
                          "torch_imported": "torch" in sys.modules,
                          "actual_model_calls": 0, "freeze_sha256": registration["freeze_sha256"]}))
        return
    if any(value is None for value in (args.input_manifest, args.input_manifest_sha256,
                                       args.case, args.arm, args.repetition, args.output)):
        parser.error("execution requires input manifest/hash, case, arm, repetition and output")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    report = {"schema": "pft.matched-readout-worker.v1", "complete": False,
              "scientific_success": False, "source_commit": args.source_commit,
              "source_freeze_sha256": registration["freeze_sha256"],
              "case_id": args.case, "arm": args.arm, "repetition": args.repetition,
              "input_manifest_sha256": args.input_manifest_sha256,
              "actual_model_calls": 0, "input_arrays_read": 0,
              "failure": None, "integrity_errors": []}
    U = None
    failed_exception = None
    try:
        manifest = validate_manifest(args.input_manifest, args.input_manifest_sha256, registration)
        arrays, identity = read_case(args.input_manifest, manifest, args.case)
        report["input_arrays_read"] = 5
        report["inputs"] = identity
        U, arm_report = solve_arm(arrays["H"], arrays["P"], arrays["R"], args.arm)
        if args.arm != "svd":
            expected = registration["protocol"]["optimizer"]
            if arm_report["backend"]["torch_version"] != expected["torch_version"]:
                raise ValueError("Torch version differs from registration")
            if arm_report["backend"]["lbfgs_source_sha256"] != expected["torch_lbfgs_source_sha256"]:
                raise ValueError("Torch L-BFGS source differs from registration")
        report["result"] = arm_report
        if U is not None:
            candidate_path = output / "CANDIDATE.npz"
            with candidate_path.open("wb") as f:
                np.savez(f, update=U, writable=arrays["writable"])
                f.flush()
                os.fsync(f.fileno())
            report["candidate_sha256"] = sha256_file(candidate_path)
        report["complete"] = True
        report["scientific_success"] = bool(arm_report["quality"]["same_boundary_and_minimum_norm_quality"])
    except BaseException as exc:
        failed_exception = exc
        report["failure"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()
        report["complete"] = False
        report["scientific_success"] = False
    finally:
        checks = [
            ("source_after", lambda: validate_source(SOURCE, args.source_commit)),
            ("manifest_after", lambda: validate_manifest(args.input_manifest, args.input_manifest_sha256, registration)),
        ]
        if "inputs" in report:
            checks.append(("archive_after", lambda: sha256_file(Path(report["inputs"]["archive"])) == report["inputs"]["archive_sha256"]))
        if "candidate_sha256" in report:
            checks.append(("candidate_after", lambda: sha256_file(output / "CANDIDATE.npz") == report["candidate_sha256"]))
        for label, check in checks:
            try:
                result = check()
                if result is False:
                    raise ValueError("identity changed")
            except BaseException as exc:
                report["integrity_errors"].append(f"{label}: {type(exc).__name__}: {exc}")
        if report["integrity_errors"]:
            report["complete"] = False
            report["scientific_success"] = False
        report["worker_elapsed_after_source_preflight"] = {
            "wall_seconds": time.perf_counter() - started_wall,
            "cpu_seconds": time.process_time() - started_cpu,
        }
        try:
            report["memory_at_end"] = process_memory()
        except BaseException as exc:
            report["integrity_errors"].append(f"required_memory_record: {type(exc).__name__}: {exc}")
            report["complete"] = False
            report["scientific_success"] = False
        durable_json(output / "RESULTS.json", report)
    if failed_exception is not None:
        raise failed_exception
    if report["integrity_errors"]:
        raise RuntimeError("worker integrity checks failed; see RESULTS.json")
    if not report["scientific_success"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
