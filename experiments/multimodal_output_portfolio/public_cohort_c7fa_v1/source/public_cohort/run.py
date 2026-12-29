"""SOURCE_ONLY public-cohort entry; no scientific execution has occurred."""
import argparse
import json
import math
from pathlib import Path
import sys

from .config import ARMS, SEEDS, DIMENSION, WIDTH, THREADS, LIMITS, PROFILE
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


def failure_snapshot(state, writer, budget):
    """Already retained tensors only; no forward/backward/replay/gradient reset."""
    tensors = []
    model = state.get("model")
    if model is not None:
        for name, value in model.named_parameters():
            tensors.append(("parameter/" + name, value))
            if value.grad is not None:
                tensors.append(("partial_gradient/" + name, value.grad))
    for group in ("gradients", "proposals"):
        tensors.extend((group + "/" + name, value) for name, value in state.get(group, {}).items())
    attempt = state.get("attempt")
    report = None
    if attempt is not None:
        report = attempt.report()
        tensors.extend(("attempt/" + name, value) for name, value in attempt.failure_tensors().items())
    total = sum(x.numel() * x.element_size() for _, x in tensors)
    if total > 8 * 1024**2:
        raise ValueError("failure_tensor_snapshot_cap")
    rows, parts, offset = [], [], 0
    for name, value in tensors:
        raw = value.detach().contiguous().numpy().tobytes(order="C")
        rows.append({"name": name, "shape": list(value.shape), "dtype": str(value.dtype),
                     "offset": offset, "bytes": len(raw), "sha256": sha(raw)})
        parts.append(raw)
        offset += len(raw)
    file = writer.write("FAILURE_TENSORS.bin", b"".join(parts), failure=True)
    writer.json("FAILURE_STATE.json", {"phase": state.get("phase"), "tensor_file": file,
        "tensors": rows, "attempt": report, "update": state.get("update"),
        "grad_clear_prefix": state.get("grad_clear_prefix", []),
        "initialization_rescale_prefix": state.get("initialization_rescale_prefix", []),
        "baseline_prefix": state.get("baseline_prefix"),
        "budget": budget.snapshot(), "no_replay_or_gradient_clear": True}, failure=True, maximum=1024**2)
    if state.get("data_progress"):
        writer.json("DATA_ADMISSION_PREFIX.json", state["data_progress"], failure=True)


def compare(finals, baseline):
    rows = []
    for seed in SEEDS:
        first = finals[(seed, "cohort_ndu")]
        for other in ARMS[1:]:
            second = finals[(seed, other)]
            for split in ("train", "eval"):
                a, b = first["splits"][split], second["splits"][split]
                rows.append({"seed": seed, "baseline": other, "split": split,
                    "correct_cohort_ndu_difference": a["root_values"]["cohort_ndu"] - b["root_values"]["cohort_ndu"],
                    "per_public_cue_difference": [x - y for x, y in zip(a["cohort_ndu_values"], b["cohort_ndu_values"])],
                    "fresh_holdout": False, "independence_claim": False, "gain_required_for_success": False})
        for arm in ARMS:
            for split in ("train", "eval"):
                value = finals[(seed, arm)]["splits"][split]["root_values"]["cohort_ndu"]
                rows.append({"seed": seed, "arm": arm, "baseline": "train_mean_stop", "split": split,
                    "correct_cohort_ndu_difference": value - baseline["splits"][split]["root_value"],
                    "fresh_holdout": False, "independence_claim": False, "gain_required_for_success": False})
    return rows


