"""Post-hoc, complete-population replay of a frozen gradient cohort.

This module never executes a generation request or an optimizer. It requires
the original fully completed v3 snapshot, reads every retained episode, and
compares its original core gradients with newly reconstructed references.
"""

import json
from pathlib import Path
import time

import torch

from .contract import digest
from .model import supervised_loss, tensor_digest
from .sampled_execution_contract_v3 import RestorationObserver, model_execution_snapshot
from .sampled_learning_v3 import _anchor_surrogate, sampled_service_loss
from .sampled_replay_v3 import replay_sampled
from .sampled_service_media_cv_v4 import sampled_service_cv_loss
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_gradient_v3 import (
    GROUPS,
    _baseline,
    _cases,
    _summary,
    parameter_partition,
)
from .sampled_training_plan_v3 import identity
from .sampled_training_registry_v3 import load_model, sha
from .sampled_training_update_v3 import gradient_norm
from .sampled_training_worker_v3 import cpu, runtime_identity


SCHEMA = "hepta.sampled-service-media-cv.posthoc-replay.v4"
ESTIMATORS = ("text_rb", "media_cv", "anchor")


def _equal_core(left, right):
    if set(left) != set(right):
        raise ValueError("Original and replayed core parameter populations differ")
    for name in left:
        a, b = left[name], right[name]
        if (a is None) != (b is None) or a is not None and not torch.equal(a, b):
            raise ValueError(
                "Original reference core gradient or None semantics differ: " + name
            )


def gradients(
    model, groups, replays, targets, baseline, raw_path, *, original_core_path=None
):
    reference, original_statistics, original_values = sampled_service_loss(
        model, replays, targets, baseline, estimator="text_rb", anchor_weight=0.0
    )
    control_variate, cv_statistics, cv_values = sampled_service_cv_loss(
        model, replays, targets, baseline, coefficient=1.0, anchor_weight=0.0
    )
    if original_values != cv_values:
        raise ValueError(
            "Control variate changed the canonical objective/history values"
        )
    anchor = torch.stack(
        [
            _anchor_surrogate(
                supervised_loss(model, replay.terminal_state, target),
                replay.action_log_probability,
                replay.kernel_log_probability,
            )
            for replay, target in zip(replays, targets, strict=True)
        ]
    ).mean()
    names = [name for group in GROUPS for name, _ in groups[group]]
    parameters = [parameter for group in GROUPS for _, parameter in groups[group]]
    losses = {"text_rb": reference, "media_cv": control_variate, "anchor": anchor}
    values = {
        estimator: torch.autograd.grad(
            losses[estimator],
            parameters,
            allow_unused=True,
            retain_graph=estimator != "anchor",
        )
        for estimator in ESTIMATORS
    }
    raw = {
        estimator: {
            name: None if value is None else value.detach().clone()
            for name, value in zip(names, values[estimator], strict=True)
            if name.startswith("core.")
        }
        for estimator in ESTIMATORS
    }
    original_pin = None
    if original_core_path is not None:
        original_pin = sha(original_core_path)
        previous = torch.load(original_core_path, map_location="cpu", weights_only=True)
        for estimator in ("text_rb", "anchor"):
            _equal_core(previous[estimator], raw[estimator])
    raw_pin = save_torch(raw_path, raw)
    vectors, norms, unused = {}, {}, {}
    for estimator in ESTIMATORS:
        vectors[estimator], norms[estimator] = {}, {}
        unused[estimator] = [
            name
            for name, value in zip(names, values[estimator], strict=True)
            if value is None
        ]
        position = 0
        for group in GROUPS:
            selected = values[estimator][position : position + len(groups[group])]
            position += len(groups[group])
            norms[estimator][group] = gradient_norm(selected)
            vectors[estimator][group] = torch.cat(
                [
                    torch.zeros_like(parameter).reshape(-1)
                    if value is None
                    else value.detach().reshape(-1)
                    for (_, parameter), value in zip(
                        groups[group], selected, strict=True
                    )
                ]
            )
    if any(parameter.grad is not None for parameter in model.parameters()):
        raise ValueError(
            "Functional diagnostics populated optimizer-style gradient fields"
        )
    return vectors, {
        "schema": SCHEMA + ".batch",
        "reference_statistics": original_statistics,
        "control_variate_statistics": cv_statistics,
        "raw_group_l2": norms,
        "unused_parameter_names": unused,
        "raw_core_gradients_sha256": raw_pin,
        "original_raw_core_gradients_sha256": original_pin,
        "reference_text_rb_and_anchor_core_bitwise_equal": original_core_path
        is not None,
        "coefficient_frozen_before_comparison": 1.0,
        "backward_count": 3,
        "gradient_clipping": False,
        "optimizer_steps": 0,
        "new_scientific_requests": 0,
    }


