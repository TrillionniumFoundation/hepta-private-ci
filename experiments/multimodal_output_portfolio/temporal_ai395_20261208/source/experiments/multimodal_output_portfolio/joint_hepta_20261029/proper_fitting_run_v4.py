"""Source-bound qualification and full, unselected generator-fitting runs."""

import argparse
import contextlib
import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import ssl
import sys
import time
import traceback
import unittest
import urllib.request

import numpy as np
import PIL
import torch

from .contract import digest
from .model import tensor_digest
from .proper_fitting_evaluate_v4 import evaluate_case
from .proper_fitting_plan_v4 import (
    ANCESTORS, ANCESTOR_MANIFEST_SHA256, ARMS, CHECKPOINT_UPDATES, DEV_SOURCES,
    SUBSETS, UPDATES, all_runs, identity, protocol, run_id, training_cases,
)
from .proper_fitting_worker_v4 import (
    checkpoint, configure, initial_history, optimizer_for, restore, sha,
    train_update, validate_model, write_json,
)
from .proper_fitting_study_v4 import INITIAL_OWNER_ARM, evaluate_model
from .sampled_branch_worker_v3 import load_sampled_ancestor, verify_source


SCHEMA = "hepta.conditional-law-fitting-run.v4"
QUALIFIED_SCHEMA = SCHEMA + ".qualified"
PUBLIC_COMMIT = "7db3b8347080326ded0cba037fc770df76c94a6a"
TEST_MODULES = ("test_conditional_mechanism_v4", "test_joint_kernel_v4",
    "test_kernel_score_torch_v4", "test_kernel_control_variate_v4", "test_proper_fitting_plan_v4",
    "test_proper_fitting_worker_v4", "test_proper_fitting_evaluate_v4", "test_proper_fitting_study_v4")
EXPECTED_TESTS = 37
EXPECTED_QUALIFICATION_MEDIA = 1048


