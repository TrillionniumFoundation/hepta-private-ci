"""Predeclared, independent Newton confirmation profile; no dataset is opened on import."""
import hashlib
import importlib
import json
import math
import os
import pathlib
import sys
import time

import numpy as np

PROFILE = "pft.pythia14m.natural-readout.newton-confirmation.v1"
ORIGINAL_PROFILE = "pft.pythia14m.natural-readout.v1"
ORIGINAL_PROTOCOL = "83c79896d3411dfa47125d8ae3e2651ee86d9c48"
ORIGINAL_SELECTION = "b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8"
ORIGINAL_AUDIT = "c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007"
ORIGINAL_FREEZE = "ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91"
INPUT_MANIFEST = "793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74"
NEWTON_PROFILE = "pft.pythia14m.natural-readout.newton-training-supplement.v1"
NEWTON_FREEZE = "36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba"
NEWTON_TRAINING = "72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774"
NEWTON_QUALIFICATION = "2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21"
NEWTON_AUDIT = "d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3"
EXECUTABLES = {"confirmation_common.py", "confirm_newton_calibration.py",
               "evaluate_newton_confirmation.py"}
GRID = tuple((r, b) for r in (1e-6, 1e-3, .1) for b in (1, 16, 256))
FIT_TOKEN_VISITS = 376832
ORIGINAL_SCIENTIFIC_TOKEN_MAXIMUM = 925952
ARM_TOKEN_MAXIMUM = 137280
ADDITIONAL_TOKEN_MAXIMUM = 274560
CUMULATIVE_TOKEN_MAXIMUM = 1200512
PARENT_REPEAT_ATOL = 1e-6
SCOPE = ("The same frozen Pythia-14M backbone and original training features; "
         "128 hidden coordinates, 846 writable output rows, full 50304-token CE "
         "with an exact frozen-complement log-sum-exp. Cached readout optimization "
         "is not full-model training, unrestricted parameter recovery, or decentralized speed.")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def json_new(path, value):
    with open(path, "x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    directory = os.open(str(pathlib.Path(path).parent), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def strict_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=pairs, parse_constant=nonfinite)


def pinned_json(path, expected):
    if not isinstance(expected, str) or len(expected) != 64 or sha(path) != expected:
        raise ValueError("JSON SHA mismatch: " + str(path))
    return strict_json(path)


def remember(pins, path, expected):
    path = pathlib.Path(path).resolve()
    if sha(path) != expected:
        raise ValueError("immutable dependency SHA mismatch: " + str(path))
    pins[str(path)] = expected
    return path


def check_pins(pins):
    for path, expected in pins.items():
        if sha(path) != expected:
            raise ValueError("immutable dependency changed: " + path)


def source_check(path, expected, pins):
    manifest = pinned_json(path, expected)
    if manifest.get("profile") != PROFILE or set(manifest.get("files", {})) != EXECUTABLES:
        raise ValueError("confirmation source profile/list mismatch")
    if manifest.get("original_selection_sha256") != ORIGINAL_SELECTION:
        raise ValueError("confirmation source ancestor mismatch")
    if manifest.get("newton_training_sha256") != NEWTON_TRAINING:
        raise ValueError("confirmation source training pin mismatch")
    root = pathlib.Path(__file__).resolve().parent
    remember(pins, path, expected)
    for group in ("files", "documents"):
        for name, pin in manifest.get(group, {}).items():
            if pathlib.Path(name).name != name:
                raise ValueError("source basename required")
            source = remember(pins, root / name, pin["sha256"])
            if source.stat().st_size != pin["bytes"]:
                raise ValueError("source byte count mismatch")
    return manifest


def grid_index(records, method=None):
    indexed = {}
    for record in records:
        rho, beta = record.get("rho"), record.get("beta")
        if type(rho) not in (float, int) or type(beta) is not int or (rho, beta) not in GRID:
            raise ValueError("noncanonical hyperparameter")
        key = (rho, beta)
        prefix = method if method is not None else "N"
        if record.get("id") != prefix + "_rho" + format(rho, ".0e") + "_beta" + str(beta):
            raise ValueError("candidate ID does not bind its hyperparameter")
        if method is not None and record.get("method") != method:
            raise ValueError("candidate method differs")
        if key in indexed:
            raise ValueError("duplicate hyperparameter")
        indexed[key] = record
    if set(indexed) != set(GRID):
        raise ValueError("all nine unique grid candidates are required")
    return indexed


def named_artifact(root, artifact, pins):
    name = artifact["file"]
    if pathlib.Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("artifact must be a basename")
    return remember(pins, pathlib.Path(root) / name, artifact["sha256"])


def validate_report_files(root, records, pins, require_artifact=False):
    for record in records:
        path = remember(pins, pathlib.Path(root) / (record["id"] + ".json"), record["report_sha256"])
        raw = strict_json(path)
        embedded = {key: value for key, value in record.items() if key != "report_sha256"}
        if raw != embedded:
            raise ValueError("candidate report differs from sealed record")
        if "artifact" in record:
            named_artifact(root, record["artifact"], pins)
        elif require_artifact or record.get("converged") or record.get("eligible"):
            raise ValueError("successful candidate has no frozen artifact")


def installed_postcheck_budget(training_record, independent_audit_evaluations=0):
    """Reserve exactly the already-budgeted installed CE attempt, including failure."""
    count = training_record.get("all_actual_oracle_calls_so_far")
    post = training_record.get("original_objective_postchecks_consumed")
    reserve = training_record.get("remaining_reserved_installed_objective_postchecks")
    core = training_record.get("fit", {}).get("core_oracle_calls")
    if any(type(x) is not int or x < 0 for x in (count, post, core)):
        raise ValueError("unknown/invalid oracle work cannot be reported as zero")
    if reserve != 1 or post != 1 or count != core + post:
        raise ValueError("training/installed reserved oracle ledger mismatch")
    if type(independent_audit_evaluations) is not int or independent_audit_evaluations < 0:
        raise ValueError("invalid additional independent audit work")
    if count + independent_audit_evaluations + 1 > 10000:
        raise ValueError("installed CE attempt would exceed the original candidate budget")
    return count + independent_audit_evaluations + 1


def validate_qualification(receipt, original_sources):
    if (receipt.get("schema") != "pft.newton-reference.qualified-with-frozen-v5.v1"
        or receipt.get("tests_run") != 16 or receipt.get("successful") is not True
        or receipt.get("sources_unchanged") is not True
        or any(receipt.get(k) != 0 for k in ("failures", "errors", "skipped"))
        or receipt.get("supplement_manifest_sha256") != NEWTON_FREEZE
        or receipt.get("original_sources") != original_sources
        or receipt.get("before") != receipt.get("after")
        or receipt.get("calibration_or_test_loaded") is not False):
        raise ValueError("actual target-environment 16-test qualification is not valid")


def original_context(args):
    """Check provenance and metadata only; do not load any train/calibration/test split."""
    pins = {}
    manifest = source_check(args.confirmation_manifest, args.confirmation_manifest_sha256, pins)
    if args.original_selection_sha256 != ORIGINAL_SELECTION:
        raise ValueError("this supplement is bound to the actual original selection")
    original_path = remember(pins, args.original_selection, ORIGINAL_SELECTION)
    original = strict_json(original_path)
    if (original.get("profile") != ORIGINAL_PROFILE or original.get("protocol_blob") != ORIGINAL_PROTOCOL
        or original.get("input_manifest_sha256") != INPUT_MANIFEST
        or original.get("no_final_test_loaded") is not True
        or original.get("created_before_any_final_test_acquisition") is not True):
        raise ValueError("original selection profile/input/stage mismatch")
    if args.original_audit_sha256 != ORIGINAL_AUDIT:
        raise ValueError("actual independent original selection audit is required")
    audit_path = remember(pins, args.original_audit, ORIGINAL_AUDIT)
    audit = strict_json(audit_path)
    if (audit.get("passed") is not True or audit.get("selection_sha256") != ORIGINAL_SELECTION
        or audit.get("final_test_split_loaded") is not False):
        raise ValueError("independent original selection audit did not pass")
    frozen_path = remember(pins, args.original_source_freeze, ORIGINAL_FREEZE)
    frozen = strict_json(frozen_path)
    worker = pathlib.Path(args.worker_source).resolve()
    for name, pin in frozen["files"].items():
        remember(pins, worker / name, pin["sha256"])
    sys.path.insert(0, str(worker))
    modules = {name: importlib.import_module(name) for name in
               ("natural_runtime", "natural_objectives", "natural_fit", "natural_evaluate")}
    if any(pathlib.Path(m.__file__).resolve().parent != worker for m in modules.values()):
        raise ValueError("worker module imported from the wrong directory")
    runtime = modules["natural_runtime"]
    sources = runtime.verify_sources(frozen_path)
    if sources != original["sources"]:
        raise ValueError("original source/environment identity changed")
    inputs = runtime.input_manifest(args.inputs, INPUT_MANIFEST)
    remember(pins, pathlib.Path(args.inputs) / "INPUT_MANIFEST.json", INPUT_MANIFEST)
    classes = np.asarray(original["classes"])
    if classes.dtype.kind not in "iu" or classes.shape != (846,) or not np.array_equal(classes, np.unique(classes)):
        raise ValueError("frozen 846-row writable class union differs")
    original_d = grid_index([r for r in original["records"] if r["method"] == "D"], "D")
    return {"pins": pins, "manifest": manifest, "original": original, "original_path": original_path,
            "original_root": original_path.parent, "audit_sha256": args.original_audit_sha256,
            "modules": modules, "runtime": runtime, "sources": sources, "inputs": inputs,
            "classes": classes.astype(np.int64), "original_d": original_d}


def training_context(args, context):
    pins = context["pins"]
    freeze_path = remember(pins, args.newton_source_freeze, NEWTON_FREEZE)
    freeze = strict_json(freeze_path)
    if freeze.get("profile") != NEWTON_PROFILE or freeze.get("original_v5_source_freeze_sha256") != ORIGINAL_FREEZE:
        raise ValueError("Newton training source lineage mismatch")
    root = pathlib.Path(args.newton_source).resolve()
    for group in ("files", "qualification_files"):
        for name, pin in freeze[group].items():
            remember(pins, root / name, pin["sha256"])
    remember(pins, root / "NEWTON_TRAINING_PROTOCOL.zh-CN.md", freeze["protocol"]["sha256"])
    if args.newton_qualification_sha256 != NEWTON_QUALIFICATION:
        raise ValueError("actual target-environment qualification is required")
    qualification_path = remember(pins, args.newton_qualification, NEWTON_QUALIFICATION)
    qualification = strict_json(qualification_path)
    validate_qualification(qualification, context["sources"])
    expected_qualification_sources = {n: p["sha256"] for g in ("files", "qualification_files")
                                      for n, p in freeze[g].items()}
    if qualification["before"] != expected_qualification_sources:
        raise ValueError("qualification was run against different Newton source bytes")
    if args.newton_training_sha256 != NEWTON_TRAINING:
        raise ValueError("confirmation requires the actual independently collected training seal")
    path = remember(pins, args.newton_training, NEWTON_TRAINING)
    training = strict_json(path)
    exact = {"profile": NEWTON_PROFILE, "supplement_source_manifest_sha256": NEWTON_FREEZE,
             "original_source_freeze_sha256": ORIGINAL_FREEZE,
             "original_selection_sha256": ORIGINAL_SELECTION,
             "original_selection_audit_sha256": context["audit_sha256"],
             "input_manifest_sha256": INPUT_MANIFEST, "final_test_loaded": False,
             "calibration_selection_performed": False, "candidates_physically_installed": False,
             "calibration_tensor_cache_loaded": False, "training_cache_reused": True,
             "new_model_forwards": 0}
    if any(training.get(k) != v for k, v in exact.items()):
        raise ValueError("training seal lineage or stage mismatch")
    if training["training_observations_sha256"] != context["original"]["training_observations_sha256"]:
        raise ValueError("Newton did not use the frozen original training cache")
    index = grid_index(training["records"])
    validate_report_files(path.parent, training["records"], pins)
    if any(type(r.get("converged")) is not bool for r in index.values()):
        raise ValueError("missing candidate convergence outcome")
    if training.get("all_nine_supplementary_newton_converged") != all(r["converged"] for r in index.values()):
        raise ValueError("training convergence summary disagrees with its nine records")
    if args.newton_training_audit_sha256 != NEWTON_AUDIT:
        raise ValueError("actual independent Newton training audit is required")
    audit_path = remember(pins, args.newton_training_audit, NEWTON_AUDIT)
    audit = strict_json(audit_path)
    if (audit.get("passed") is not True or audit.get("training_seal_sha256") != NEWTON_TRAINING
        or audit.get("candidate_count") != 9 or audit.get("candidate_audit_evaluations") != 9
        or audit.get("shared_zero_update_audit_evaluations") != 1
        or any(audit.get(k) is not False for k in ("model_loaded", "final_test_loaded", "calibration_tensor_loaded"))
        or audit.get("new_model_forwards") != 0):
        raise ValueError("independent Newton audit lineage/stage/count differs")
    checks = {r["id"]: r for r in audit["candidate_checks"]}
    if len(checks) != 9 or set(checks) != {r["id"] for r in training["records"]}:
        raise ValueError("independent audit is not a unique complete nine-candidate audit")
    for record in training["records"]:
        check = checks[record["id"]]
        if (check["report_sha256"] != record["report_sha256"]
            or check["npz_sha256"] != record["artifact"]["sha256"]
            or check["same_original_1e_7_gate_passed"] is not True
            or check["additional_independent_audit_evaluations"] != 1
            or check["fit_mixed_calls"] != record["all_actual_oracle_calls_so_far"]
            or check["fit_plus_audit_plus_reserved_calls"] != installed_postcheck_budget(record, 1)):
            raise ValueError("independent candidate audit/actual work ledger differs")
    context.update({"training": training, "training_root": path.parent,
                    "training_path": path, "newton_records": index,
                    "qualification_sha256": args.newton_qualification_sha256, "qualification": qualification,
                    "training_audit": audit, "training_audit_checks": checks})
    return context


def choose(records):
    candidates = [r for r in records if r.get("eligible") is True]
    candidates.sort(key=lambda r: (r["calibration"]["adaptation"]["nll"],
                                    r["installation"]["installed_delta_frobenius"],
                                    -r["rho"], -r["beta"]))
    return candidates[0]["id"] if candidates else "parent"


def cross_bounds(d_records, n_records):
    result = []
    for rho, beta in GRID:
        for mode in ("ideal", "installed"):
            row = {"rho": rho, "beta": beta, "mode": mode, "available": False,
                   "cross_bounds_pass": False, "not_interval_certificate": True}
            d = d_records[(rho, beta)].get(mode + "_diagnostics")
            n = n_records[(rho, beta)].get(mode + "_diagnostics")
            if d and n:
                values = (d["JD"], n["JD"], d["JB"], n["JB"],
                          d["D_suboptimality_bound"], n["B_suboptimality_bound"])
                if all(type(x) in (float, int) and math.isfinite(x) for x in values):
                    jd_d, jd_n, jb_d, jb_n, bound_d, bound_n = values
                    tolerance = 1e-10 * max(1., abs(jd_d), abs(jd_n), abs(jb_d), abs(jb_n))
                    gap_d, gap_n = jd_d - jd_n - bound_d, jb_n - jb_d - bound_n
                    row.update({"available": True, "JD_D": jd_d, "JD_N": jd_n,
                                "JB_D": jb_d, "JB_N": jb_n, "D_bound": bound_d, "N_bound": bound_n,
                                "D_cross_bound_residual": gap_d, "N_cross_bound_residual": gap_n,
                                "floating_comparison_tolerance": tolerance,
                                "cross_bounds_pass": bool(bound_d >= 0 and bound_n >= 0
                                                         and gap_d <= tolerance and gap_n <= tolerance)})
            result.append(row)
    return result


def retained(result):
    protection = result["protection"]
    return bool(protection["nll_increase"] <= .01
                and protection["mean_kl_parent_to_candidate"] <= .01
                and protection["top1_changes"] <= 1)


def begin_then_load(out, name, start_record, loader):
    """The create-only stage marker is durably closed before loader is invoked."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=False)
    json_new(out / name, start_record)
    return loader()


def attempted_observer(runtime, model):
    """Reuse the original batch kernel; separately retain work attempted before failure."""
    class ObservedAttempts(runtime.Observer):
        def __init__(self, model):
            super().__init__(model)
            self.attempts = {}

        def batches(self, contexts, stage, batch_size=16):
            contexts = np.asarray(contexts, dtype=np.int64)
            if contexts.ndim != 2 or batch_size < 1:
                raise ValueError("invalid batch request")
            for start in range(0, len(contexts), batch_size):
                chunk = contexts[start:start + batch_size]
                entry = self.attempts.setdefault(stage, {"batches": 0, "prompts": 0,
                                                         "input_token_visits": 0, "seconds": 0.})
                entry["batches"] += 1
                entry["prompts"] += len(chunk)
                entry["input_token_visits"] += int(chunk.size)
                tick = time.perf_counter()
                try:
                    for _, h, z in super().batches(chunk, stage, batch_size=batch_size):
                        yield start, h, z
                finally:
                    entry["seconds"] += time.perf_counter() - tick
    return ObservedAttempts(model)


def counted_readout(runtime, model, hidden, stage, attempts):
    chunks = []
    seconds = 0.
    for start in range(0, len(hidden), 16):
        chunk = hidden[start:start + 16]
        entry = attempts.setdefault(stage, {"attempted_batches": 0, "attempted_rows": 0,
                                            "completed_batches": 0, "completed_rows": 0,
                                            "attempted_seconds": 0.})
        entry["attempted_batches"] += 1
        entry["attempted_rows"] += len(chunk)
        tick = time.perf_counter()
        try:
            logits, elapsed = runtime.readout(model, chunk)
        finally:
            entry["attempted_seconds"] += time.perf_counter() - tick
        entry["completed_batches"] += 1
        entry["completed_rows"] += len(chunk)
        seconds += elapsed
        chunks.append(logits)
    return np.concatenate(chunks), seconds


def add_base_arguments(parser):
    for name in ("original-selection", "original-selection-sha256", "original-audit",
                 "original-audit-sha256", "original-source-freeze", "worker-source",
                 "confirmation-manifest", "confirmation-manifest-sha256",
                 "model", "config", "inputs", "out"):
        parser.add_argument("--" + name, required=True)
