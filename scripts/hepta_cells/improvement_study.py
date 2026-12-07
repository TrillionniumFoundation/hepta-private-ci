"""Two finite outer optimization rounds, with an equal-budget ordinary search."""

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from .improvement_program import Program, apply_program, mutations, panel, predicted
from .retention import MacBudget, RetentionBank
from .retention_next_use import qualify_next_use
from .retention_study import source_hashes, write
from .subspace_retention import learned_prior


def read_plan(path):
    raw = Path(path).read_bytes()
    plan = json.loads(raw)
    if plan["schema"] != "hepta.finite-improvement-study.v1":
        raise ValueError("explicit finite improvement study required")
    groups = [
        plan[k]
        for k in ("meta_training_seeds", "meta_validation_seeds", "confirmation_seeds")
    ]
    if any(not 1 <= len(s) <= 8 or len(set(s)) != len(s) for s in groups):
        raise ValueError("bounded distinct seed groups required")
    if len(set(sum(groups, []))) != sum(map(len, groups)):
        raise ValueError("outer roles must not share source seeds")
    if plan["confirmation_families"] != [
        "correlated_gaussian",
        "student_t5",
        "rademacher",
    ]:
        raise ValueError("all three unseen source families required")
    if not 16 < plan["width"] <= 64 or not plan["width"] < plan["old_rows"] <= 128:
        raise ValueError("bounded sample-limited geometry required")
    if (
        plan["new_rows"] != 16
        or plan["development_rows"] != 128
        or not 4 <= plan["fitness_rows"] <= 512
    ):
        raise ValueError("fixed mutation allocations and bounded outer panels required")
    if not 100000 <= plan["inner_mac_cap"] <= 10000000:
        raise ValueError("bounded common inner budget required")
    return plan, hashlib.sha256(raw).hexdigest()


def draw(plan, seed, family, residual, role, partition):
    return panel(
        seed,
        family,
        residual,
        role,
        partition=partition,
        **{
            key: plan[key]
            for key in (
                "width",
                "old_rows",
                "new_rows",
                "development_rows",
                "fitness_rows",
                "noise",
            )
        },
    )


def prepare(root, plan, digest, partition):
    """Build identical initial systems and inner observations; no outer labels yet."""
    directory = root / partition
    directory.mkdir()
    records = []
    for index, seed in enumerate(plan[partition + "_seeds"]):
        families = (
            plan["confirmation_families"]
            if partition == "confirmation"
            else ["gaussian"]
        )
        residuals = (
            [
                plan["confirmation_residuals"][
                    index % len(plan["confirmation_residuals"])
                ]
            ]
            if partition == "confirmation"
            else plan["meta_residuals"]
        )
        for family in families:
            for residual in residuals:
                path = directory / f"{seed}-{family}-{residual}"
                path.mkdir()
                data = {
                    role: draw(plan, seed, family, residual, role, partition)
                    for role in ("train", "development")
                }
                with (path / "INNER_OBSERVATIONS.npz").open("xb") as stream:
                    np.savez_compressed(
                        stream,
                        **{
                            f"{role}-{task}-{field}": row[field]
                            for role, tasks in data.items()
                            for task, row in tasks.items()
                            for field in ("features", "targets")
                        },
                    )
                budget = MacBudget(plan["inner_mac_cap"])
                initial, fit = learned_prior(
                    {
                        t: (data["train"][t]["features"], data["train"][t]["targets"])
                        for t in ("A0", "A1")
                    },
                    seed,
                    budget,
                )
                checkpoint = initial.checkpoint(
                    path / "initial", cursor=2, plan_sha256=digest
                )
                record = dict(
                    seed=seed,
                    family=family,
                    residual=residual,
                    partition=partition,
                    directory=str(path.relative_to(root)),
                    initial_digest=initial.digest,
                    initial_checkpoint_sha256=checkpoint,
                    initialization_dense_mac=budget.used,
                    initial_fit=fit,
                )
                write(path, "INITIAL.json", record)
                records.append(
                    dict(record=record, path=path, initial=initial, data=data)
                )
    return records


