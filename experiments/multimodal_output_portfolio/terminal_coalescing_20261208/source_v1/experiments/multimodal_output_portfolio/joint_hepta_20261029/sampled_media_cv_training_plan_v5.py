"""New fixed media-CV training experiment after the completed v3 study.

This is not an amendment of c1/b950 or a ninth original training arm. Old TRAIN
inputs/base innovation keys are reused for matched estimator comparisons; new
SELECTION and TEST data namespaces and request identities are independent.
"""

from dataclasses import asdict, dataclass
from itertools import product

from .sampled_training_plan_v3 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    BATCH_SIZE,
    BUDGETS,
    HORIZON,
    REPLICATES,
    UPDATES,
    data_namespace as original_data_namespace,
    identity,
    protocol as original_protocol,
    static_library,
    update_cases as original_update_cases,
)
from .sampled_training_evaluation_plan_v3 import (
    model_population as old_model_population,
)


SCHEMA = "hepta.sampled-service-media-cv-training.plan.v5"
NAMESPACE = "ndu-media-cv-training-20261208-456586-v1"
INHERITED_SOURCE_SHA256 = (
    "fffcae7b6ed47631e2c434e3da9b55069cc522b5592cc15d6706a8951b49f78d"
)
ORIGINAL_TRAIN_PROTOCOL_SHA256 = (
    "511b5c1976fa0bd0eb1a992d970176028b39db74a79b9f3ef11d740c28eceefd"
)
ORIGINAL_REGISTRY_SHA256 = (
    "44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799"
)
INITIAL_MODEL_SHA256 = {
    "hepta-17-32": "c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966",
    "ordinary-17-32": "2b37b628b6bf9babc57ce66b800160b388ca35b5e76d40eea54b9137166c1dd2",
    "hepta-29-32": "26aa7c3ca709a6bebc05c46c34d2707260b19becb4313336e1916d4a287498aa",
    "ordinary-29-32": "c9142d35076848a7f9bc08960175bc950f034246d3a180844469557950346110",
}
CV_ANALYSIS_SHA256 = "37ca117114a7be04fc648554fb7b65f1829a2baf0a834c78657e785948ad2a5c"
CV_ANALYSIS_QUALIFICATION_SHA256 = (
    "5745ba9d7bc587ca1260f0e8a6357cf7cb0df592fabde78f89bc09c8fb852335"
)
ARM = "joint_media_cv_anchor"
ARMS = (ARM,)
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")
BOOTSTRAP_SEED = 202612080503
BOOTSTRAP_REPLICATES = 2000
SELECTION_SOURCES = tuple(range(8))
TEST_SOURCES = tuple(range(16))
COMPARE_ARMS = ("joint_text_rb_anchor", "joint_score_anchor", "anchor_only")


def run_id(ancestor, arm, replicate):
    if ancestor not in dict(ANCESTORS) or arm != ARM or replicate not in REPLICATES:
        raise ValueError("Run is outside the eight new media-CV endpoints")
    return f"{ancestor}--r{replicate}--{arm}"


def all_runs():
    rows = [(ancestor, ARM, seed) for ancestor, _ in ANCESTORS for seed in REPLICATES]
    return tuple(
        sorted(
            rows, key=lambda row: (identity({"schema": SCHEMA, "run_order": row}), row)
        )
    )


def data_namespace(role):
    if role == "TRAIN":
        return original_data_namespace("TRAIN")
    if role not in {"QUALIFICATION", "SELECTION", "TEST"}:
        raise ValueError("Unregistered new-study data role")
    return NAMESPACE + "/" + role.lower()


@dataclass(frozen=True, slots=True)
class TrainingCase:
    study: str
    ancestor: str
    arm: str
    replicate: int
    update: int
    position: int
    source_id: int
    budget: int
    seed: int
    namespace: str
    matched_original_text_rb_case_id: str | None

    @property
    def case_id(self):
        return identity(asdict(self))


def update_cases(ancestor, arm, replicate, update, *, qualification=False):
    run_id(ancestor, arm, replicate)
    old = original_update_cases(
        ancestor, "joint_text_rb_anchor", replicate, update, qualification=qualification
    )
    rows = []
    for case in old:
        values = asdict(case)
        values.update(
            study=NAMESPACE,
            arm=ARM,
            namespace=data_namespace("QUALIFICATION" if qualification else "TRAIN"),
            matched_original_text_rb_case_id=None if qualification else case.case_id,
        )
        if qualification:
            values["seed"] = int(
                identity(
                    {
                        "schema": SCHEMA,
                        "role": "QUALIFICATION",
                        "replicate": replicate,
                        "update": update,
                        "budget": case.budget,
                        "stream": "runtime",
                    }
                )[:15],
                16,
            )
        rows.append(TrainingCase(**values))
    return tuple(rows)


