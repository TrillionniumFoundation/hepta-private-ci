"""Pre-outcome execution keys for the unchanged sampled training pilot.

These keys fill in scheduling details left open by the original plan. They do
not alter its populations, policies, objective, candidate library or endpoints.
"""

from itertools import product

from .sampled_training_plan_v3 import (
    ANCESTORS,
    BUDGETS,
    DEV_DRAWS,
    DEV_SOURCES,
    SELECTION_SOURCES,
    all_runs,
    data_namespace,
    identity,
    run_id,
    static_library,
)


SCHEMA = "hepta.sampled-service-training-evaluation-plan.v3"
TRAINING_SOURCE_SHA256 = (
    "c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55"
)
BOOTSTRAP_SEED = 2026120703
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")


def model_population():
    return [
        {
            "model_id": ancestor + "--initial",
            "ancestor": ancestor,
            "arm": None,
            "replicate": None,
            "kind": "initial",
        }
        for ancestor, _ in ANCESTORS
    ] + [
        {
            "model_id": run_id(ancestor, arm, replicate),
            "ancestor": ancestor,
            "arm": arm,
            "replicate": replicate,
            "kind": "trained",
        }
        for ancestor, arm, replicate in all_runs()
    ]


def seed(role, source_id, draw, budget):
    # Shared base streams across all models and comparator policies. Different
    # realized action paths need not consume identical numbers of core draws.
    return int(
        identity(
            {
                "schema": SCHEMA,
                "role": role,
                "source_id": source_id,
                "draw": draw,
                "budget": budget,
                "stream": "runtime",
            }
        )[:15],
        16,
    )


def evaluation_cases(role, *, selection=None, qualification=False):
    if role not in {"SELECTION", "DEV"}:
        raise ValueError("Evaluation requires the frozen SELECTION or DEV role")
    models = model_population()[:4] if qualification else model_population()
    sources = (
        (0,)
        if qualification
        else (SELECTION_SOURCES if role == "SELECTION" else DEV_SOURCES)
    )
    draws = (0,) if qualification else ((0, 1) if role == "SELECTION" else DEV_DRAWS)
    budgets = (
        (max(BUDGETS),)
        if role == "SELECTION"
        else ((min(BUDGETS), max(BUDGETS)) if qualification else BUDGETS)
    )
    namespace = (
        data_namespace("QUALIFICATION") + "-evaluation"
        if qualification
        else data_namespace(role)
    )
    key_role = "EVAL_QUALIFICATION_" + role if qualification else role
    cases = []
    for source_id, draw, budget in product(sources, draws, budgets):
        block = []
        for model in models:
            choices = range(len(static_library())) if role == "SELECTION" else POLICIES
            for choice in choices:
                policy = "fixed" if role == "SELECTION" else choice
                candidate = choice if role == "SELECTION" else None
                if policy == "train_selected_fixed":
                    if qualification:
                        # Qualification tests dispatch, not fitting on DEV.
                        candidate = 0
                    else:
                        if selection is None:
                            raise ValueError(
                                "DEV requires a frozen complete SELECTION receipt"
                            )
                        candidate = selection[model["model_id"]][str(budget)]
                case = {
                    "role": role,
                    "qualification": qualification,
                    "model_id": model["model_id"],
                    "source_id": source_id,
                    "draw": draw,
                    "budget": budget,
                    "policy": policy,
                    "candidate_index": candidate,
                    "namespace": namespace,
                    "seed": seed(key_role, source_id, draw, budget),
                }
                block.append(case)
        block.sort(
            key=lambda case: (
                identity({"schema": SCHEMA, "order": case}),
                identity(case),
            )
        )
        cases.extend(block)
    return cases


def declaration():
    return {
        "schema": SCHEMA,
        "training_source_sha256": TRAINING_SOURCE_SHA256,
        "models": model_population(),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "seed_law": "schema/role/source/draw/budget; excludes model, policy and candidate",
        "order": "source/draw/budget blocks; hash permutation of model/policy or model/candidate within each block",
        "sharding": "preassigned contiguous case-index intervals; no subset selected from outcomes",
        "qualification_namespace": data_namespace("QUALIFICATION") + "-evaluation",
        "qualification_selection_requests": len(
            evaluation_cases("SELECTION", qualification=True)
        ),
        "qualification_dev_requests": len(evaluation_cases("DEV", qualification=True)),
        "selection_requests": len(evaluation_cases("SELECTION")),
        "dev_requests": len(model_population())
        * len(DEV_SOURCES)
        * len(DEV_DRAWS)
        * len(BUDGETS)
        * len(POLICIES),
        "gradient_primary": "unclipped risk-only score versus text-RB on each identical actual batch",
        "gradient_supplement": "common scalar risk + 0.05 anchor for both estimators, obtained by gradient linearity",
        "gradient_baseline": "snapshot's completed training history mean, frozen for all 16 diagnostic batches; initial imports use zero",
        "gradient_groups": ["actor", "core", "emissions", "generator_other"],
        "gradient_anchor_only_and_actor_risk_snapshots": "diagnostic common-scalar gradients; not a claim about their registered blockwise update field",
        "gradient_missing": "None is zero only in the declared parameter vector space; retain original unused names",
        "gradient_no_clipping_or_optimizer": True,
        "semantic_qualification": False,
        "auto_promotion": False,
    }
