"""SOURCE_ONLY author entry. Only a later independently authorized run may call it."""
import argparse
import json
from pathlib import Path
import sys

from public_cohort.data import admit
from .config import CUES, DIMENSION, LIMITS, MM_ATOL, PROFILE, QUOTAS, THREADS
from .geometry import diameter, targets
from .optimize import complete_predictions, fit, score, training_means
from .support import Budget, Writer, read_pinned, sha, strict_json

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_FILES = (
    "source/coarsened_mm/__init__.py", "source/coarsened_mm/config.py",
    "source/coarsened_mm/support.py", "source/coarsened_mm/geometry.py",
    "source/coarsened_mm/optimize.py", "source/coarsened_mm/construction.py",
    "source/coarsened_mm/run.py", "source/public_cohort/__init__.py",
    "source/public_cohort/config.py", "source/public_cohort/data.py",
    "source/public_cohort/binding.py", "source/public_cohort/io_bound.py",
    "source/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py",
    "source/tools/hcsn/direct_stem_20261227/upstream/config.py",
    "source/tools/hcsn/direct_stem_20261227/upstream/model.py",
)


def source_admit(freeze_sha, budget, retained):
    if len(freeze_sha) != 64 or any(c not in "0123456789abcdef" for c in freeze_sha):
        raise ValueError("source_freeze_sha256")
    path = ROOT / "SOURCE_FREEZE.json"
    length = path.lstat().st_size
    if not 0 < length <= 65536:
        raise ValueError("source_freeze_size")
    raw = read_pinned(path, {"bytes": length, "sha256": freeze_sha}, budget)
    freeze = strict_json(raw)
    if freeze["schema"] != "ndu.coarsened-train-mm.source-freeze.v1" or freeze["profile"] != PROFILE:
        raise ValueError("fixed_source_profile")
    rows = freeze["runtime_files"]
    if sorted(row["path"] for row in rows) != sorted(RUNTIME_FILES):
        raise ValueError("exact_runtime_source_set")
    metadata = freeze["metadata_files"]
    if sorted(row["path"] for row in metadata) != ["DATA_FREEZE.json", "FEATURE_DEPLOYMENT.original.json"]:
        raise ValueError("exact_data_metadata_set")
    content = {}
    for row in rows + metadata:
        body = read_pinned(ROOT / row["path"], row, budget)
        retained.append({"path": row["path"], "bytes": len(body), "sha256": sha(body)})
        if row["path"] in ("DATA_FREEZE.json", "FEATURE_DEPLOYMENT.original.json"):
            content[row["path"]] = body
    return freeze, strict_json(content["DATA_FREEZE.json"])


def source_postcheck(freeze, budget, retained):
    for row in freeze["runtime_files"] + freeze["metadata_files"]:
        raw = read_pinned(ROOT / row["path"], row, budget)
        retained.append({"path": row["path"], "bytes": len(raw), "sha256": sha(raw)})


def imported_source_origins():
    rows = []
    for relative in RUNTIME_FILES:
        stem = relative.removeprefix("source/").removesuffix(".py")
        name = stem.removesuffix("/__init__").replace("/", ".")
        if name == "coarsened_mm.run":
            name = __name__
        module = sys.modules.get(name)
        if module is None and relative == "source/tools/hcsn/direct_stem_20261227/upstream/config.py":
            rows.append({"module": name, "source": relative, "loaded": False,
                         "scope": "unchanged frozen upstream source; affine_coefficients does not import it"})
            continue
        if module is None or Path(getattr(module, "__file__", "")).resolve() != (ROOT / relative).resolve():
            raise ValueError("loaded_source_origin:" + name)
        rows.append({"module": name, "source": relative, "loaded": True})
    return rows