def outer_panels(corpus, plan):
    for case in corpus:
        row = case["record"]
        fresh = draw(
            plan,
            row["seed"],
            row["family"],
            row["residual"],
            "fitness",
            row["partition"],
        )
        with (case["path"] / "OUTER_OBSERVATIONS.npz").open("xb") as stream:
            np.savez_compressed(
                stream,
                **{
                    f"{task}-{field}": value[field]
                    for task, value in fresh.items()
                    for field in ("features", "targets", "clean_targets")
                },
            )
        case["fitness"] = fresh


def fit(case, label, program, plan, digest):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    path = case["path"] / label
    path.mkdir()
    data, budget = case["data"], MacBudget(plan["inner_mac_cap"])
    model, proposals, receipt = apply_program(
        case["initial"],
        (data["train"]["B"]["features"], data["train"]["B"]["targets"]),
        (data["development"]["B"]["features"], data["development"]["B"]["targets"]),
        program,
        budget,
        parameter_price=plan["parameter_price"],
    )
    if any(value.parameters > 3 * plan["width"] + 8 for _, value in proposals):
        raise RuntimeError("common deployed parameter envelope exceeded")
    for name, proposal in proposals:
        proposal.checkpoint(path / ("proposal-" + name), cursor=3, plan_sha256=digest)
    checkpoint = model.checkpoint(path / "model", cursor=3, plan_sha256=digest)
    receipt.update(
        checkpoint_sha256=checkpoint,
        program=asdict(program),
        label=label,
        directory=str(path),
        fit_and_checkpoint_wall_ns=time.perf_counter_ns() - started,
        fit_and_checkpoint_cpu_ns=time.process_time_ns() - cpu,
    )
    write(path, "FIT.json", receipt)
    return model, receipt


def score(case, model, fit_record, plan, digest, *, cold=False):
    budget, metrics, kept = MacBudget(10**9), {}, {}
    for task, row in case["fitness"].items():
        prediction = predicted(model, task, row["features"], budget, kind="validation")
        metrics[task] = dict(
            observed_mse=float(np.mean((prediction - row["targets"]) ** 2)),
            clean_mse=float(np.mean((prediction - row["clean_targets"]) ** 2)),
        )
        if task in case["initial"].tasks:
            before = predicted(
                case["initial"], task, row["features"], budget, kind="validation"
            )
            kept[task] = bool(np.array_equal(before, prediction))
    if not all(kept.values()):
        raise RuntimeError("a candidate changed an old function")
    next_use = None
    if cold:
        next_use = qualify_next_use(
            Path(fit_record["directory"]),
            model,
            dict(
                kind="factor",
                checkpoint="model",
                checkpoint_sha256=fit_record["checkpoint_sha256"],
                plan_sha256=digest,
                model_digest=model.digest,
                identity=hashlib.sha256(
                    (case["record"]["directory"] + ":" + fit_record["label"]).encode()
                ).hexdigest(),
            ),
            {t: r["features"][:4] for t, r in case["fitness"].items()},
        )
    return dict(
        **case["record"],
        fit=fit_record,
        metrics=metrics,
        old_function_preserved=kept,
        outer_evaluation_dense_mac=budget.used,
        next_use=next_use,
    )


def evaluate_program(corpus, label, program, plan, digest):
    started, cpu, records = time.perf_counter_ns(), time.process_time_ns(), []
    for case in corpus:
        model, receipt = fit(case, label, program, plan, digest)
        records.append(score(case, model, receipt, plan, digest))
    return dict(
        label=label,
        program=asdict(program),
        program_digest=program.digest,
        cases=records,
        observed_mse=float(
            np.mean([r["metrics"]["B"]["observed_mse"] for r in records])
        ),
        adaptation_dense_mac=sum(r["fit"]["dense_mac_used"] for r in records),
        outer_evaluation_dense_mac=sum(
            r["outer_evaluation_dense_mac"] for r in records
        ),
        wall_ns=time.perf_counter_ns() - started,
        parent_cpu_ns=time.process_time_ns() - cpu,
    )


