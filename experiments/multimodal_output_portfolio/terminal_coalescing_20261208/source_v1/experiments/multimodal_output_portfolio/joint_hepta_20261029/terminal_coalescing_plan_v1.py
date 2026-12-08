"""Fixed qualification population for a new terminal-coalescing runtime."""

import hashlib
import json


SCHEMA = "hepta.terminal-coalescing-qualification-plan.v1"
NAMESPACE = "hepta-terminal-coalescing-dynamic-20261208-456586-v1"
INHERITED_SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
PRIOR_QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
COUPLING_RUNNER = "bc3c2f08d624f750453efe04aa1ea83b2dcb0698893823af8364fdc8d77bfdcc"
COUPLING_RESULT = "f8cdac16f5eaea5eded91685363c17da65b07d8b0650215f38254ba9fc855846"
CONTEXTS = (
    {"label": "forced_stop", "source_id": 0, "credits": 65, "horizon": 3},
    {"label": "verify_unaffordable", "source_id": 1, "credits": 90, "horizon": 3},
    {"label": "budget_dominance", "source_id": 2, "credits": 115, "horizon": 3},
    {"label": "horizon_dominance", "source_id": 3, "credits": 190, "horizon": 1},
    {"label": "budget_and_horizon", "source_id": 4, "credits": 115, "horizon": 1},
    {"label": "open_continuation", "source_id": 5, "credits": 190, "horizon": 3},
)
STRATEGIES = ("dynamic", "greedy")
GRADIENT_CONTEXTS = ("budget_dominance", "horizon_dominance")
ACTION_LOSS_COEFFICIENTS = (0.5, 0.9, 1.3, 1.7, 2.1, 1.9, 0.7)
NEW_MODULES = (
    "terminal_coalescing_policy_v1.py",
    "terminal_coalescing_plan_v1.py",
    "terminal_coalescing_runtime_v1.py",
    "test_terminal_coalescing_policy_v1.py",
    "qualify_terminal_coalescing_v1.py",
)


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def model_population(registry):
    rows = [
        entry
        for entry in registry["models"]
        if entry["kind"] in {"initial", "media_cv_trained"}
    ]
    ancestors = {"hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32"}
    if (
        len(rows) != 12
        or {r["ancestor"] for r in rows} != ancestors
        or sum(r["kind"] == "initial" for r in rows) != 4
        or {
            (r["ancestor"], r["replicate"])
            for r in rows
            if r["kind"] == "media_cv_trained"
        }
        != {(a, seed) for a in ancestors for seed in (2026120701, 2026120702)}
    ):
        raise ValueError(
            "Qualification requires all four initial and all eight new CV endpoints"
        )
    return [
        {
            key: entry[key]
            for key in (
                "model_id",
                "ancestor",
                "arm",
                "replicate",
                "kind",
                "model_sha256",
                "packet_sha256",
            )
        }
        for entry in rows
    ]


def seed_plan(context, strategy):
    common = {
        "schema": SCHEMA,
        "namespace": NAMESPACE,
        "context": context,
        "strategy": strategy,
    }
    seeds = {
        name: int(identity({**common, "stream": name})[:15], 16)
        for name in (
            "policy_seed",
            "prefix_core_seed",
            "continuation_core_seed",
            "emission_seed",
        )
    }
    if len(set(seeds.values())) != 4:
        raise ValueError("Owned stream keys must remain distinct")
    return {
        **seeds,
        "prefix_content_transitions": 1,
        "schema": "hepta.sampled-prefix-future-seed-plan.v3",
    }


def cases(models):
    rows = []
    for model in models:
        for context in CONTEXTS:
            for strategy in STRATEGIES:
                row = {
                    "namespace": NAMESPACE,
                    "model_id": model["model_id"],
                    "context": context,
                    "strategy": strategy,
                    "seeds": seed_plan(context, strategy),
                }
                rows.append({**row, "case_id": identity(row)})
    if len(rows) != 144:
        raise ValueError("The complete paired qualification population changed")
    return rows