def compare_scores(scores):
    baseline, intended, actual = scores
    return {split: {
        "intended_mm_minus_training_mean_ndu": intended["summary"][split]["ndu_root"] - baseline["summary"][split]["ndu_root"],
        "actual_model_minus_training_mean_ndu": actual["summary"][split]["ndu_root"] - baseline["summary"][split]["ndu_root"],
        "actual_minus_intended_ndu": actual["summary"][split]["ndu_root"] - intended["summary"][split]["ndu_root"],
        "positive_gain_is_not_an_acceptance_gate": True,
    } for split in ("train", "eval")}


def capture_current_iterate(fits, writer, budget, result):
    """No recomputation: serialize a proposal already retained at the failing step."""
    for state in fits:
        current = state.get("current") or {}
        value = current.get("proposal")
        if value is None:
            value = current.get("vector")
        if not isinstance(value, (tuple, list)):
            continue
        import struct
        budget.reserve("failure_snapshot_bytes", len(value) * 8)
        raw = struct.pack("<" + "d" * len(value), *value)
        result.setdefault("failure_iterates", []).append(writer.write(
            f"failure-cue{state['cue']}-current.f64le", raw, failure=True))


def run(args):
    budget, writer, objects = Budget(), None, {}
    result = {"schema": "ndu.coarsened-train-mm.result.v1", "complete": False,
              "phase": "create_output", "profile": PROFILE, "source_before": [],
              "source_after": [], "admission_progress": {}, "geometry": [],
              "fits": [], "construction": {}, "scores": [], "cleanup_errors": [],
              "scientific_scope": "train-only constant prediction with original-model explicit STOP",
              "native_episode_account": False, "machine_global_optimum_certified": False}
    try:
        writer = Writer(args.output, budget)
        result["phase"] = "source_admission"
        if sys.byteorder != "little":
            raise ValueError("f64le_output_requires_little_endian_host")
        freeze, data_freeze = source_admit(args.source_freeze_sha256, budget, result["source_before"])
        result["source_freeze_sha256"] = args.source_freeze_sha256
        result["phase"] = "private_feature_admission"
        budget.add("data_admission_words", 16 * CUES * DIMENSION)
        bank = admit(args.feature_root, data_freeze, budget, result["admission_progress"])
        result["admission"] = writer.json("DATA_ADMISSION.json", bank.admission)
        train = tuple(context for context in bank.contexts if context.split == "train")
        result["training_context_order"] = [context.index for context in train]
        result["phase"] = "training_mean"
        means = training_means(train, budget)
        result["training_mean_vector"] = writer.vector("training-means.f64le", tuple(x for row in means for x in row))
        fitted = []
        for cue in range(CUES):
            result["phase"] = f"cue{cue}:integer_geometry"
            target = targets(train, cue, budget)
            diameter(target, cue, budget, result["geometry"])
            result["phase"] = f"cue{cue}:fixed_64_mm_updates"
            fitted.append(fit(target, means, cue, budget, writer, result["fits"]))
            writer.json(f"cue{cue}-MM.json", result["fits"][-1])
        result["geometry_file"] = writer.json("EXACT_TRAIN_DIAMETERS.json", result["geometry"])
        predictions = complete_predictions(tuple(fitted), means)
        result["intended_predictions"] = writer.vector("intended-predictions.f64le",
            tuple(x for cue in predictions for mode in cue for x in mode))
        result["phase"] = "import_original_model_dependencies"
        import torch
        torch.set_num_threads(THREADS)
        torch.set_num_interop_threads(THREADS)
        from .construction import construct
        result["loaded_source_origins"] = imported_source_origins()
        result["runtime"] = {"python": sys.version, "torch": torch.__version__,
                             "threads": torch.get_num_threads(),
                             "interop_threads": torch.get_num_interop_threads(), "device": "cpu"}
        if result["runtime"]["threads"] != THREADS or result["runtime"]["interop_threads"] != THREADS:
            raise ValueError("fixed_torch_thread_profile")
        result["phase"] = "original_model_finite_construction_and_four_stop_runs"
        actual = construct(predictions, budget, writer, result["construction"], objects)
        writer.json("CONSTRUCTION.json", result["construction"])
        result["phase"] = "all_train_and_historical_eval_scores"
        baseline_predictions = tuple(means for _ in range(CUES))
        for values, name in ((baseline_predictions, "training_mean"), (predictions, "intended_mm"),
                             (actual, "original_model_actual")):
            value = score(values, bank.contexts, name, budget, result["scores"])
            writer.json(name + "-evaluation.json", value)
        result["comparison"] = compare_scores(result["scores"])
        result["same_objective_checks"] = []
        for cue in range(CUES):
            row = {"cue": cue,
                "initial_mean_loss_error": abs(result["scores"][0]["summary"]["train"]["per_cue_loss"][cue]
                                               - result["fits"][cue]["initial"]["loss"]),
                "final_mm_loss_error": abs(result["scores"][1]["summary"]["train"]["per_cue_loss"][cue]
                                           - result["fits"][cue]["final_loss"]),
                "absolute_tolerance": MM_ATOL}
            result["same_objective_checks"].append(row)
            if max(row["initial_mean_loss_error"], row["final_mm_loss_error"]) > MM_ATOL:
                raise ArithmeticError("same_training_objective_reduction")
        result["phase"] = "source_postcheck"
        source_postcheck(freeze, budget, result["source_after"])
        result["phase"] = "exact_success_schedule"
        mismatch = {key: {"reserved": budget.counts[key], "expected": limit}
                    for key, limit in LIMITS.items() if key not in QUOTAS and budget.counts[key] != limit}
        result["count_mismatches"] = mismatch
        if mismatch:
            raise ValueError("predeclared_success_count_mismatch")
        budget.checkpoint()
        result.update(complete=True, phase="complete")
    except BaseException as error:
        budget.fail(result["phase"], error)
        if writer is not None:
            for name, operation in (("retained_iterate", lambda: capture_current_iterate(result["fits"], writer, budget, result)),
                                    ("retained_model", lambda: save_model_failure(objects, writer, budget, result))):
                try:
                    operation()
                except BaseException as cleanup:
                    row = {"phase": name, "type": type(cleanup).__name__, "message": str(cleanup)[:2048]}
                    result["cleanup_errors"].append(row)
                    budget.cleanup_errors.append(row)
    result["budget_before_result_write"] = budget.snapshot()
    result["outputs_before_result"] = [] if writer is None else list(writer.files)
    if writer is not None:
        try:
            record = writer.json("RUN_RESULT.json", result, failure=not result["complete"], cap=1024**2)
            print(json.dumps({"complete": result["complete"], "result": record,
                              "first_error": budget.first_error,
                              "budget_after_result_write": budget.snapshot()}, sort_keys=True), flush=True)
            return 0 if result["complete"] else 1
        except BaseException as error:
            budget.fail("write_result", error)
            result["complete"] = False
            result["budget_after_failed_result_write"] = budget.snapshot()
            result["outputs_after_failed_result_write"] = list(writer.files)
            try:
                record = writer.json("FINALIZATION_FAILURE.json", result, failure=True, cap=1024**2)
                print(json.dumps({"complete": False, "result": record,
                                  "budget_after_finalization": budget.snapshot()}, sort_keys=True), flush=True)
                return 1
            except BaseException as cleanup:
                budget.cleanup_errors.append({"phase": "finalization_failure_record",
                    "type": type(cleanup).__name__, "message": str(cleanup)[:2048]})
    print(json.dumps({"complete": False, "first_error": budget.first_error,
                      "outputs": [] if writer is None else writer.files,
                      "cleanup_errors": budget.cleanup_errors}, sort_keys=True), flush=True)
    return 1


def save_model_failure(objects, writer, budget, result):
    if objects.get("model") is not None:
        from .construction import failure_snapshot
        failure_snapshot(objects, writer, budget, result["construction"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--feature-root", required=True)
    parser.add_argument("--output", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