def gram_report(samples):
    count = len(samples)
    if not count:
        raise ValueError("A missing population has no dispersion estimate")
    result = {}
    for group in GROUPS:
        matrix = torch.stack(
            [sample[estimator][group] for estimator in ESTIMATORS for sample in samples]
        )
        gram = matrix @ matrix.T
        if not bool(torch.isfinite(gram).all()):
            raise ValueError("Nonfinite complete CV group Gram")
        reference, cv = gram[:count, :count], gram[count : 2 * count, count : 2 * count]
        cross, anchor = gram[:count, count : 2 * count], gram[2 * count :, 2 * count :]
        ra, ca = gram[:count, 2 * count :], gram[count : 2 * count, 2 * count :]

        def named_summary(a, b, ab):
            original = _summary(a, b, ab)
            return {
                (
                    "text_rb"
                    if key == "score"
                    else "media_cv"
                    if key == "text_rb"
                    else key
                ): value
                for key, value in original.items()
            }

        result[group] = {
            "parameter_count": int(matrix.shape[1]),
            "batch_count": count,
            "gram_order": [
                f"{estimator}:{index}"
                for estimator in ESTIMATORS
                for index in range(count)
            ],
            "complete_three_estimator_gram": gram.tolist(),
            "risk_only_primary": named_summary(reference, cv, cross),
            "risk_plus_point05_anchor_supplement": named_summary(
                reference + 0.05 * (ra + ra.T) + 0.0025 * anchor,
                cv + 0.05 * (ca + ca.T) + 0.0025 * anchor,
                cross + 0.05 * (ra + ca.T) + 0.0025 * anchor,
            ),
            "full_589968_generator_norms_require_sum_of_disjoint_generator_groups": True,
            "finite_empirical_dispersion_not_iid_variance_guarantee": True,
        }
    return result