def protocol():
    return {
        "schema": SCHEMA,
        "namespace": NAMESPACE,
        "inherited_source_sha256": INHERITED_SOURCE,
        "inherited_total_files_unchanged": 111,
        "registry_sha256": REGISTRY,
        "prior_runtime_qualification_sha256": PRIOR_QUALIFICATION,
        "prior_fixed_coupling_runner_sha256": COUPLING_RUNNER,
        "prior_actual_fixed_coupling_result_sha256": COUPLING_RESULT,
        "models": "all four initial plus all eight new media-CV trained endpoints in registry order",
        "model_count": 12,
        "contexts": list(CONTEXTS),
        "strategies": list(STRATEGIES),
        "paired_cases": 144,
        "actual_requests": 288,
        "actual_media_files": 1152,
        "policy_boundary_component_tests": 6,
        "core_transitions": "all actual naturally chosen content actions retained; no fixed count promised",
        "predictable_gate": "not stopped, not fresh, steps<horizon, remaining>=85, and (steps+1>=horizon or remaining-30<80)",
        "stochastic_execution": "one original categorical draw then map terminal VERIFY to STOP; same owned policy RNG",
        "effective_probabilities": "pSTOP'=pSTOP+pVERIFY, pVERIFY'=0; every other probability unchanged",
        "marginal_STOP_score": "logsumexp(original VERIFY and STOP log probabilities)",
        "latent_score": "original sampled latent-action score with mapped payoff; valid augmented representation",
        "greedy": "map original argmax; never take argmax after merging probabilities",
        "forced_STOP": "no head evaluation and no policy RNG draw in either executor",
        "gradient_contexts": list(GRADIENT_CONTEXTS),
        "actual_neural_logit_gradient_cases": 24,
        "gradient_coefficients": list(ACTION_LOSS_COEFFICIENTS),
        "gradient_scope": "exact finite action-law identity at live actual encoder/actor parameters with fixed coefficients; no codec or full rollout gradient claim",
        "gradient_forms": [
            "latent_expectation",
            "effective_expectation",
            "effective_score",
            "latent_score",
            "incorrect_unmerged_STOP_score_negative_control",
        ],
        "gradient_tolerance": {"absolute": 2e-11, "relative": 2e-10},
        "gradient_retention": "all five forms, every named parameter gradient or None, requires_grad and shape metadata, actual feature and logit gradients; complete raw tensor packets and SHA retained for independent elementwise review",
        "wrong_STOP_score_negative_control": "retain all 24 fixed cases; wrong-minus-correct logit gradient equals pVERIFY*cSTOP*(eSTOP-eVERIFY); formula checked at the same strict tolerance, numerical resolution above 1e-12 recorded as coverage only, never reseed or edit weights",
        "same_RNG_and_four_media_required_for_every_pair": True,
        "first_mapped_VERIFY": "the only allowed start of state-metadata difference; old then has forced STOP and consumes no further policy/core randomness",
        "mapped_event_coverage": "retain counts per model/context/strategy including zeros; no reseeding, weight change, or forced action to obtain a mapping",
        "service_gain": "exact 30-credit saving only when one terminal VERIFY is mapped; otherwise equal",
        "physical_cost_dominance_claimed": False,
        "full_physical_returns_retained": True,
        "resource_observation": "logical_zero required in both executors; measured policy-clock features rejected by the new profile because execution overhead can change the decision path",
        "new_TRAIN_or_TEST": False,
        "optimizer_updates": 0,
        "old_sampled_learning_replay_accepts_new_profile": False,
        "failure_rule": "retain every attempted/returned pair and incomplete denominator; never silently retry or select successful subsets",
        "runtime": "same nine-field actual qualified registry profile; cloud preferred when that profile is available",
        "semantic_or_global_optimality_claim": False,
    }
