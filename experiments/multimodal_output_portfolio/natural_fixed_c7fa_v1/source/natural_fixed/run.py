"""Single-use SOURCE_ONLY entry. No training/model entry has been executed yet."""
import argparse
import json
import math
from pathlib import Path
import sys

from .config import (ARMS, SEEDS, DIMENSION, WIDTH, DIRECT_WIDTH, THREADS,
                     LIMITS, PROFILE, HCSN_PARAMETERS, DIRECT_PARAMETERS)
from .data import admit
from .io_bound import Budget, Writer, canonical, read_pinned, sha, strict_json


def verify_sources(root, freeze, budget):
    root = Path(root).resolve(strict=True)
    seen, result = set(), []
    for row in freeze["source_files"] + freeze["dependency_files"]:
        name = row["path"]
        parts = Path(name).parts
        if not parts or Path(name).is_absolute() or ".." in parts or name in seen:
            raise ValueError("source_domain")
        seen.add(name)
        raw = read_pinned(root / name, row, budget)
        result.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
    if freeze["profile"] != PROFILE:
        raise ValueError("frozen_profile_mismatch")
    for name in freeze["absent_parent_initializers"]:
        if (root / name).exists():
            raise ValueError("unexpected_package_initializer")
    return root, result


def compact_evaluation(result):
    return {"label": result["label"], "arm": result["arm"],
            "fixed_global_path": result["fixed_global_path"],
            "fixed_global_path_index": result["fixed_global_path_index"],
            "same_parameter_public_root_repeats": result["same_parameter_public_root_repeats"],
            "splits": {split: {key: value for key, value in report.items() if key != "rows"}
                       for split, report in result["splits"].items()}}


def comparisons(finals):
    results = []
    for seed in SEEDS:
        ndu = finals[(seed, "ndu_policy")]
        for other in ARMS[1:]:
            baseline = finals[(seed, other)]
            for split in ("train", "eval"):
                a = {row["context"]: row["value"] for row in ndu["splits"][split]["ndu"]["groups"]}
                b = {row["context"]: row["value"] for row in baseline["splits"][split]["ndu"]["groups"]}
                if a.keys() != b.keys() or len(a) != 8:
                    raise ValueError("paired_context_domain")
                delta = [{"context": key, "ndu_minus_baseline": a[key] - b[key]} for key in sorted(a)]
                results.append({"seed": seed, "baseline": other, "split": split,
                    "mean_difference": math.fsum(row["ndu_minus_baseline"] for row in delta) / 8,
                    "context_differences": delta, "fresh_holdout": False,
                    "gain_required_for_success": False, "confidence_interval": None})
    return results


def failure_snapshot(state, writer, budget):
    """Observe already-produced tensors only; do not forward, backward or reset."""
    tensors = []
    model = state.get("model")
    if model is not None:
        for name, value in model.named_parameters():
            tensors.append(("parameter/" + name, value))
            if value.grad is not None:
                tensors.append(("partial_gradient/" + name, value.grad))
    for group in ("aggregate", "proposals"):
        tensors.extend((group + "/" + name, value) for name, value in state.get(group, {}).items())
    attempt = state.get("attempt")
    report = None
    if attempt is not None:
        report = attempt.report()
        tensors.extend(("attempt/" + name, value) for name, value in attempt.failure_tensors().items())
    total = sum(value.numel() * value.element_size() for _, value in tensors)
    if total > 8 * 1024 * 1024:
        raise ValueError("failure_tensor_snapshot_cap")
    rows, parts, offset = [], [], 0
    for name, value in tensors:
        raw = value.detach().contiguous().numpy().tobytes(order="C")
        rows.append({"name": name, "shape": list(value.shape), "dtype": str(value.dtype),
                     "offset": offset, "bytes": len(raw), "sha256": sha(raw)})
        parts.append(raw)
        offset += len(raw)
    payload = writer.write("FAILURE_TENSORS.bin", b"".join(parts), failure=True)
    writer.json("FAILURE_STATE.json", {"phase": state.get("phase"), "tensor_file": payload,
        "tensors": rows, "attempt": report, "update": state.get("update"),
        "aggregate_completed_microbatches": state.get("aggregate_completed_microbatches", 0),
        "grad_clear_prefix": state.get("grad_clear_prefix", []),
        "initialization_rescale_prefix": state.get("initialization_rescale_prefix", []),
        "budget": budget.snapshot(), "no_replay_or_gradient_clear": True}, failure=True)
    if state.get("data_progress"):
        writer.json("DATA_ADMISSION_PREFIX.json", state["data_progress"], failure=True)