def select(records, reference, plan, *, ordinary=False):
    baseline = np.array([r["metrics"]["B"]["observed_mse"] for r in reference["cases"]])
    errors = np.array(
        [[r["metrics"]["B"]["observed_mse"] for r in row["cases"]] for row in records]
    )
    admissible = (
        errors.mean(axis=1) <= baseline.mean() + plan["mean_noninferiority"]
    ) & np.all(errors <= baseline + plan["case_noninferiority"], axis=1)
    costs = np.array([row["adaptation_dense_mac"] for row in records])
    if ordinary:
        # Ordinary constrained finite search sees the identical loss/cost matrix.
        order = np.lexsort(
            (
                np.array([r["program_digest"] for r in records]),
                errors.mean(axis=1),
                costs,
            )
        )
        index = next(int(i) for i in order if admissible[i])
    else:
        index = min(
            (i for i, allowed in enumerate(admissible) if allowed),
            key=lambda i: (
                int(costs[i]),
                float(errors[i].mean()),
                records[i]["program_digest"],
            ),
        )
    return records[index], dict(
        selected_digest=records[index]["program_digest"],
        candidates=[
            dict(
                digest=row["program_digest"],
                admissible=bool(admissible[i]),
                mean_mse=float(errors[i].mean()),
                adaptation_dense_mac=int(costs[i]),
            )
            for i, row in enumerate(records)
        ],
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
            plan=plan,
            plan_sha256=digest,
            source_sha256=sources,
            python=platform.python_version(),
            numpy=np.__version__,
            confirmation_generated=False,
        ),
    )
    try:
        training = prepare(root, plan, digest, "meta_training")
        outer_panels(training, plan)
        baseline = evaluate_program(training, "evolution-0", Program(), plan, digest)
        records, lineage, generations = [baseline], [], [baseline]
        for generation in (1, 2):
            parent = generations[-1]
            for program in mutations(Program(**parent["program"]), generation):
                records.append(
                    evaluate_program(
                        training,
                        "evolution-" + str(len(records)),
                        program,
                        plan,
                        digest,
                    )
                )
            child, selection = select(records, baseline, plan)
            lineage.append(
                dict(
                    generation=generation, parent=parent["program_digest"], **selection
                )
            )
            generations.append(child)
        ordinary = [
            evaluate_program(
                training, "ordinary-" + str(i), Program(**row["program"]), plan, digest
            )
            for i, row in enumerate(records)
        ]
        ordinary_best, ordinary_selection = select(
            ordinary, ordinary[0], plan, ordinary=True
        )
        controls_match = all(
            a["program_digest"] == b["program_digest"]
            and a["adaptation_dense_mac"] == b["adaptation_dense_mac"]
            and a["observed_mse"] == b["observed_mse"]
            for a, b in zip(records, ordinary)
        )
        validation = prepare(root, plan, digest, "meta_validation")
        outer_panels(validation, plan)
        developed = [
            evaluate_program(
                validation,
                "generation-" + str(i),
                Program(**row["program"]),
                plan,
                digest,
            )
            for i, row in enumerate(generations)
        ]
        plain_developed = [
            evaluate_program(
                validation,
                "ordinary-generation-" + str(i),
                Program(**row["program"]),
                plan,
                digest,
            )
            for i, row in enumerate(generations)
        ]
        promoted, promotion = select(developed, developed[0], plan)
        plain_promoted, plain_promotion = select(
            plain_developed, plain_developed[0], plan, ordinary=True
        )
        write(
            root,
            "OUTER_SEARCH.json",
            dict(
                evolution=records,
                lineage=lineage,
                ordinary=ordinary,
                ordinary_selection=ordinary_selection,
                independently_reexecuted_programs=len(ordinary),
                same_candidate_costs_and_losses=controls_match,
                validation=developed,
                ordinary_validation=plain_developed,
                promotion=promotion,
                ordinary_promotion=plain_promotion,
            ),
        )
        sealed_programs = dict(
            generations=[r["program"] for r in generations],
            promoted=promoted["program"],
            ordinary_promoted=plain_promoted["program"],
            confirmation_generated=False,
            source_sha256=sources,
            plan_sha256=digest,
        )
        write(root, "SEALED_PROGRAMS.json", sealed_programs)
        confirmation = prepare(root, plan, digest, "confirmation")
        frozen = []
        arms = {
            "parent": generations[0],
            "generation1": generations[1],
            "generation2": generations[2],
            "ordinary_search": plain_promoted,
        }
        for case in confirmation:
            for name, row in arms.items():
                model, receipt = fit(
                    case, name, Program(**row["program"]), plan, digest
                )
                frozen.append((case, model, receipt))
        write(
            root,
            "SEALED_MODELS.json",
            dict(
                models=[receipt for _, _, receipt in frozen],
                confirmation_outer_labels_generated=False,
            ),
        )
        outer_panels(confirmation, plan)
        results = [
            score(case, model, receipt, plan, digest, cold=True)
            for case, model, receipt in frozen
        ]
        if source_hashes() != sources:
            raise RuntimeError("sources changed during the sealed experiment")
        promoted_arm = next(
            name
            for name, row in arms.items()
            if row["program_digest"] == promoted["program_digest"]
        )
        paired = []
        for case in confirmation:
            cases = {
                r["fit"]["label"]: r
                for r in results
                if r["directory"] == case["record"]["directory"]
            }
            old, new = cases["parent"], cases[promoted_arm]
            paired.append(
                dict(
                    seed=case["record"]["seed"],
                    family=case["record"]["family"],
                    mse_delta=new["metrics"]["B"]["observed_mse"]
                    - old["metrics"]["B"]["observed_mse"],
                    saved_dense_mac=old["fit"]["dense_mac_used"]
                    - new["fit"]["dense_mac_used"],
                )
            )
        outer_cost = sum(
            r["adaptation_dense_mac"] + r["outer_evaluation_dense_mac"]
            for r in records + developed
        )
        outer_cost += sum(
            c["record"]["initialization_dense_mac"] for c in training + validation
        )
        saved = float(np.mean([r["saved_dense_mac"] for r in paired]))
        result = dict(
            schema="hepta.finite-improvement-result.v1",
            status="COMPLETED_FINITE_META_OPTIMIZATION",
            generations=lineage,
            promoted_program=promoted["program"],
            promoted_arm=promoted_arm,
            models=results,
            paired_confirmation=paired,
            search_dense_mac=outer_cost,
            illustrative_mac_break_even_tasks=math.ceil(outer_cost / saved)
            if saved > 0
            else None,
            ordinary_same_proposals_same_costs_same_losses=controls_match,
            ordinary_same_final_program=plain_promoted["program_digest"]
            == promoted["program_digest"],
            ordinary_training_selected_same_program=ordinary_best["program_digest"]
            == generations[-1]["program_digest"],
            source_family_scope="declared synthetic linear tasks; three new input distributions",
            independent_confirmation_seed_groups=len(plan["confirmation_seeds"]),
            generic_recursive_self_improvement_demonstrated=False,
            native_runtime_adoption=False,
            wall_ns=time.perf_counter_ns() - started,
            parent_cpu_ns=time.process_time_ns() - cpu,
            cost_scope="all proposals, rejected fits, gates, checkpoint IO and evaluation in wall/CPU; dense MAC excludes scalar arithmetic and IO; initial systems physically fitted once per case and equally shared by controls; parent CPU excludes cold-child CPU; ordinary control actual costs in OUTER_SEARCH; energy not measured",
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
            promoted_program=promoted["program"],
            mean_confirmation_mse_delta=float(
                np.mean([r["mse_delta"] for r in paired])
            ),
            mean_saved_dense_mac=saved,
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
    args = parser.parse_args()
    print(json.dumps(run(args.plan, args.output), allow_nan=False))
