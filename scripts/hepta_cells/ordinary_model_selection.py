"""Ordinary constrained model selection on the identical archived proposals.

This control has no cell identity, differentiation or runtime mechanism. Models
only supply predictions, parameter counts and content digests. Replaying the same
proposals is not an additional independent training run or a new confirmation set.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from .retention import MacBudget, RetentionBank, validation_losses


def select_model(
    incumbent,
    proposals,
    development,
    budget,
    *,
    current_task,
    retention_tolerance,
    parameter_price,
):
    models = [incumbent] + [model for _, model in proposals]
    tasks = tuple(development)
    errors = np.array(
        [
            [
                validation_losses(model, {task: development[task]}, budget)[task]
                for task in tasks
            ]
            for model in models
        ]
    )
    old = [i for i, task in enumerate(tasks) if task != current_task]
    feasible = np.all(errors[:, old] <= errors[0, old] + retention_tolerance, axis=1)
    counts = np.array([m.parameters for m in models])
    scores = errors.mean(axis=1) + parameter_price * np.maximum(counts - counts[0], 0)
    scores[~feasible | ~np.isfinite(scores)] = np.inf
    index = int(np.argmin(scores))
    return models[index], dict(
        selected_index=index,
        losses=errors.tolist(),
        scores=scores.tolist(),
        admissible=feasible.tolist(),
        names=["incumbent"] + [n for n, _ in proposals],
    )


def replay_archived(directory, output):
    root, target = Path(directory), Path(output)
    manifest = json.loads((root / "MANIFEST.json").read_text())

    def read_json(path):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest[str(path.relative_to(root))]:
            raise ValueError("original archived record changed")
        return json.loads(raw)

    protocol, sealed = (
        read_json(root / "PROTOCOL.json"),
        read_json(root / "SEALED_MODELS.json"),
    )
    plan, plan_digest = protocol["protocol"], protocol["plan_sha256"]
    started, cpu, rows = time.perf_counter_ns(), time.process_time_ns(), []
    for case in sealed["cases"]:
        if case["arm"] != "adaptive_shared_private":
            continue
        panel = root / f"{case['seed']}-{case['condition']}-TRAIN_DEVELOPMENT.npz"
        if hashlib.sha256(panel.read_bytes()).hexdigest() != manifest[panel.name]:
            raise ValueError("original development arrays changed")
        with np.load(panel, allow_pickle=False) as data:
            for phase, task in enumerate(("B", "C"), 1):
                previous, current = case["phases"][phase - 1], case["phases"][phase]
                case_root = root / case["directory"]
                parent, _ = RetentionBank.restore(
                    case_root / f"phase-{previous['phase']}/model",
                    manifest_sha256=previous["checkpoint_sha256"],
                    plan_sha256=plan_digest,
                )
                incumbent = parent.register_task(task, owner_task="A0")
                proposals = []
                for fit in current["fits"]:
                    name = fit["organization"]
                    model, _ = RetentionBank.restore(
                        case_root / f"phase-{task}/candidate-{name}",
                        manifest_sha256=fit["checkpoint_sha256"],
                        plan_sha256=plan_digest,
                    )
                    proposals.append((name, model))
                development = {
                    t: (
                        data[f"{t}-development-features"],
                        data[f"{t}-development-targets"],
                    )
                    for t in incumbent.tasks
                }
                budget = MacBudget(current["dense_mac_cap"])
                budget.charge("training", current["dense_mac"]["training"])
                selected, receipt = select_model(
                    incumbent,
                    proposals,
                    development,
                    budget,
                    current_task=task,
                    retention_tolerance=plan["retention_tolerance"],
                    parameter_price=plan["parameter_price"],
                )
                rows.append(
                    dict(
                        seed=case["seed"],
                        condition=case["condition"],
                        phase=task,
                        selected_digest=selected.digest,
                        original_selected_digest=current["model_digest"],
                        digest_equal=selected.digest == current["model_digest"],
                        charged_dense_mac=budget.counts,
                        original_dense_mac=current["dense_mac"],
                        identical_arithmetic_charge=budget.counts
                        == current["dense_mac"],
                        selection=receipt,
                    )
                )
    result = dict(
        schema="hepta.ordinary-selection-control.v1",
        comparisons=rows,
        matching_selections=sum(r["digest_equal"] for r in rows),
        comparisons_count=len(rows),
        matching_costs=sum(r["identical_arithmetic_charge"] for r in rows),
        status="POSTHOC_IDENTICAL_PROPOSAL_CONTROL",
        independent_training_runs=0,
        original_manifest_sha256=hashlib.sha256(
            (root / "MANIFEST.json").read_bytes()
        ).hexdigest(),
        control_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        confirmation_labels_read=False,
        original_proposal_training_reexecuted=False,
        original_proposal_training_cost_charged=True,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
    )
    with target.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    return {
        k: result[k]
        for k in (
            "matching_selections",
            "comparisons_count",
            "matching_costs",
            "status",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(replay_archived(args.evidence, args.output)))
