"""Source-bound A -> B -> C retention experiment with fresh post-seal evaluation.

This is a finite numeric mechanism study, not a language or production claim.
Every arm observes the task ID. All learning/search/selection MACs share a cap;
wall/CPU are measured separately, not asserted equal or converted into money.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from .retention import MacBudget, RetentionBank, choose_candidate, fit_budget
from .retention import validation_losses
from .retention_controls import Monolith, Retrieval, TASKS, panel
from .retention_next_use import qualify_next_use


LEARNERS = (
    "continued_factor",
    "replay_factor",
    "monolith",
    "fixed_experts",
    "adaptive_split",
)
LOOKUPS = ("exact_kv", "bm25", "nearest_record")


def write(root, name, value):
    with (root / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def source_hashes():
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }


def read_plan(path):
    raw = Path(path).read_bytes()
    plan = json.loads(raw)
    if plan["schema"] != "hepta.retention-continual-protocol.v1":
        raise ValueError("unknown continual experiment schema")
    if plan["phase"] not in ("development", "confirmation"):
        raise ValueError("explicit study phase required")
    if plan["conditions"] != ["shared", "conflict"] or plan["arms"] != list(
        LEARNERS + LOOKUPS
    ):
        raise ValueError("complete paired controls required")
    if plan.get("private_update_geometry", "factor") not in (
        "factor",
        "function_space_private",
    ):
        raise ValueError("unsupported private update geometry")
    seeds = plan["model_seeds"]
    if not 1 <= len(seeds) <= 8 or len(set(seeds)) != len(seeds):
        raise ValueError("one to eight independent model seeds required")
    for key, low, high in (
        ("width", 3, 128),
        ("train_rows", 8, 512),
        ("development_rows", 8, 512),
        ("confirmation_rows", 4, 2048),
        ("mac_per_phase", 10000, 10000000),
    ):
        if type(plan[key]) is not int or not low <= plan[key] <= high:
            raise ValueError(f"invalid bounded {key}")
    return plan, hashlib.sha256(raw).hexdigest()


def mse_metrics(prediction, targets, covered=None):
    covered = np.ones(len(targets), dtype=bool) if covered is None else covered
    return dict(
        rows=len(targets),
        answered=int(covered.sum()),
        coverage=float(covered.mean()),
        answered_mse=(
            float(np.mean((prediction[covered] - targets[covered]) ** 2))
            if covered.any()
            else None
        ),
        zero_filled_mse=float(np.mean((prediction - targets) ** 2)),
    )


def phase_fit(model, arm, task, train, development, plan):
    budget = MacBudget(plan["mac_per_phase"])
    factor = model.head(task)
    per_validation = sum(
        len(x)
        * (factor.first.size + (0 if factor.second is None else factor.second.size))
        for x, _ in development.values()
    )
    candidates, fits, gate = [], [], None
    can_split = arm == "adaptive_split" and len(train) > 1
    isolated = model.split(task) if can_split else None
    attempts = 2 if isolated is not None else 1
    evaluations = attempts + 1 if arm == "adaptive_split" else 1
    allocation = (budget.limit - evaluations * per_validation) // attempts
    if allocation <= 0:
        raise ValueError("phase cannot afford its selection evaluations")
    schedule = (task,) + tuple(t for t in train if t != task)
    for name, initial in (("shared", model), ("split", isolated)):
        if initial is None:
            continue
        replay = arm in ("replay_factor", "adaptive_split") and name == "shared"
        sub_budget = MacBudget(int(allocation))
        update_tasks = schedule if replay else (task,)
        private = isinstance(initial, RetentionBank) and all(
            initial.groups[initial._group(t)].config["task_ids"] == [t]
            for t in update_tasks
        )
        geometry = (
            plan.get("private_update_geometry", "factor") if private else "factor"
        )
        candidate, receipt = fit_budget(
            initial,
            train,
            update_tasks,
            sub_budget,
            rate=plan["learning_rate"],
            geometry=geometry,
        )
        budget.charge("training", sub_budget.used)
        candidates.append((name, candidate))
        fits.append(
            dict(
                name=name,
                before_digest=initial.digest,
                after_digest=candidate.digest,
                receipt=receipt,
            )
        )
    if arm == "adaptive_split":
        selected, gate = choose_candidate(
            model,
            candidates,
            development,
            budget,
            current_task=task,
            retention_tolerance=plan["retention_tolerance"],
            parameter_price=plan["parameter_price"],
        )
    else:
        selected = candidates[0][1]
        gate = dict(
            losses=validation_losses(selected, development, budget),
            selection="fixed organization; no validation selection",
        )
    if selected.parameters > 3 * plan["width"] + 6:
        raise RuntimeError("deployed parameter envelope exceeded")
    return (
        selected,
        candidates,
        dict(
            fits=fits,
            gate=gate,
            mac=budget.counts,
            mac_used=budget.used,
            mac_cap=budget.limit,
        ),
    )


def train_case(root, plan, plan_digest, seed, condition, arm, archived):
    directory = root / f"{seed}-{condition}-{arm}"
    directory.mkdir()
    width = plan["width"]
    model = (
        Monolith(width, TASKS[:1])
        if arm == "monolith"
        else RetentionBank(
            width, 1, TASKS[:1], seed, "experts" if arm == "fixed_experts" else "shared"
        )
    )
    initial_digest = model.digest
    train, development, selected = {}, {}, []
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    for phase, task in enumerate(TASKS, 1):
        registration = None
        if task not in model.tasks:
            before = model.digest
            model = model.register_task(
                task,
                owner_task=model.tasks[0],
                layout="separate" if arm == "fixed_experts" else "shared",
            )
            registration = dict(
                observed_context=task,
                before_digest=before,
                registered_digest=model.digest,
                source="explicit public context; no target-driven routing",
            )
        for role, target in (("train", train), ("development", development)):
            data = archived[(seed, condition, task, role)]
            target[task] = data["features"], data["targets"]
        parent_digest = model.digest
        model, candidates, record = phase_fit(
            model, arm, task, train, development, plan
        )
        phase_root = directory / f"phase-{task}"
        phase_root.mkdir()
        attempts = []
        for name, candidate in candidates:
            digest = candidate.checkpoint(
                phase_root / f"candidate-{name}", cursor=phase, plan_sha256=plan_digest
            )
            attempts.append(
                dict(name=name, model_digest=candidate.digest, checkpoint_sha256=digest)
            )
        checkpoint = model.checkpoint(
            phase_root / "model", cursor=phase, plan_sha256=plan_digest
        )
        record.update(
            parent_digest=parent_digest,
            selected_digest=model.digest,
            context_registration=registration,
            parameter_count=model.parameters,
            candidates=attempts,
            selected_checkpoint_sha256=checkpoint,
            kind="monolith" if arm == "monolith" else "factor",
            task=task,
            phase=phase,
        )
        write(phase_root, "TRAINING.json", record)
        selected.append(record)
    return dict(
        seed=seed,
        condition=condition,
        arm=arm,
        directory=directory.name,
        initial_digest=initial_digest,
        selected=selected,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
    )


def evaluate_case(root, case, plan, plan_digest, fresh, archived):
    panels, predictions, next_use = [], {}, None
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    directory = root / case["directory"]
    for phase, record in enumerate(case["selected"], 1):
        phase_root = directory / f"phase-{record['task']}"
        cls = Monolith if record["kind"] == "monolith" else RetentionBank
        model, cursor = cls.restore(
            phase_root / "model",
            manifest_sha256=record["selected_checkpoint_sha256"],
            plan_sha256=plan_digest,
        )
        if cursor != phase or model.digest != record["selected_digest"]:
            raise RuntimeError("sealed selected model changed before confirmation")
        for task in TASKS[:phase]:
            for role, data in (
                ("confirmation", fresh[(case["seed"], case["condition"], task)]),
                (
                    "retained_train_keys",
                    archived[(case["seed"], case["condition"], task, "train")],
                ),
            ):
                predicted = model.head(task).predict(data["features"])
                predictions[f"phase{phase}-{task}-{role}"] = predicted
                panels.append(
                    dict(
                        phase=phase,
                        task=task,
                        role=role,
                        metrics=mse_metrics(predicted, data["targets"]),
                    )
                )
        if phase == 3:
            inputs = {
                t: fresh[(case["seed"], case["condition"], t)]["features"][:4]
                for t in TASKS
            }
            next_use = qualify_next_use(
                phase_root,
                model,
                dict(
                    kind=record["kind"],
                    checkpoint="model",
                    checkpoint_sha256=record["selected_checkpoint_sha256"],
                    plan_sha256=plan_digest,
                    model_digest=model.digest,
                    identity=case["directory"],
                ),
                inputs,
            )
    with (directory / "PREDICTIONS.npz").open("xb") as stream:
        np.savez_compressed(stream, **predictions)
    return dict(
        **case,
        evaluation=panels,
        next_use=next_use,
        evaluation_wall_ns=time.perf_counter_ns() - started,
        evaluation_parent_cpu_ns=time.process_time_ns() - cpu,
    )


def evaluate_lookup(seed, condition, method, archived, fresh):
    model, results = Retrieval(method), []
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    for phase, task in enumerate(TASKS, 1):
        model.admit(archived[(seed, condition, task, "train")])
        for old in TASKS[:phase]:
            for role, data in (
                ("confirmation", fresh[(seed, condition, old)]),
                ("retained_train_keys", archived[(seed, condition, old, "train")]),
            ):
                prediction, covered = model.predict(data)
                results.append(
                    dict(
                        phase=phase,
                        task=old,
                        role=role,
                        metrics=mse_metrics(prediction, data["targets"], covered),
                    )
                )
    return dict(
        seed=seed,
        condition=condition,
        arm=method,
        evaluation=results,
        stored_bytes=model.stored_bytes,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
    )


def run(plan_path, output):
    plan, digest = read_plan(plan_path)
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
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
            original_plan_sha256=digest,
            source_sha256=sources,
            python=platform.python_version(),
            numpy=np.__version__,
            platform=platform.platform(),
        ),
    )
    try:
        archived, raw, cases = {}, {}, []
        for seed in plan["model_seeds"]:
            for condition in plan["conditions"]:
                for task in TASKS:
                    for role in ("train", "development"):
                        data = panel(
                            seed,
                            condition,
                            task,
                            role,
                            rows=plan[f"{role}_rows"],
                            width=plan["width"],
                        )
                        archived[(seed, condition, task, role)] = data
                        name = f"{seed}-{condition}-{task}-{role}"
                        raw[name + "-features"], raw[name + "-targets"] = (
                            data["features"],
                            data["targets"],
                        )
                        raw[name + "-keys"] = np.asarray(data["keys"])
                for arm in LEARNERS:
                    cases.append(
                        train_case(root, plan, digest, seed, condition, arm, archived)
                    )
        with (root / "TRAIN_DEVELOPMENT.npz").open("xb") as stream:
            np.savez_compressed(stream, **raw)
        write(
            root,
            "SEALED_MODELS.json",
            dict(
                cases=cases, source_sha256=source_hashes(), confirmation_generated=False
            ),
        )
        # Confirmation is generated only after every candidate and selection is sealed.
        fresh, raw = {}, {}
        for seed in plan["model_seeds"]:
            for condition in plan["conditions"]:
                for task in TASKS:
                    data = panel(
                        seed,
                        condition,
                        task,
                        "confirmation",
                        rows=plan["confirmation_rows"],
                        width=plan["width"],
                    )
                    fresh[(seed, condition, task)] = data
                    name = f"{seed}-{condition}-{task}"
                    raw[name + "-features"], raw[name + "-targets"] = (
                        data["features"],
                        data["targets"],
                    )
                    raw[name + "-keys"] = np.asarray(data["keys"])
        with (root / "CONFIRMATION.npz").open("xb") as stream:
            np.savez_compressed(stream, **raw)
        results = [
            evaluate_case(root, case, plan, digest, fresh, archived) for case in cases
        ]
        lookups = [
            evaluate_lookup(s, c, a, archived, fresh)
            for s in plan["model_seeds"]
            for c in plan["conditions"]
            for a in LOOKUPS
        ]
        if sources != source_hashes():
            raise RuntimeError("study source bytes changed during execution")
        result = dict(
            schema="hepta.retention-continual-result.v1",
            phase=plan["phase"],
            status="COMPLETED_NUMERIC_MECHANISM_ONLY",
            models=results,
            retrieval=lookups,
            independent_model_seeds=len(plan["model_seeds"]),
            independent_confirmation_rows_per_seed_condition_task=plan[
                "confirmation_rows"
            ],
            real_source_confirmation=False,
            scientific_generalization=False,
            production_adoption=False,
            optimizer="plain full-batch SGD; no hidden moments",
            parent_process_cpu_ns=time.process_time_ns() - cpu,
            wall_ns=time.perf_counter_ns() - started,
            energy_joules=None,
            cost_scope="after imports through evaluation; includes search, rejected candidates, checkpoint IO and cold-child wall; parent CPU excludes child CPU; excludes final result serialization",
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
            retrieval_arms=len(lookups),
            wall_seconds=result["wall_ns"] / 1e9,
        )
    except Exception:
        write(
            root,
            "FAILED.json",
            dict(
                status="FAILED_OR_INCOMPLETE",
                traceback=traceback.format_exc(),
                wall_ns=time.perf_counter_ns() - started,
            ),
        )
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    print(json.dumps(run(arguments.plan, arguments.output), allow_nan=False))