def validate_update_population(
    rows, ancestor, arm, replicate, update, *, qualification=False
):
    expected = update_cases(
        ancestor, arm, replicate, update, qualification=qualification
    )
    if type(rows) not in (list, tuple) or len(rows) != BATCH_SIZE:
        raise ValueError("Complete new five-budget update is required")
    seen = set()
    for actual, case in zip(rows, expected, strict=True):
        if (
            actual.get("case") != asdict(case)
            or actual.get("case_id") != case.case_id
            or case.case_id in seen
        ):
            raise ValueError("New media-CV case/order/matched TRAIN identity changed")
        seen.add(case.case_id)
    return {
        "expected": BATCH_SIZE,
        "observed": len(rows),
        "failures": sum(row.get("failure") is not None for row in rows),
        "success_filter_used": False,
    }


def model_population(*, qualification=False):
    if qualification:
        return [
            {
                "model_id": run_id(ancestor, ARM, REPLICATES[0]),
                "ancestor": ancestor,
                "arm": ARM,
                "replicate": REPLICATES[0],
                "kind": "qualification",
            }
            for ancestor, _ in ANCESTORS
        ]
    return old_model_population() + [
        {
            "model_id": run_id(a, arm, r),
            "ancestor": a,
            "arm": arm,
            "replicate": r,
            "kind": "media_cv_trained",
        }
        for a, arm, r in all_runs()
    ]


def evaluation_seed(role, source_id, draw, budget, *, qualification=False):
    return int(
        identity(
            {
                "schema": SCHEMA,
                "role": role,
                "qualification": qualification,
                "source_id": source_id,
                "draw": draw,
                "budget": budget,
                "stream": "runtime",
            }
        )[:15],
        16,
    )


def evaluation_cases(role, *, selection=None, qualification=False):
    if role not in {"SELECTION", "TEST"}:
        raise ValueError("New evaluation uses only SELECTION or untouched TEST")
    models = model_population(qualification=qualification)
    sources = (
        (0,)
        if qualification
        else (SELECTION_SOURCES if role == "SELECTION" else TEST_SOURCES)
    )
    draws = (
        (0,) if qualification else ((0, 1) if role == "SELECTION" else tuple(range(4)))
    )
    budgets = (
        (max(BUDGETS),)
        if role == "SELECTION"
        else ((min(BUDGETS), max(BUDGETS)) if qualification else BUDGETS)
    )
    namespace = (
        data_namespace("QUALIFICATION") + "/evaluation-" + role.lower()
        if qualification
        else data_namespace(role)
    )
    library = static_library()
    cases = []
    for source_id, draw, budget in product(sources, draws, budgets):
        block = []
        for model in models:
            for choice in range(len(library)) if role == "SELECTION" else POLICIES:
                policy = "fixed" if role == "SELECTION" else choice
                candidate = choice if role == "SELECTION" else None
                if policy == "train_selected_fixed":
                    if selection is None:
                        raise ValueError(
                            "TEST requires the complete frozen new SELECTION"
                        )
                    else:
                        candidate = selection[model["model_id"]][str(budget)]
                        if (
                            type(candidate) is not int
                            or not 0 <= candidate < len(library)
                            or library[candidate]["required_credits"] > budget
                        ):
                            raise ValueError(
                                "Frozen selected schedule is invalid or unaffordable"
                            )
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
                    "seed": evaluation_seed(
                        role, source_id, draw, budget, qualification=qualification
                    ),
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