def experiment(bank, budget, writer, state, source_root, freeze, result):
    # All byte identities and saved data are accepted before these imports.
    import numpy as np
    import torch
    from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228 import model as original
    from tools.hcsn.direct_stem_20261227.upstream import model as upstream
    from tools.hcsn.direct_stem_20261227.upstream import config as upstream_config
    from .binding import model_binding, parameter_content_digest, rng_state
    from .evaluation import evaluate_model, mean_feature_baseline
    from .training import checkpoint, train

    if str(torch.__version__) != "2.9.1+cpu" or str(np.__version__) != "2.3.5" or sys.byteorder != "little":
        raise ValueError("frozen_cpu_environment_versions")
    if not (sys.version_info[:2] == (3, 12)):
        raise ValueError("python_312_required")
    torch.set_num_threads(THREADS)
    torch.set_num_interop_threads(THREADS)
    torch.use_deterministic_algorithms(True)
    modules = (original, upstream, upstream_config)
    for module, row in zip(modules, freeze["dependency_files"]):
        if Path(module.__file__).resolve() != source_root / row["path"]:
            raise ValueError("imported_dependency_origin")
        read_pinned(module.__file__, row, budget)
    result["runtime"] = {"python": sys.version, "torch": str(torch.__version__),
        "numpy": str(np.__version__), "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(), "deterministic_algorithms": True}
    writer.json("RUNTIME.json", result["runtime"])
    result["mean_feature_baseline"] = mean_feature_baseline(bank)
    writer.json("MEAN_FEATURE_BASELINE.json", result["mean_feature_baseline"])
    finals, initial = {}, {}
    for seed in SEEDS:
        common_digest = None
        for arm in ARMS:
            state["phase"] = f"initialization:{seed}:{arm}"
            before_rng = rng_state()
            budget.add("initializations", 1)
            model = (original.DirectFeatures(DIMENSION, DIRECT_WIDTH, seed)
                     if arm == "direct_supervised" else original.InitialStatePortfolio(DIMENSION, WIDTH, seed))
            state["model"] = model
            model = model.double().eval()
            original_initial = model_binding(model, budget)
            layers = (model.readout,) if arm == "direct_supervised" else tuple(model.readouts)
            rescale_prefix = []
            state["initialization_rescale_prefix"] = rescale_prefix
            with torch.no_grad():
                for index, layer in enumerate(layers):
                    for name in ("weight", "bias"):
                        parameter = getattr(layer, name)
                        budget.add("initial_output_rescale_words", parameter.numel())
                        parameter.div_(math.sqrt(DIMENSION))
                        rescale_prefix.append({"readout": index, "parameter": name})
            after_rng = rng_state()
            binding = model_binding(model, budget)
            identity = parameter_content_digest(binding)
            if arm != "direct_supervised":
                if common_digest is not None and identity != common_digest:
                    raise ValueError("same_seed_initial_parameter_mismatch")
                common_digest = identity
            writer.json(f"s{seed}-{arm}-initialization.json", {"binding": binding,
                "original_constructor_parameter_digest": parameter_content_digest(original_initial),
                "original_constructor_parameter_pins": original_initial["parameters"],
                "initialization_scale": 1.0 / math.sqrt(DIMENSION), "rescale_prefix": rescale_prefix,
                "rng_before": before_rng, "rng_after": after_rng,
                "declared_seed_set_in_original_constructor": seed}, maximum=131072)
            if arm in ("ndu_policy", "direct_supervised"):
                initial_name = "direct_supervised" if arm == "direct_supervised" else "shared_hcsn"
                checkpoint(model, budget, writer, f"s{seed}-{initial_name}-initial")
                initial[(seed, arm)] = evaluate_model(model, arm, bank, budget, writer, state, f"s{seed}-{initial_name}-initial")
            history = train(model, arm, seed, bank, budget, writer, state)
            state["phase"] = f"final_evaluation:{seed}:{arm}"
            saved = checkpoint(model, budget, writer, f"s{seed}-{arm}-final")
            final = evaluate_model(model, arm, bank, budget, writer, state, f"s{seed}-{arm}-final")
            finals[(seed, arm)] = compact_evaluation(final)
            result["arms"].append({"seed": seed, "arm": arm, "complete": True,
                "initial_parameter_digest": identity, "steps": len(history),
                "initial_evaluation_reference": f"s{seed}-{'direct_supervised' if arm == 'direct_supervised' else 'shared_hcsn'}-initial-evaluation.json",
                "final": finals[(seed, arm)], "checkpoint": saved["file"],
                "last_training_objective_before_last_update": history[-1]["objective_before_update"]})
            writer.json(f"s{seed}-{arm}-complete.json", result["arms"][-1], maximum=65536)
            state["model"] = state["attempt"] = None
    result["comparisons"] = comparisons(finals)
    result["initial_evaluations"] = [compact_evaluation(value) for value in initial.values()]
    exact = {"initializations": 8, "forwards": 1120, "backwards": 1024,
        "updates": 256, "enum_forwards": 832, "direct_forwards": 288,
        "enum_backwards": 768, "direct_backwards": 256, "attempt_records": 1120,
        "step_records": 256, "linear_calls": LIMITS["linear_calls"],
        "forward_weight_macs": LIMITS["forward_weight_macs"],
        "backward_weight_mac_reserve": LIMITS["backward_weight_mac_reserve"],
        "forward_bias_adds": LIMITS["forward_bias_adds"],
        "metric_squared_error_cells": LIMITS["metric_squared_error_cells"],
        "feature_materialized_words": LIMITS["feature_materialized_words"]}
    exact["initial_output_rescale_words"] = LIMITS["initial_output_rescale_words"]
    if any(budget.counts[key] != value for key, value in exact.items()):
        raise ValueError("final_actual_entry_count")
    result["exact_entry_counts"] = exact


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-bytes", type=int, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--feature-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    budget, writer = Budget(), None
    state = {"phase": "source_acceptance", "model": None, "attempt": None,
             "aggregate": {}, "proposals": {}, "update": None, "data_progress": {}}
    result = {"schema": PROFILE["schema"], "complete": False, "first_error": None,
        "cleanup_errors": [], "profile": PROFILE, "arms": [], "scientific_entry_attempted": False}
    try:
        writer = Writer(args.output, budget)
        raw = read_pinned(args.freeze, {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}, budget)
        freeze = strict_json(raw)
        root, identities = verify_sources(args.source_root, freeze, budget)
        sys.path.insert(0, str(root))
        writer.json("SOURCE_ACCEPTANCE.json", {"freeze_sha256": sha(raw), "identities": identities})
        data_row = freeze["data_freeze"]
        data_freeze = strict_json(read_pinned(root.parent / data_row["path"], data_row, budget))
        state["phase"] = "saved_data_admission"
        bank = admit(args.feature_root, data_freeze, budget, state["data_progress"])
        writer.json("DATA_ADMISSION.json", bank.admission)
        state["phase"] = "environment_import"
        result["scientific_entry_attempted"] = True
        experiment(bank, budget, writer, state, root, freeze, result)
        state["phase"] = "final_input_identity"
        _, after_sources = verify_sources(root, freeze, budget)
        read_pinned(args.freeze, {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}, budget)
        read_pinned(root.parent / data_row["path"], data_row, budget)
        for row in data_freeze["runtime_feature_files"]:
            read_pinned(Path(args.feature_root) / row["path"], row, budget)
        result["final_source_identity"] = after_sources
        result["final_feature_pins_unchanged"] = True
        budget.checkpoint()
        result["complete"] = True
    except BaseException as error:
        result["complete"] = False
        result["first_error"] = budget.fail(state["phase"], error)
        if writer is not None:
            try:
                failure_snapshot(state, writer, budget)
            except BaseException as cleanup:
                result["cleanup_errors"].append({"phase": "failure_snapshot", "type": type(cleanup).__name__, "message": str(cleanup)[:2048]})
    finally:
        result["budget"] = budget.snapshot()
        if writer is not None:
            result["output_prefix"] = list(writer.files)
            try:
                final_file = writer.json("RUN_RESULT.json", result, failure=True, maximum=2 * 1024 * 1024)
                result["final_result_file"] = final_file
            except BaseException as cleanup:
                result["complete"] = False
                result["cleanup_errors"].append({"phase": "result_write", "type": type(cleanup).__name__, "message": str(cleanup)[:1024]})
                if result["first_error"] is None:
                    result["first_error"] = budget.fail("result_write", cleanup)
        print(json.dumps({"complete": result["complete"], "first_error": result["first_error"],
                          "cleanup_errors": result["cleanup_errors"], "counts": budget.counts,
                          "final_result_file": result.get("final_result_file")}, allow_nan=False))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