def replay_snapshot(registry_path, entry, original_directory, output):
    started, started_cpu = time.perf_counter(), cpu()
    original, output = Path(original_directory), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    original_result = json.loads((original / "RESULTS.json").read_bytes())
    original_plan = json.loads((original / "PLAN.json").read_bytes())
    if (
        original_result.get("status") != "complete"
        or original_result.get("model_id") != entry["model_id"]
        or original_result.get("qualification") is not False
        or original_result.get("planned_batches") != 16
        or original_result.get("complete_batches") != 16
        or any(
            original_result.get(key) != 80
            for key in (
                "planned_requests",
                "attempted_requests",
                "returned_requests",
                "sealed_rows",
            )
        )
        or original_result.get("model_unchanged") is not True
        or original_result.get("history_unchanged") is not True
        or len(original_result.get("batches", [])) != 16
        or original_result.get("optimizer_updates") != 0
        or original_result.get("gradient_clipping") is not False
        or original_plan["model"] != entry
    ):
        raise ValueError(
            "Only the complete original frozen 16-batch gradient population can be replayed"
        )
    model, history = load_model(registry_path, entry)
    groups, baseline = parameter_partition(model), _baseline(history)
    expected = [_cases(entry["model_id"], index, False) for index in range(16)]
    if (
        original_plan["cases"] != expected
        or original_plan["baseline"] != baseline.receipt()
        or original_result["baseline"] != baseline.receipt()
        or original_plan["parameter_groups"]
        != {group: [name for name, _ in values] for group, values in groups.items()}
    ):
        raise ValueError("Original gradient case population or prior baseline changed")
    before = digest(model_execution_snapshot(model))
    binding = {
        "schema": SCHEMA,
        "model": entry,
        "runtime": runtime_identity(),
        "original_directory": str(original),
        "original_result_sha256": sha(original / "RESULTS.json"),
        "original_plan_sha256": sha(original / "PLAN.json"),
        "registry_sha256": sha(registry_path),
        "cases": expected,
        "baseline": baseline.receipt(),
        "coefficient": 1.0,
        "posthoc_new_estimator_declaration": True,
        "new_scientific_requests": 0,
        "parameter_groups": {
            group: [name for name, _ in values] for group, values in groups.items()
        },
    }
    write_json(output / "PLAN.json", binding)
    samples, rows = [], []
    for index, cases in enumerate(expected):
        old, new = original / f"batch-{index:03d}", output / f"batch-{index:03d}"
        new.mkdir()
        if (
            json.loads((old / "CASES.json").read_bytes()) != cases
            or json.loads((old / "BASELINE.json").read_bytes()) != baseline.receipt()
        ):
            raise ValueError("Original complete batch cases or baseline changed")
        original_rows = json.loads((old / "ROWS.json").read_bytes())
        if len(original_rows) != 5 or [row["case"] for row in original_rows] != cases:
            raise ValueError(
                "Missing, replaced or reordered original gradient requests"
            )
        replays, targets = [], []
        for case, row in zip(cases, original_rows, strict=True):
            episode = old / f"episode-{case['position']:02d}"
            if (
                row["failure"] is not None
                or row["case_id"] != identity(case)
                or sha(episode / "TRAJECTORY.json") != row["trajectory_sha256"]
                or sha(episode / "AUDIT_CLOSE.json") != row["audit_close_sha256"]
            ):
                raise ValueError("Original returned trajectory identity differs")
            data_path = original / "inputs" / f"source-{case['source_id']:03d}.pt"
            data_receipt = json.loads(data_path.with_suffix(".json").read_bytes())
            if sha(data_path) != data_receipt["sha256"]:
                raise ValueError("Original source/target packet bytes changed")
            data = torch.load(data_path, map_location="cpu", weights_only=True)
            if (
                data["source_id"] != case["source_id"]
                or data["namespace"] != case["namespace"]
                or tensor_digest(data["public"]) != data_receipt["public_sha256"]
                or tensor_digest(data["target"]) != data_receipt["target_sha256"]
            ):
                raise ValueError("Original source/target tensor identity changed")
            observer = RestorationObserver(
                data["target"], namespace=case["namespace"], source_id=case["source_id"]
            )
            replays.append(replay_sampled(model, data["public"], observer, episode))
            targets.append(data["target"])
        original_gradient = json.loads((old / "GRADIENTS.json").read_bytes())
        bound_batch = original_result["batches"][index]
        if (
            bound_batch["batch"] != index
            or bound_batch["status"] != "complete"
            or bound_batch["returned"] != 5
            or bound_batch["receipt"] != original_gradient
        ):
            raise ValueError(
                "Original gradient receipt is not bound to the frozen snapshot result"
            )
        if (
            sha(old / "RAW_CORE_GRADIENTS.pt")
            != original_gradient["raw_core_gradients_sha256"]
        ):
            raise ValueError("Original raw reference core gradients changed")
        vectors, receipt = gradients(
            model,
            groups,
            replays,
            targets,
            baseline,
            new / "RAW_CORE_GRADIENTS.pt",
            original_core_path=old / "RAW_CORE_GRADIENTS.pt",
        )
        if (
            receipt["reference_statistics"]
            != original_gradient["statistics"]["text_rb"]
        ):
            raise ValueError(
                "Replayed canonical reference statistics differ from the frozen actual result"
            )
        if digest(model_execution_snapshot(model)) != before:
            raise ValueError("Read-only replay changed the model or execution flags")
        write_json(new / "GRADIENTS.json", receipt)
        rows.append(
            {
                "batch": index,
                "original_rows_sha256": sha(old / "ROWS.json"),
                "original_gradient_receipt_sha256": sha(old / "GRADIENTS.json"),
                "new_gradient_receipt_sha256": sha(new / "GRADIENTS.json"),
                "replayed_requests": 5,
            }
        )
        samples.append(vectors)
        print(
            json.dumps(
                {
                    "event": "cv_replay_batch_complete",
                    "model_id": entry["model_id"],
                    "batch": index,
                }
            ),
            flush=True,
        )
    gram = gram_report(samples)
    write_json(output / "GRAM.json", gram)
    result = {
        "schema": SCHEMA,
        "status": "complete",
        "model_id": entry["model_id"],
        "posthoc_comparison": True,
        "complete_batches": 16,
        "replayed_original_requests": 80,
        "new_scientific_requests": 0,
        "optimizer_updates": 0,
        "gradient_clipping": False,
        "original_result_sha256": sha(original / "RESULTS.json"),
        "plan_sha256": sha(output / "PLAN.json"),
        "gram_sha256": sha(output / "GRAM.json"),
        "rows": rows,
        "all_original_text_rb_and_anchor_core_gradients_bitwise_equal": True,
        "model_unchanged": digest(model_execution_snapshot(model)) == before,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "same_objective_in_ideal_law_not_variance_dominance_proof": True,
    }
    write_json(output / "RESULTS.json", result)
    return result