def protocol():
    old = original_protocol()
    if identity(old) != ORIGINAL_TRAIN_PROTOCOL_SHA256:
        raise ValueError("Inherited original TRAIN protocol changed")
    runs = [
        {
            "ancestor": a,
            "arm": arm,
            "replicate": r,
            "run_id": run_id(a, arm, r),
            "training_case_sha256": identity(
                [asdict(c) for u in range(UPDATES) for c in update_cases(a, arm, r, u)]
            ),
        }
        for a, arm, r in all_runs()
    ]
    return {
        "schema": SCHEMA,
        "namespace": NAMESPACE,
        "status": "new_pre_outcome_training_and_TEST_design_after_observed_old_DEV_and_CV_diagnostic",
        "old_32_arm_study_modified": False,
        "inherited_media_cv_source_sha256": INHERITED_SOURCE_SHA256,
        "inherited_declared_files_unchanged": 101,
        "complete_posthoc_CV_acceptance_sha256": CV_ANALYSIS_SHA256,
        "prior_CV_qualification_sha256": CV_ANALYSIS_QUALIFICATION_SHA256,
        "old_training_protocol_sha256": ORIGINAL_TRAIN_PROTOCOL_SHA256,
        "original_36_model_registry_sha256": ORIGINAL_REGISTRY_SHA256,
        "initial_sampled_model_sha256": INITIAL_MODEL_SHA256,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestors": [{"label": a, "file_sha256": pin} for a, pin in ANCESTORS],
        "replicate_seeds": list(REPLICATES),
        "arm": ARM,
        "runs": runs,
        "initialization": "same four sampled imports and head seed 0 as original 32 runs; not old final checkpoints",
        "TRAIN_pairing": "exact original source_id/budget/position/data_namespace/owned_runtime_seed for each ancestor/replicate/update; new study/run/case IDs",
        "old_TRAIN_reuse_is_declared": True,
        "data_namespaces": {
            role: data_namespace(role)
            for role in ("TRAIN", "QUALIFICATION", "SELECTION", "TEST")
        },
        "updates": UPDATES,
        "batch_size": BATCH_SIZE,
        "budgets": list(BUDGETS),
        "horizon": HORIZON,
        "training_requests": 8 * UPDATES * BATCH_SIZE,
        "optimizer_updates": 8 * UPDATES,
        "objective": "E[(exp(-2*actual_service_return)-1)/2] + 0.05*E[complete_pre_emission_anchor]",
        "gamma": 2.0,
        "media_cv_coefficient": 1.0,
        "emission_sigma_fixed": 0.035,
        "surrogate": "unchanged fffcae sampled_service_cv_loss with full prefix scores and full anchor LR correction",
        "proxy_replaces_delivered_objective": False,
        "full_physical_net_metric_reported_separately": True,
        "optimizer": old["optimizer"],
        "anchor_weight_both_groups": 0.05,
        "critic_frozen": True,
        "None_gradients": "preserve None and Adam skip; never synthesize numeric zero",
        "generator_action_state_derivative_retained": True,
        "baseline": "same HistoricalResidualBaseline strength=1; completed own prior canonical text-RB risks only; commit after complete update",
        "checkpoint_updates": [0, 8, 16, 24, 32],
        "automatic_resume": False,
        "execution_runtime": "same original registry base runtime and prior CV full replay runtime; new source independently qualified; no silent interop/default_dtype changes",
        "compute": "prefer qualified matching-runtime Colab/Kaggle; at most eight single-CPU scientific slots; runtime owner alone dispatches",
        "qualification": {
            "training_runs": 4,
            "updates_per_run": 2,
            "training_requests": 40,
            "fixed_selection_requests": 196,
            "TEST_dispatch_requests": 32,
            "inherited_media_cv_tests": 5,
            "inherited_media_cv_test_actual_requests": 6,
            "total_actual_requests": 274,
            "checks": [
                "all_four_ancestor_updates",
                "same_scalar_full_and_block_gradients",
                "generator_from_live_actor_state",
                "strict_model_Adam_history_roundtrip",
                "frozen_critics_and_None_semantics",
                "full_actual_fixed_and_TEST_collectors",
                "packet_restore",
            ],
            "separate_namespaces_and_never_formal": True,
        },
        "model_population": model_population(),
        "evaluation_models": 44,
        "static_selection": {
            **old["static_selection"],
            "data_role": "NEW_SELECTION_only",
            "requests": 44 * 8 * 2 * len(static_library()),
            "budget_interpretation": "budget_filtered_fixed_path_counterfactual_selection; TEST_runs_actual_each_budget",
            "old_selection_reused": False,
            "old_DEV_used": False,
        },
        "TEST": {
            "source_ids": list(TEST_SOURCES),
            "draw_ids": list(range(4)),
            "budgets": list(BUDGETS),
            "policies": list(POLICIES),
            "requests": 44 * 16 * 4 * 5 * 4,
            "primary_metric": "service_only_return",
            "secondary_metric": "net_with_audit_close",
            "aggregation": "uniform population exponential moment then one log; never average budget CE",
            "bootstrap": {
                "seed": BOOTSTRAP_SEED,
                "replicates": BOOTSTRAP_REPLICATES,
                "unit": "complete_source_cluster_retaining_draws_budgets_models_policies",
                "paired_across_all_comparisons": True,
                "nominal_percentile_95": True,
                "training_seed_uncertainty_covered": False,
                "multiplicity_corrected": False,
            },
        },
        "primary_matched_comparisons": [ARM + "_minus_" + arm for arm in COMPARE_ARMS],
        "matched_comparison_population": "all four ancestors times both original training replicates; report all 24 separately",
        "policy_comparisons": "each of all 44 models dynamic minus own new selected_fixed and STOP0; CV subset marked, no best seed selection",
        "greedy_comparisons": "descriptive complete policy values; not an added primary interval",
        "formal_generation_requests": 1280 + 34496 + 56320,
        "new_formal_gradient_diagnostic_requests": 0,
        "failure_rule": old["failure_rule"],
        "evaluation_failure_rule": "retain every finite returned failure; missing/nonfinite/duplicate cells block complete analysis; never replace seeds or report successful subsets as full",
        "threshold_or_endpoint_selection_from_TEST": False,
        "auto_promotion": False,
        "old_DEV_is_independent_confirmation": False,
        "scope": "synthetic four-output mechanism task; no natural-semantic, foundation-model, finite-precision exact-gradient, physical-cost-gradient or global-optimality claim",
    }
