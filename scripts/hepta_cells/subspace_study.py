"""Sealed sample-limited shared/private transfer with an exact low-rank control."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from .retention import MacBudget, RetentionBank, choose_candidate, validation_losses
from .retention_controls import Monolith
from .retention_next_use import qualify_next_use
from .retention_study import source_hashes, write
from .subspace_retention import (
    fit_new_context,
    learned_prior,
    product,
    synthetic_curriculum,
)


ARMS = ("fixed_learned_rank2", "private_minimum_norm", "adaptive_shared_private")


def read_plan(path):
    raw = Path(path).read_bytes()
    plan = json.loads(raw)
    if plan["schema"] != "hepta.sample-limited-transfer.v1" or plan["phase"] not in (
        "development",
        "confirmation",
    ):
        raise ValueError("explicit finite transfer study required")
    if plan["arms"] != list(ARMS) or plan["conditions"] != [
        "shared",
        "conflict",
        "mixed",
    ]:
        raise ValueError("matched controls and all source families required")
    if not 1 <= len(plan["model_seeds"]) <= 16 or len(set(plan["model_seeds"])) != len(
        plan["model_seeds"]
    ):
        raise ValueError("bounded distinct independent seed groups required")
    for key, low, high in (
        ("width", 4, 128),
        ("old_rows", 8, 512),
        ("new_rows", 4, 64),
        ("development_rows", 8, 256),
        ("confirmation_rows", 4, 512),
        ("mac_per_phase", 100000, 10000000),
    ):
        if type(plan[key]) is not int or not low <= plan[key] <= high:
            raise ValueError(f"bounded {key} required")
    if plan["old_rows"] <= plan["width"] or not 3 < plan["new_rows"] < plan["width"]:
        raise ValueError(
            "overdetermined old tasks and sample-limited new tasks required"
        )
    return plan, hashlib.sha256(raw).hexdigest()


def generate(plan, seed, condition, splits):
    return synthetic_curriculum(
        seed,
        condition,
        splits=splits,
        **{
            k: plan[k]
            for k in (
                "width",
                "old_rows",
                "new_rows",
                "development_rows",
                "confirmation_rows",
                "noise",
            )
        },
    )


def save_panels(path, data):
    with path.open("xb") as stream:
        np.savez_compressed(
            stream,
            **{
                f"{task}-{role}-{field}": value[field]
                for (task, role), value in data.items()
                for field in ("features", "targets", "clean_targets")
            },
        )


def train_case(root, plan, plan_digest, seed, condition, arm, data):
    directory = root / f"{seed}-{condition}-{arm}"
    directory.mkdir()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    budget = MacBudget(plan["mac_per_phase"])
    old = {
        t: (data[t, "train"]["features"], data[t, "train"]["targets"])
        for t in ("A0", "A1")
    }
    model, fit = learned_prior(old, seed, budget)
    phase_root = directory / "phase-A"
    phase_root.mkdir()
    pin = model.checkpoint(phase_root / "model", cursor=1, plan_sha256=plan_digest)
    phases = [
        dict(
            phase="A",
            checkpoint_sha256=pin,
            model_digest=model.digest,
            fit=fit,
            parameter_count=model.parameters,
            dense_mac=budget.counts,
            dense_mac_used=budget.used,
            dense_mac_cap=budget.limit,
        )
    ]
    write(phase_root, "TRAINING.json", phases[-1])
    for cursor, task in enumerate(("B", "C"), 2):
        phase_root = directory / f"phase-{task}"
        phase_root.mkdir()
        budget, candidates, fits = MacBudget(plan["mac_per_phase"]), [], []
        choices = (
            ("shared", "private")
            if arm == "adaptive_shared_private"
            else ("shared" if arm == "fixed_learned_rank2" else "private",)
        )
        for organization in choices:
            sample = data[task, "train"]
            candidate, receipt = fit_new_context(
                model,
                task,
                sample["features"],
                sample["targets"],
                budget,
                organization=organization,
            )
            candidate_pin = candidate.checkpoint(
                phase_root / f"candidate-{organization}",
                cursor=cursor,
                plan_sha256=plan_digest,
            )
            candidates.append((organization, candidate))
            fits.append(dict(**receipt, checkpoint_sha256=candidate_pin))
        validation = {
            t: (data[t, "development"]["features"], data[t, "development"]["targets"])
            for t in model.tasks + (task,)
        }
        if arm == "adaptive_shared_private":
            incumbent = model.register_task(task, owner_task="A0")
            selected, gate = choose_candidate(
                incumbent,
                candidates,
                validation,
                budget,
                current_task=task,
                retention_tolerance=plan["retention_tolerance"],
                parameter_price=plan["parameter_price"],
            )
            selected_name = next(
                (name for name, value in candidates if value.digest == selected.digest),
                "untrained_incumbent",
            )
        else:
            selected_name, selected = candidates[0]
            gate = dict(
                losses=validation_losses(selected, validation, budget),
                selection="fixed policy; no development selection",
            )
        model = selected
        if model.parameters > 4 * plan["width"] + 12:
            raise RuntimeError("common deployed parameter envelope exceeded")
        pin = model.checkpoint(
            phase_root / "model", cursor=cursor, plan_sha256=plan_digest
        )
        phases.append(
            dict(
                phase=task,
                checkpoint_sha256=pin,
                model_digest=model.digest,
                selected=selected_name,
                fits=fits,
                gate=gate,
                parameter_count=model.parameters,
                dense_mac=budget.counts,
                dense_mac_used=budget.used,
                dense_mac_cap=budget.limit,
            )
        )
        write(phase_root, "TRAINING.json", phases[-1])
    return dict(
        seed=seed,
        condition=condition,
        arm=arm,
        directory=directory.name,
        phases=phases,
        training_wall_ns=time.perf_counter_ns() - started,
        training_parent_cpu_ns=time.process_time_ns() - cpu,
    )


def evaluate(root, case, plan, plan_digest, data, oracle):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    directory = root / case["directory"]
    final, _ = RetentionBank.restore(
        directory / "phase-C/model",
        manifest_sha256=case["phases"][-1]["checkpoint_sha256"],
        plan_sha256=plan_digest,
    )
    initial, _ = RetentionBank.restore(
        directory / "phase-A/model",
        manifest_sha256=case["phases"][0]["checkpoint_sha256"],
        plan_sha256=plan_digest,
    )
    evaluation, predictions, eval_mac, preservation = {}, {}, 0, {}
    basis = initial.groups[0].first[0]
    for task in final.tasks:
        sample = data[task, "confirmation"]
        head = final.head(task)
        predicted = head.predict(sample["features"])
        eval_mac += len(predicted) * (head.first.size + head.second.size)
        predictions[task] = predicted
        evaluation[task] = dict(
            clean_mse=float(np.mean((predicted - sample["clean_targets"]) ** 2)),
            observed_mse=float(np.mean((predicted - sample["targets"]) ** 2)),
        )
        if task.startswith("A"):
            before = initial.head(task).predict(sample["features"])
            eval_mac += len(before) * (
                initial.head(task).first.size + initial.head(task).second.size
            )
            preservation[task] = bool(np.array_equal(before, predicted))
        else:
            law = oracle["laws"][task]
            tau2 = float(np.sum((law - basis @ (basis.T @ law)) ** 2))
            expected = tau2 + (plan["noise"] ** 2 + tau2) * 2 / (plan["new_rows"] - 3)
            evaluation[task].update(
                learned_basis_residual_squared=tau2,
                projected_ols_expected_clean_mse=expected,
                theoretical_scope="conditional on frozen observed old-task basis; applies to projected OLS, not private selection",
            )
    # A function-matched dense serving control is derived, not counted as another independent model.
    dense, materialization = (
        Monolith(plan["width"], final.tasks),
        MacBudget(plan["mac_per_phase"]),
    )
    for index, task in enumerate(final.tasks):
        head = final.head(task)
        dense.weights[:, index : index + 1] = product(
            head.first, head.second, materialization
        )
        dense.bias[index] = head.bias[0]
    maximum_difference = max(
        float(
            np.max(
                np.abs(
                    dense.head(t).predict(data[t, "confirmation"]["features"])
                    - predictions[t]
                )
            )
        )
        for t in final.tasks
    )
    dense_forward_mac = sum(
        len(data[t, "confirmation"]["features"]) * plan["width"] for t in final.tasks
    )
    with (directory / "CONFIRMATION_PREDICTIONS.npz").open("xb") as stream:
        np.savez_compressed(stream, **predictions)
    next_use = qualify_next_use(
        directory / "phase-C",
        final,
        dict(
            kind="factor",
            checkpoint="model",
            checkpoint_sha256=case["phases"][-1]["checkpoint_sha256"],
            plan_sha256=plan_digest,
            model_digest=final.digest,
            identity=case["directory"],
        ),
        {t: data[t, "confirmation"]["features"][:4] for t in final.tasks},
    )
    return dict(
        **case,
        evaluation=evaluation,
        old_function_preserved=preservation,
        next_use=next_use,
        confirmation_dense_mac=eval_mac,
        dense_function_matched_control=dict(
            maximum_prediction_difference=maximum_difference,
            parameters=dense.parameters,
            materialization_mac=materialization.used,
            confirmation_forward_mac=dense_forward_mac,
            parameter_payload_bytes=dense.weights.nbytes + dense.bias.nbytes,
            independent_training_run=False,
            meaning="same selected functions stored densely; no claim of algorithmic superiority",
        ),
        evaluation_wall_ns=time.perf_counter_ns() - started,
        evaluation_parent_cpu_ns=time.process_time_ns() - cpu,
    )


def run(plan_path, output):
    plan, digest = read_plan(plan_path)
    root = Path(output)
    root.mkdir(exist_ok=False)
    started, cpu, sources = (
        time.perf_counter_ns(),
        time.process_time_ns(),
        source_hashes(),
    )
    write(
        root,
        "PROTOCOL.json",
        dict(
            protocol=plan,
            plan_sha256=digest,
            source_sha256=sources,
            python=platform.python_version(),
            numpy=np.__version__,
            scope="synthetic sample-limited mechanism only",
        ),
    )
    try:
        cases = []
        for seed in plan["model_seeds"]:
            for condition in plan["conditions"]:
                data, _ = generate(plan, seed, condition, ("train", "development"))
                save_panels(root / f"{seed}-{condition}-TRAIN_DEVELOPMENT.npz", data)
                for arm in ARMS:
                    cases.append(
                        train_case(root, plan, digest, seed, condition, arm, data)
                    )
        write(
            root, "SEALED_MODELS.json", dict(cases=cases, confirmation_generated=False)
        )
        results = []
        for seed in plan["model_seeds"]:
            for condition in plan["conditions"]:
                fresh, oracle = generate(plan, seed, condition, ("confirmation",))
                save_panels(root / f"{seed}-{condition}-CONFIRMATION.npz", fresh)
                for case in cases:
                    if (case["seed"], case["condition"]) == (seed, condition):
                        results.append(
                            evaluate(root, case, plan, digest, fresh, oracle)
                        )
        if source_hashes() != sources:
            raise RuntimeError("study source changed during execution")
        result = dict(
            schema="hepta.sample-limited-transfer-result.v1",
            phase=plan["phase"],
            status="COMPLETED_SYNTHETIC_TRANSFER_ONLY",
            independent_seed_groups=len(plan["model_seeds"]),
            models=results,
            real_model_features=False,
            native_runtime_adoption=False,
            wall_ns=time.perf_counter_ns() - started,
            parent_cpu_ns=time.process_time_ns() - cpu,
            cost_scope="all learner fitting, selection, checkpoint IO, confirmation and diagnostic dense materialization; parent CPU excludes cold-child CPU; source generation included in campaign total; energy not measured",
        )
        write(root, "RESULT.json", result)
        write(
            root,
            "MANIFEST.json",
            {
                str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(root.rglob("*"))
                if p.is_file()
            },
        )
        return dict(
            status=result["status"],
            models=len(results),
            wall_seconds=result["wall_ns"] / 1e9,
        )
    except Exception:
        write(
            root,
            "FAILED.json",
            dict(status="FAILED_OR_INCOMPLETE", traceback=traceback.format_exc()),
        )
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    print(json.dumps(run(arguments.plan, arguments.output), allow_nan=False))