def environment():
    return {"python": platform.python_version(), "torch": str(torch.__version__),
        "numpy": np.__version__, "pillow": PIL.__version__, "platform": platform.platform(),
        "device": "cpu", "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled()}


def load_inputs(directory):
    directory = Path(directory)
    manifest_path = directory / "CHECKPOINTS.json"
    if sha(manifest_path) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("Original complete four-ancestor manifest changed")
    manifest = json.loads(manifest_path.read_bytes())
    entries = {entry["label"]: entry for entry in manifest["checkpoints"]}
    if {name: entry["file_sha256"] for name, entry in entries.items()} != dict(ANCESTORS):
        raise ValueError("Original ancestor population changed")
    sources = json.loads((directory / "PUBLIC_SOURCES.json").read_bytes())
    if sources["original_manifest_sha256"] != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("Public download table is not bound to the original manifest")
    lookup = {entry["label"]: entry for entry in sources["checkpoints"]}
    if set(lookup) != set(entries):
        raise ValueError("Public download population changed")
    for label, original in entries.items():
        entry = lookup[label]
        if any(entry[key] != original[key] for key in ("path", "file_sha256", "model_sha256", "original_commit", "original_path")):
            raise ValueError("Public source differs from the original ancestor binding")
    return entries, sources


def download_ancestors(input_directory, destination, labels):
    """Default-verified HTTPS, one fixed URL per pinned object; no fallback."""
    entries, sources = load_inputs(input_directory)
    root = Path(destination); root.mkdir(parents=True, exist_ok=False)
    pins = {entry["label"]: entry for entry in sources["checkpoints"]}
    if len(labels) != len(set(labels)) or not set(labels).issubset(entries):
        raise ValueError("Ancestor download selection is outside the original population")
    results = []
    for label in labels:
        entry = pins[label]; original = entries[label]
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts or entry["original_commit"] != PUBLIC_COMMIT:
            raise ValueError("Invalid ancestor source path/revision")
        expected_url = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + PUBLIC_COMMIT + "/" + entry["original_path"]
        if entry["url"] != expected_url or entry["compressed_sidecar_url"] != expected_url + ".manifest.json.gz":
            raise ValueError("Only the exact original public revision is accepted")
        path = root / relative; path.parent.mkdir(parents=True, exist_ok=True)
        fetched = []
        for url, limit, target, expected_pin in (
                (entry["url"], sources["bounds"]["per_model_bytes"], path, entry["file_sha256"]),
                (entry["compressed_sidecar_url"], sources["bounds"]["compressed_sidecar_bytes"],
                 Path(str(path) + ".manifest.json.gz"), entry["compressed_sidecar_sha256"])):
            request = urllib.request.Request(url, headers={"User-Agent": "HeptaConditionalFitting/closure-v4"})
            with urllib.request.urlopen(request, timeout=45, context=ssl.create_default_context()) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("An insecure download redirect is forbidden")
                value = response.read(limit + 1)
            with target.open("xb") as stream:
                stream.write(value)
            if len(value) > limit or hashlib.sha256(value).hexdigest() != expected_pin:
                raise ValueError("Ancestor download size or exact bytes changed")
            fetched.append(value)
        if len(fetched[0]) != entry["bytes"]:
            raise ValueError("Ancestor declared byte length changed")
        with gzip.GzipFile(fileobj=io.BytesIO(fetched[1])) as stream:
            sidecar_bytes = stream.read(sources["bounds"]["decompressed_sidecar_bytes"] + 1)
        if len(sidecar_bytes) > sources["bounds"]["decompressed_sidecar_bytes"]:
            raise ValueError("Decompressed ancestor sidecar exceeds its bound")
        sidecar = json.loads(sidecar_bytes)
        if sidecar.get("file_sha256") != original["file_sha256"] or sidecar.get("model_sha256") != original["model_sha256"]:
            raise ValueError("Ancestor sidecar model/file identity differs")
        results.append({"label": label, "url": expected_url, "bytes": len(fetched[0]),
            "file_sha256": sha(path), "sidecar_sha256": hashlib.sha256(fetched[1]).hexdigest(),
            "TLS_verification": True, "fixed_revision": PUBLIC_COMMIT, "model_semantic_load_still_required": True})
        write_json(root / (label + ".DOWNLOAD.json"), results[-1])
    write_json(root / "DOWNLOADS.json", {"results": results, "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256})
    return entries


def bindings_for(source_sha, protocol_sha, ancestor, arm):
    return {"source_manifest_sha256": source_sha, "protocol_sha256": protocol_sha,
        "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256, "ancestor": ancestor,
        "ancestor_file_sha256": dict(ANCESTORS)[ancestor], "arm": arm, "run_id": run_id(ancestor, arm)}


def save_failed_state(root, model, optimizer, history, error, *, attempted_update, completed_receipts):
    """Failure snapshots are retained for analysis, never normal restore gates."""
    snapshot = {"model": model.state_dict(), "buffers": {n: b.detach().clone() for n, b in model.named_buffers()},
        "optimizer": optimizer.state_dict(), "history": copy.deepcopy(history), "config": model.config,
        "attempted_update": attempted_update, "normal_resume_admitted": False}
    path = root / "FAILED_STATE.pt"
    with path.open("xb") as stream:
        torch.save(snapshot, stream)
    partial = root / f"UPDATE-{attempted_update:03d}"
    completed_cases = sorted(p.name for p in partial.glob("CASE-*.json")) if partial.exists() else []
    failure = {"schema": SCHEMA + ".failed", "exception_type": type(error).__name__,
        "message": str(error), "traceback": traceback.format_exc(), "attempted_update": attempted_update,
        "completed_update_receipts": completed_receipts, "current_history_updates": history["completed_updates"],
        "partial_case_receipts": completed_cases, "unreceipted_case_positions": [i for i in range(15) if f"CASE-{i:02d}.json" not in completed_cases],
        "failure_may_be_after_optimizer_step_or_history_commit": True,
        "failed_state_file_sha256": sha(path), "failed_state_tensor_sha256": tensor_digest(snapshot),
        "failed_state_bytes": path.stat().st_size, "normal_resume_admitted": False,
        "complete_attempt_retained_no_drop_resample_or_automatic_retry": True}
    write_json(root / "FAILED.json", failure)
    return failure


def qualify(source_manifest, source_sha, input_directory, protocol_path, output):
    started, cpu = time.perf_counter(), time.process_time()
    verify_source(source_manifest, source_sha)
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    plan = json.loads(Path(protocol_path).read_bytes())
    if plan != protocol():
        raise ValueError("Qualification protocol differs from executing frozen source")
    input_directory = Path(input_directory)
    load_inputs(input_directory)
    write_json(root / "PLAN.json", {"schema": SCHEMA, "mode": "qualification", "source_manifest_sha256": source_sha,
        "protocol_sha256": sha(protocol_path), "expected_tests": EXPECTED_TESTS,
        "expected_media_files": EXPECTED_QUALIFICATION_MEDIA,
        "formal_TRAIN_or_DEV_consumed": False, "environment": environment()})
    for key, relative in (("HEPTA_CONDITIONAL_DATA_TEST_ARTIFACTS", "data"),
            ("HEPTA_KERNEL_SCORE_TEST_ARTIFACTS", "kernel"), ("HEPTA_KERNEL_CV_TEST_ARTIFACTS", "cv"),
            ("HEPTA_PROPER_FIT_TEST_ARTIFACTS", "fitting"), ("HEPTA_PROPER_EVAL_TEST_ARTIFACTS", "evaluation")):
        os.environ[key] = str(root / "tests" / relative)
    with (root / "TEST_STDOUT.txt").open("x") as stdout, (root / "TEST_STDERR.txt").open("x") as stderr:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
                "experiments.multimodal_output_portfolio.joint_hepta_20261029." + name) for name in TEST_MODULES)
            loaded = suite.countTestCases(); result = unittest.TextTestRunner(stream=stderr, verbosity=2).run(suite)
    unit = {"loaded": loaded, "ran": result.testsRun, "errors": len(result.errors), "failures": len(result.failures),
        "skipped": len(result.skipped), "success": result.wasSuccessful() and loaded == result.testsRun == EXPECTED_TESTS and not result.skipped}
    write_json(root / "TEST_RESULT.json", unit)
    if not unit["success"]:
        raise RuntimeError("Complete same-source qualification tests failed")
    entries = download_ancestors(input_directory, root / "ancestors", [name for name, _ in ANCESTORS])
    actual = []
    for label, _ in ANCESTORS:
        target = root / "actual" / label; target.mkdir(parents=True, exist_ok=False)
        model, imported = load_sampled_ancestor(root / "ancestors", entries[label]); configure(model)
        write_json(target / "IMPORT.json", imported)
        optimizer, history = optimizer_for(model), initial_history()
        update = train_update(model, optimizer, history, "kernel_cv_k4", 0, target / "UPDATE-000", qualification=True)
        binding = bindings_for(source_sha, sha(protocol_path), label, "kernel_cv_k4")
        saved = checkpoint(model, optimizer, history, "kernel_cv_k4", 1,
            target / "QUALIFICATION.pt", bindings=binding)
        restored, restored_optimizer, restored_history = restore(target / "QUALIFICATION.pt", saved, bindings=binding)
        if validate_model(restored) != validate_model(model) or restored_history != history:
            raise ValueError("Original-ancestor qualification checkpoint does not restore exactly")
        del model, optimizer, restored_optimizer
        evaluated = evaluate_model(restored, label, "kernel_cv_k4", target / "evaluated",
            checkpoint_receipt=saved, qualification=True)
        actual.append({"ancestor": label, "original_file_sha256": entries[label]["file_sha256"],
            "converted_generator_sha256": imported["converted_generator_sha256"], "completed_masks": update["completed_masks"],
            "training_latent_paths": update["actual_latent_particle_paths"], "evaluation_latent_paths": evaluated["actual_latent_paths"],
            "actual_media_files": evaluated["actual_media_files"], "model_after_sha256": update["model_after_sha256"],
            "qualified_checkpoint_file_sha256": saved["file_sha256"], "complete_masks_evaluated": evaluated["complete_cases"]})
    media_files = sum(path.suffix in {".png", ".apng", ".wav", ".txt"}
        for folder in (root / "tests", root / "actual") for path in folder.rglob("*") if path.is_file())
    if media_files != EXPECTED_QUALIFICATION_MEDIA:
        raise RuntimeError("The full qualification media population differs")
    verify_source(source_manifest, source_sha)
    inventory = {p.relative_to(root).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
                 for p in sorted(root.rglob("*")) if p.is_file()}
    write_json(root / "ALL_FILES.json", {"files": inventory, "complete_before_qualified_receipt": True})
    qualified = {"schema": QUALIFIED_SCHEMA, "success": True, "source_manifest_sha256": source_sha,
        "protocol_sha256": sha(protocol_path), "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "public_sources_sha256": sha(input_directory / "PUBLIC_SOURCES.json"),
        "all_files_sha256": sha(root / "ALL_FILES.json"), "tests": unit, "actual_ancestors": actual,
        "actual_media_files": media_files, "environment": environment(),
        "formal_TRAIN_or_DEV_consumed": False, "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "qualification_does_not_prove_joint_law_fit_or_NDU_advantage": True}
    write_json(root / "QUALIFIED.json", qualified)
    return qualified


def run_training(source_manifest, source_sha, input_directory, protocol_path, qualification, qualification_sha, index, output):
    started, cpu = time.perf_counter(), time.process_time()
    verify_source(source_manifest, source_sha)
    if sha(qualification) != qualification_sha:
        raise ValueError("Independent complete cloud qualification pin changed")
    admission = json.loads(Path(qualification).read_bytes())
    frozen = json.loads(Path(protocol_path).read_bytes())
    if (frozen != protocol() or admission.get("schema") != QUALIFIED_SCHEMA or admission.get("success") is not True
            or admission["source_manifest_sha256"] != source_sha or admission["protocol_sha256"] != sha(protocol_path)
            or admission["original_ancestor_manifest_sha256"] != ANCESTOR_MANIFEST_SHA256
            or admission["public_sources_sha256"] != sha(Path(input_directory) / "PUBLIC_SOURCES.json")
            or admission["environment"] != environment() or admission["tests"]["ran"] != EXPECTED_TESTS
            or admission["actual_media_files"] != EXPECTED_QUALIFICATION_MEDIA or type(index) is not int or not 0 <= index < len(all_runs())):
        raise ValueError("Formal execution is outside its complete same-source qualification")
    ancestor, arm = all_runs()[index]
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    binding = bindings_for(source_sha, sha(protocol_path), ancestor, arm)
    write_json(root / "PLAN.json", {"schema": SCHEMA, "mode": "formal_training", **binding,
        "run_index": index, "expected_updates": UPDATES, "qualification_sha256": qualification_sha,
        "cases": [case for update in range(UPDATES) for case in training_cases(update, arm)],
        "environment": environment(), "checkpoint_updates": list(CHECKPOINT_UPDATES)})
    entries = download_ancestors(input_directory, root / "ancestors", [ancestor])
    model, imported = load_sampled_ancestor(root / "ancestors", entries[ancestor]); configure(model)
    write_json(root / "IMPORT.json", imported)
    optimizer, history = optimizer_for(model), initial_history()
    checkpoints = [checkpoint(model, optimizer, history, arm, 0, root / "CHECKPOINT-000.pt", bindings=binding)]
    updates, attempted = [], 0
    try:
        for attempted in range(UPDATES):
            actual = train_update(model, optimizer, history, arm, attempted, root / f"UPDATE-{attempted:03d}")
            updates.append({"update": attempted, "result_path": f"UPDATE-{attempted:03d}/UPDATE.json",
                "result_sha256": sha(root / f"UPDATE-{attempted:03d}/UPDATE.json"),
                "mean_objective": actual["mean_objective"], "latent_paths": actual["actual_latent_particle_paths"]})
            if attempted + 1 in CHECKPOINT_UPDATES:
                checkpoints.append(checkpoint(model, optimizer, history, arm, attempted + 1,
                    root / f"CHECKPOINT-{attempted + 1:03d}.pt", bindings=binding))
            if (attempted + 1) % 16 == 0:
                print(json.dumps({"run_id": binding["run_id"], "completed_updates": attempted + 1, "expected_updates": UPDATES}), flush=True)
    except BaseException as error:
        save_failed_state(root, model, optimizer, history, error, attempted_update=attempted, completed_receipts=len(updates))
        raise
    verify_source(source_manifest, source_sha)
    result = {"schema": SCHEMA, "status": "complete", **binding, "run_index": index,
        "qualification_sha256": qualification_sha, "completed_updates": len(updates), "updates": updates,
        "data_task_evaluations": 15 * len(updates), "actual_latent_particle_paths": sum(row["latent_paths"] for row in updates),
        "checkpoints": checkpoints, "history": history, "final_execution_sha256": digest(validate_model(model)),
        "environment": environment(), "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "DEV_read_or_hyperparameter_checkpoint_selection": False, "global_NDU_advantage_claimed": False}
    write_json(root / "TRAINING.json", result)
    # The complete training receipt is durable before any DEV construction.
    # A later evaluation failure leaves it and all partial media intact, but
    # cannot produce the complete RUN receipt or a complete-model comparison.
    cohorts = [evaluate_model(model, ancestor, arm, root / "DEV-final", checkpoint_receipt=checkpoints[-1])]
    if arm == INITIAL_OWNER_ARM:
        initial_model, initial_optimizer, initial = restore(root / "CHECKPOINT-000.pt", checkpoints[0], bindings=binding)
        if initial["completed_updates"] != 0:
            raise ValueError("The initial comparator is not the original pre-training snapshot")
        del initial_optimizer
        cohorts.append(evaluate_model(initial_model, ancestor, arm, root / "DEV-initial",
            checkpoint_receipt=checkpoints[0], initial=True))
    verify_source(source_manifest, source_sha)
    completed = {"schema": SCHEMA + ".complete-run", "status": "complete", **binding,
        "run_index": index, "qualification_sha256": qualification_sha,
        "training_receipt_sha256": sha(root / "TRAINING.json"), "completed_updates": len(updates),
        "cohorts": [{key: cohort[key] for key in ("snapshot", "complete_cases", "actual_latent_paths",
            "actual_bundles", "actual_media_files", "model_execution_sha256", "all_files_sha256")} for cohort in cohorts],
        "cohort_receipts": {name: sha(root / name / "COHORT.json") for name in
            (["DEV-final", "DEV-initial"] if arm == INITIAL_OWNER_ARM else ["DEV-final"])},
        "no_DEV_values_available_to_training_or_checkpoint_choice": True,
        "no_private_weight_transfer_or_public_upload_required": True,
        "environment": environment(), "whole_fit_and_evaluation_cpu_seconds": time.process_time() - cpu,
        "whole_fit_and_evaluation_wall_seconds_before_receipt": time.perf_counter() - started,
        "global_NDU_or_exact_marginal_likelihood_claimed": False}
    write_json(root / "RUN.json", completed)
    return completed


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--mode", choices=("qualification", "train"), required=True)
    parser.add_argument("--source-manifest", required=True); parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--inputs", required=True); parser.add_argument("--protocol", required=True)
    parser.add_argument("--qualification"); parser.add_argument("--qualification-sha256")
    parser.add_argument("--run-index", type=int); parser.add_argument("--output", required=True)
    args = parser.parse_args()
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    if args.mode == "qualification":
        result = qualify(args.source_manifest, args.source_sha256, args.inputs, args.protocol, args.output)
    else:
        if args.qualification is None or args.qualification_sha256 is None or args.run_index is None:
            parser.error("Formal training requires the pinned complete qualification and declared run index")
        result = run_training(args.source_manifest, args.source_sha256, args.inputs, args.protocol,
            args.qualification, args.qualification_sha256, args.run_index, args.output)
    print(json.dumps({"status": "complete", "schema": result["schema"], "source_manifest_sha256": args.source_sha256}), flush=True)


if __name__ == "__main__":
    main()