def experiment(bank, budget, writer, state, source_root, freeze, result):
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
    if sys.version_info[:2] != (3, 12):
        raise ValueError("python_312_required")
    torch.set_num_threads(THREADS)
    torch.set_num_interop_threads(THREADS)
    torch.use_deterministic_algorithms(True)
    for module, row in zip((original, upstream, upstream_config), freeze["dependency_files"]):
        if Path(module.__file__).resolve() != source_root / row["path"]:
            raise ValueError("imported_dependency_origin")
        read_pinned(module.__file__, row, budget)
    result["runtime"] = {"python": sys.version, "torch": str(torch.__version__),
        "numpy": str(np.__version__), "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(), "deterministic_algorithms": True}
    writer.json("RUNTIME.json", result["runtime"])
    state["phase"] = "mean_feature_baseline"
    result["mean_feature_baseline"] = mean_feature_baseline(bank, budget, writer, state)
    finals, initial = {}, []
    for seed in SEEDS:
        common_digest = None
        for arm in ARMS:
            state["phase"] = f"initialization:{seed}:{arm}"
            before_rng = rng_state()
            budget.add("initializations", 1)
            model = original.InitialStatePortfolio(DIMENSION, WIDTH, seed)
            state["model"] = model
            model = model.double().eval()
            constructor_binding = model_binding(model, budget)
            prefix = []
            state["initialization_rescale_prefix"] = prefix
            with torch.no_grad():
                for index, layer in enumerate(model.readouts):
                    for name in ("weight", "bias"):
                        parameter = getattr(layer, name)
                        budget.add("initial_output_rescale_words", parameter.numel())
                        parameter.div_(math.sqrt(DIMENSION))
                        prefix.append({"readout": index, "parameter": name})
            binding = model_binding(model, budget)
            identity = parameter_content_digest(binding)
            if common_digest is not None and identity != common_digest:
                raise ValueError("same_seed_initial_parameter_mismatch")
            common_digest = identity
            writer.json(f"s{seed}-{arm}-initialization.json", {"binding": binding,
                "constructor_parameter_pins": constructor_binding["parameters"],
                "constructor_parameter_digest": parameter_content_digest(constructor_binding),
                "initialization_scale": 1.0 / math.sqrt(DIMENSION), "rescale_prefix": prefix,
                "rng_before": before_rng, "rng_after": rng_state(),
                "declared_seed_set_in_original_constructor": seed}, maximum=131072)
            if arm == "cohort_ndu":
                label = f"s{seed}-shared-initial"
                checkpoint(model, budget, writer, label)
                initial.append(evaluate_model(model, arm, bank, budget, writer, state, label))
            history = train(model, arm, seed, bank, budget, writer, state)
            state["phase"] = f"final_evaluation:{seed}:{arm}"
            label = f"s{seed}-{arm}-final"
            saved = checkpoint(model, budget, writer, label)
            final = evaluate_model(model, arm, bank, budget, writer, state, label)
            finals[(seed, arm)] = final
            result["arms"].append({"seed": seed, "arm": arm, "complete": True,
                "initial_parameter_digest": identity, "steps": len(history),
                "initial_evaluation_reference": f"s{seed}-shared-initial-evaluation.json",
                "final": final, "checkpoint": saved["file"],
                "last_training_objective_before_last_update": history[-1]["objective_before_update"]})
            writer.json(f"s{seed}-{arm}-complete.json", result["arms"][-1], maximum=65536)
            state["model"] = state["attempt"] = None
    result["comparisons"] = compare(finals, result["mean_feature_baseline"])
    result["initial_evaluations"] = initial
    quota_only = {"input_bytes", "normal_output_bytes", "failure_output_bytes", "model_hash_bytes"}
    exact = {key: value for key, value in LIMITS.items() if key not in quota_only}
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
        "gradients": {}, "proposals": {}, "update": None, "data_progress": {}, "baseline_prefix": None}
    result = {"schema": PROFILE["schema"], "complete": False, "first_error": None,
        "cleanup_errors": [], "profile": PROFILE, "arms": [], "scientific_entry_attempted": False}
    try:
        writer = Writer(args.output, budget)
        freeze_pin = {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}
        raw = read_pinned(args.freeze, freeze_pin, budget)
        freeze = strict_json(raw)
        root, identities = verify_sources(args.source_root, freeze, budget)
        sys.path.insert(0, str(root))
        writer.json("SOURCE_ACCEPTANCE.json", {"freeze_sha256": sha(raw), "identities": identities})
        data_row = freeze["data_freeze"]
        data_freeze = strict_json(read_pinned(root.parent / data_row["path"], data_row, budget))
        state["phase"] = "saved_data_admission"
        bank = admit(args.feature_root, data_freeze, budget, state["data_progress"])
        writer.json("DATA_ADMISSION.json", {
            "saved_original_feature_admission": bank.admission,
            "original_feature_roots_are_not_current_policy_roots": True,
            "current_public_root_count": 4, "current_worlds_per_cohort_per_split": 8,
            "current_public_input": "mode cue plus data-independent template only"})
        state["phase"] = "environment_import"
        result["scientific_entry_attempted"] = True
        experiment(bank, budget, writer, state, root, freeze, result)
        state["phase"] = "final_input_identity"
        _, after_sources = verify_sources(root, freeze, budget)
        read_pinned(args.freeze, freeze_pin, budget)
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
                result["final_result_file"] = writer.json("RUN_RESULT.json", result, failure=True, maximum=2 * 1024**2)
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
