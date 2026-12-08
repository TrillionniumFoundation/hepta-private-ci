"""Frozen proposal for paired action-CV training under one new logmass owner.

Pure population construction: no Torch import, execution, or outcome selection.
The original d78 data/streams are matched only for TRAIN. New confirmation
uses two newly trained arms and independent SELECTION/TEST namespaces.
"""

from dataclasses import asdict, dataclass
import hashlib
import json

from .sampled_training_plan_v3 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    BATCH_SIZE,
    BUDGETS,
    HORIZON,
    REPLICATES,
    UPDATES,
    data_namespace as original_data_namespace,
    static_library,
)
from .sampled_media_cv_training_plan_v5 import (
    INITIAL_MODEL_SHA256,
    model_population as historical_model_population,
    update_cases as media_update_cases,
)


SCHEMA = "hepta.action-conditional-cv-paired-training-plan.v1"
NAMESPACE = "hepta-action-conditional-cv-20261208-456586-v1"
INHERITED_SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
LOGMASS_SOURCE = "2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a"
LOGMASS_KERNEL = "2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6"
PRIOR_LOGMASS_QUALIFICATION = (
    "f97bad74f1bcffe3b518bc03fe548b61e6d7c35e8d0ad51e8fda93a189759531"
)
NUMERIC_PROTOCOL = "a451bf5bb9d6342dca6858f26f12160e9a588dd0fbeb254c0f04fdb1dc70e2c6"
NUMERIC_POPULATION = "b64e641458fac943906650bfb864cef3d11228a405dfcd02aff07d70ae408541"
NUMERIC_CALL_BINDINGS = (
    "bacf01ebafc61955fee930542a3c7f1721aa25c639be2bcd459c394b5333531c"
)
NUMERIC_REFERENCE = "8e4f65fd31236508d4772d2e274e0e44dc4edf2fcb42eaecf1a16ca67bf3edb3"
NUMERIC_TRACE = "a889000bfbb1088a014bb6ca258dc442a4e041e280e2f2874df3065cf50e67e4"
HISTORICAL_REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
ARMS = ("joint_media_cv_action0_anchor", "joint_media_cv_action1_anchor")
ACTION_COEFFICIENTS = {ARMS[0]: 0.0, ARMS[1]: 1.0}
QUALIFICATION_ARM = "qualification_action_schedule_0_then_1"
QUALIFICATION_SCHEDULE = (0.0, 1.0)
POLICIES = ("dynamic", "greedy", "train_selected_fixed", "stop0")
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 202612080903
QUALIFICATION_CONTEXTS = (
    {"name": "budget115_horizon3", "source_id": 0, "budget": 115, "horizon": 3},
    {"name": "budget190_horizon3", "source_id": 1, "budget": 190, "horizon": 3},
)
FINITE_ACTION_COEFFICIENTS = (0.5, 0.9, 1.3, 1.7, 2.1, 1.9, 0.7)
GRADIENT_TOLERANCE = {"absolute": 2e-11, "relative": 2e-10}
DESCRIPTOR_KEYS = ("model_id", "ancestor", "arm", "replicate", "kind")


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def numeric_qualification_binding(value, receipt_sha256, *, actual_environment=None):
    """Validate the frozen external 2b2be population on its observed runtime.

    The receipt SHA is an explicit input, never the historical Colab result.
    This is a result/population gate. Its raw numerical tensors and archive
    still require the dispatcher's separate complete retention verification.
    """
    if (
        type(receipt_sha256) is not str
        or len(receipt_sha256) != 64
        or any(c not in "0123456789abcdef" for c in receipt_sha256)
    ):
        raise ValueError("An explicit numerical qualification SHA256 is required")
    fixed = {
        "schema": "hepta.log-complement-kernel-qualification.v1.result",
        "status": "qualified_numerical_profile",
        "qualified": True,
        "actual_population_complete": True,
        "source_manifest_sha256": LOGMASS_SOURCE,
        "protocol_sha256": NUMERIC_PROTOCOL,
        "population_sha256": NUMERIC_POPULATION,
        "reference_sha256": NUMERIC_REFERENCE,
        "original_exception_trace_sha256": NUMERIC_TRACE,
        "kernel_api_attempts": 89,
        "successful_forward_returns": 57,
        "expected_rejections": 32,
        "autograd_calls": 114,
        "returned_gradient_tensor_arrays": 684,
        "inherited_original_source_members_unchanged": 62,
        "neural_model_instantiations": 0,
        "optimizer_steps": 0,
        "random_draws": 0,
        "media_files": 0,
        "initial_weight_files": 0,
        "global_rng_unchanged": True,
        "new_kernel_profile": "hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v4",
        "old_kernel_profile": "hepta.sampled-interval-end-reset.implicit-gradient.research.v3",
        "not_full_real_law_or_roundoff_certificate": True,
        "not_temporal_training_qualification": True,
    }
    for name, expected in fixed.items():
        if type(value.get(name)) is not type(expected) or value[name] != expected:
            raise ValueError("Incomplete or changed numerical qualification: " + name)
    calls = value.get("calls", [])
    binding_fields = ("index", "role", "point_ids", "case_id", "expected_error")
    if (
        len(calls) != 89
        or identity([{k: row.get(k) for k in binding_fields} for row in calls])
        != NUMERIC_CALL_BINDINGS
    ):
        raise ValueError("The exact ordered 89 numerical cases are required")
    for row in calls:
        rejected = row["expected_error"] is not None
        if (
            row.get("passed") is not True
            or type(row.get("autograd_calls")) is not int
            or row["autograd_calls"] != (0 if rejected else 2)
            or "qualification_failure" in row
            or (
                rejected
                and [row.get("exception", {}).get(k) for k in ("type", "message")]
                != row["expected_error"]
            )
            or (not rejected and "exception" in row)
        ):
            raise ValueError("A failed or missing numerical case cannot qualify")
    fields = {
        "conditional_bridge_probability",
        "hit",
        "hit_probability",
        "log_hit_mass",
        "survival_probability",
        "transport_analytic_error",
        "transport_method",
        "unreset_endpoint",
        "voltage",
    } | {
        group + "/" + name
        for group in ("score", "transport")
        for name in ("x", "b", "mu", "sigma", "dt", "reset")
    }
    parity = value.get("ordinary_parity", [])
    expected_ids = [
        f"ordinary-{i:02d}-{event}" for i in range(8) for event in ("hit", "survive")
    ]
    if [row.get("point_id") for row in parity] != expected_ids or any(
        row.get("all_tensor_and_gradient_bytes_equal") is not True
        or set(row.get("field_equalities", {})) != fields
        or any(v is not True for v in row["field_equalities"].values())
        for row in parity
    ):
        raise ValueError(
            "All sixteen ordinary forward/gradient byte parities are required"
        )
    environment = value.get("environment", {})
    environment_fields = {
        "python",
        "python_implementation",
        "torch",
        "numpy",
        "pillow",
        "platform",
        "machine",
        "byteorder",
        "device",
        "model_precision",
        "default_dtype",
        "default_device",
        "torch_threads",
        "torch_interop_threads",
        "deterministic_algorithms",
        "matmul_precision",
        "cpu_capability",
        "torch_build_sha256",
    }
    if set(environment) != environment_fields or (
        actual_environment is not None and environment != actual_environment
    ):
        raise ValueError(
            "The exact eighteen-field numerically qualified runtime is required"
        )
    for name, expected in {
        "device": "cpu",
        "model_precision": "float64",
        "default_dtype": "torch.float32",
        "default_device": "cpu",
        "torch_threads": 1,
        "torch_interop_threads": 1,
        "deterministic_algorithms": True,
    }.items():
        if (
            type(environment.get(name)) is not type(expected)
            or environment[name] != expected
        ):
            raise ValueError(
                "Numerical runtime departed from its declared execution flags"
            )
    return {
        "receipt_sha256": receipt_sha256,
        "source_manifest_sha256": LOGMASS_SOURCE,
        "kernel_sha256": LOGMASS_KERNEL,
        "protocol_sha256": NUMERIC_PROTOCOL,
        "population_sha256": NUMERIC_POPULATION,
        "ordered_call_bindings_sha256": NUMERIC_CALL_BINDINGS,
        "reference_sha256": NUMERIC_REFERENCE,
        "original_exception_trace_sha256": NUMERIC_TRACE,
        "kernel_api_attempts": 89,
        "autograd_calls": 114,
        "environment": environment,
        "raw_archive_retention": "required separate dispatcher receipt",
    }


def namespace(role):
    if role == "TRAIN":
        return original_data_namespace("TRAIN")
    if role not in {"QUALIFICATION", "SELECTION", "TEST"}:
        raise ValueError("Unknown action-CV data role")
    return NAMESPACE + "/" + role.lower()


def run_id(ancestor, arm, replicate, *, qualification=False):
    expected_arms = (QUALIFICATION_ARM,) if qualification else ARMS
    if (
        ancestor not in dict(ANCESTORS)
        or arm not in expected_arms
        or replicate not in REPLICATES
    ):
        raise ValueError("Run is outside the fixed paired action-CV population")
    if qualification and replicate != REPLICATES[0]:
        raise ValueError(
            "Qualification has exactly one two-step run per initial ancestor"
        )
    return f"{ancestor}--r{replicate}--{arm}"


def all_runs(*, qualification=False):
    arms = (QUALIFICATION_ARM,) if qualification else ARMS
    seeds = REPLICATES[:1] if qualification else REPLICATES
    rows = [
        (ancestor, arm, seed)
        for ancestor, _ in ANCESTORS
        for seed in seeds
        for arm in arms
    ]
    return tuple(
        sorted(rows, key=lambda row: (identity({"schema": SCHEMA, "order": row}), row))
    )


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
    matched_media_cv_case_id: str | None

    @property
    def case_id(self):
        return identity(asdict(self))


def update_cases(ancestor, arm, replicate, update, *, qualification=False):
    run_id(ancestor, arm, replicate, qualification=qualification)
    limit = 2 if qualification else UPDATES
    if type(update) is not int or not 0 <= update < limit:
        raise ValueError("Update outside the complete registered run")
    parents = media_update_cases(
        ancestor,
        "joint_media_cv_anchor",
        replicate,
        update,
        qualification=qualification,
    )
    result = []
    for parent in parents:
        row = asdict(parent)
        row.update(
            study=NAMESPACE,
            arm=arm,
            namespace=namespace("QUALIFICATION" if qualification else "TRAIN"),
            matched_media_cv_case_id=None if qualification else parent.case_id,
        )
        if qualification:
            row["seed"] = int(
                identity(
                    {
                        "namespace": namespace("QUALIFICATION"),
                        "ancestor": ancestor,
                        "replicate": replicate,
                        "update": update,
                        "position": parent.position,
                        "stream": "whole_episode",
                    }
                )[:15],
                16,
            )
        result.append(TrainingCase(**row))
    if len(result) != BATCH_SIZE or {case.budget for case in result} != set(BUDGETS):
        raise ValueError(
            "A complete update must contain exactly the original five budgets"
        )
    return tuple(result)


def qualification_models(registry):
    if [
        {key: entry[key] for key in DESCRIPTOR_KEYS} for entry in registry["models"]
    ] != historical_model_population():
        raise ValueError(
            "The complete historical registry differs from its frozen 44-model population"
        )
    result = [
        entry
        for entry in registry["models"]
        if entry["kind"] in {"initial", "media_cv_trained"}
    ]
    if len(result) != 12 or sum(entry["kind"] == "initial" for entry in result) != 4:
        raise ValueError(
            "All four initial and all eight media-CV endpoints must qualify"
        )
    return [
        {key: entry[key] for key in (*DESCRIPTOR_KEYS, "model_sha256", "packet_sha256")}
        for entry in result
    ]


def validate_update_population(
    rows, ancestor, arm, replicate, update, *, qualification=False
):
    expected = update_cases(
        ancestor, arm, replicate, update, qualification=qualification
    )
    if type(rows) not in (list, tuple) or len(rows) != BATCH_SIZE:
        raise ValueError("The complete five-request population is required")
    for row, case in zip(rows, expected, strict=True):
        if row.get("case") != asdict(case) or row.get("case_id") != case.case_id:
            raise ValueError(
                "Training case identity, source, owned seed or order changed"
            )
    return {
        "expected": BATCH_SIZE,
        "returned": len(rows),
        "failures": sum(row.get("failure") is not None for row in rows),
        "success_filter_used": False,
    }


def qualification_cases(models):
    if len(models) != 12:
        raise ValueError("Qualification cannot select a subset of endpoints")
    result = []
    for model in models:
        for context in QUALIFICATION_CONTEXTS:
            common = {
                "namespace": namespace("QUALIFICATION"),
                "context": context,
                "strategy": "dynamic",
            }
            seeds = {
                key: int(identity({**common, "stream": key})[:15], 16)
                for key in (
                    "policy_seed",
                    "prefix_core_seed",
                    "continuation_core_seed",
                    "emission_seed",
                )
            }
            if len(set(seeds.values())) != 4:
                raise ValueError("Owned qualification streams collide")
            seed_plan = {
                **seeds,
                "prefix_content_transitions": 1,
                "schema": "hepta.sampled-prefix-future-seed-plan.v3",
            }
            row = {
                **common,
                "model_id": model["model_id"],
                "model_sha256": model["model_sha256"],
                "seed_plan": seed_plan,
            }
            result.append({**row, "case_id": identity(row)})
    if len(result) != 24 or len({row["case_id"] for row in result}) != 24:
        raise ValueError("The complete qualification case identity changed")
    return result


def model_population():
    initial = [
        {
            "model_id": ancestor + "--initial",
            "ancestor": ancestor,
            "arm": "initial",
            "replicate": None,
            "kind": "initial",
        }
        for ancestor, _ in ANCESTORS
    ]
    trained = [
        {
            "model_id": run_id(ancestor, arm, replicate),
            "ancestor": ancestor,
            "arm": arm,
            "replicate": replicate,
            "kind": "paired_action_cv_trained",
        }
        for ancestor, arm, replicate in all_runs()
    ]
    return initial + trained


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    role: str
    model_id: str
    policy: str
    candidate_index: int | None
    source_id: int
    draw: int
    budget: int
    seed: int
    namespace: str
    qualification: bool = False

    @property
    def case_id(self):
        return identity(asdict(self))


def validate_selection_choices(choices):
    expected = {row["model_id"] for row in model_population()}
    if type(choices) is not dict or set(choices) != expected:
        raise ValueError("Frozen choices require every one of the twenty models")
    library = static_library()
    for model, selected in choices.items():
        if set(selected) != {str(b) for b in BUDGETS}:
            raise ValueError("Each model needs all five frozen budget choices")
        for budget in BUDGETS:
            candidate = selected[str(budget)]
            if (
                type(candidate) is not int
                or not 0 <= candidate < len(library)
                or library[candidate]["required_credits"] > budget
            ):
                raise ValueError("Selection returned an unavailable fixed candidate")
    return choices


def evaluation_cases(role, choices=None):
    if role not in {"SELECTION", "TEST"}:
        raise ValueError("Only the complete fresh confirmation roles are registered")
    if role == "SELECTION" and choices is not None:
        raise ValueError("Selection cannot depend on its future selected choices")
    if role == "TEST":
        validate_selection_choices(choices)
    rows = []
    library = static_library()
    for source in range(8 if role == "SELECTION" else 16):
        for draw in range(2 if role == "SELECTION" else 4):
            for model in model_population():
                if role == "SELECTION":
                    cells = [(190, "fixed", index) for index in range(len(library))]
                else:
                    cells = [
                        (
                            budget,
                            policy,
                            choices[model["model_id"]][str(budget)]
                            if policy == "train_selected_fixed"
                            else None,
                        )
                        for budget in BUDGETS
                        for policy in POLICIES
                    ]
                for budget, policy, index in cells:
                    seed = int(
                        identity(
                            {
                                "namespace": namespace(role),
                                "role": role,
                                "source_id": source,
                                "draw": draw,
                                "budget": budget,
                                "stream": "whole_episode",
                            }
                        )[:15],
                        16,
                    )
                    rows.append(
                        EvaluationCase(
                            role,
                            model["model_id"],
                            policy,
                            index,
                            source,
                            draw,
                            budget,
                            seed,
                            namespace(role),
                        )
                    )
    expected = 15680 if role == "SELECTION" else 25600
    if len(rows) != expected or len({row.case_id for row in rows}) != expected:
        raise ValueError("Complete new evaluation population changed")
    return tuple(rows)


def protocol():
    return {
        "schema": SCHEMA,
        "namespace": NAMESPACE,
        "inherited_source_sha256": INHERITED_SOURCE,
        "inherited_source_files_unchanged": 111,
        "qualified_logmass_source_sha256": LOGMASS_SOURCE,
        "logmass_kernel_sha256": LOGMASS_KERNEL,
        "prior_logmass_numerical_qualification_sha256": PRIOR_LOGMASS_QUALIFICATION,
        "required_numeric_qualification": {
            "source_sha256": LOGMASS_SOURCE,
            "protocol_sha256": NUMERIC_PROTOCOL,
            "population_sha256": NUMERIC_POPULATION,
            "ordered_call_bindings_sha256": NUMERIC_CALL_BINDINGS,
            "kernel_api_attempts": 89,
            "autograd_calls": 114,
            "receipt_sha256": "explicit CLI input bound into the new 64-request qualification; no historical receipt automatically reused",
            "runtime": "all eighteen observed environment fields equal for numerical qualification, new model qualification and both formal arms",
            "raw_retention": "complete numerical archive must independently pass before neural dispatch",
        },
        "old_numeric_qualification_is_new_neural_qualification": False,
        "historical_registry_for_wiring_only_sha256": HISTORICAL_REGISTRY,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "initial_parameter_sha256": INITIAL_MODEL_SHA256,
        "initialization": "strict full tensor import of the four original initial packets; no cross-version head reinitialization; new execution snapshot and zero auxiliary critic for each arm",
        "target": "same_delivered_service_entropic_moment_plus_0.05_complete_anchor",
        "media_cv_coefficient": 1.0,
        "arms": ACTION_COEFFICIENTS,
        "actor_score_coefficient": {
            "F_raw": "canonical_text_RB_risk + 0.05*pre_emission_anchor",
            "baseline": "frozen prior canonical-risk history only",
            "F_used": "F_raw - baseline",
            "Q_raw": "baseline + q_psi(features,baseline)",
            "c_used": "q_psi.detach()",
        },
        "correction": "mean_episodes(sum_actual_stochastic_nodes(lambda*(delta-delta.detach()))); delta=sum_legal(p*c)-c[A]*logp[A]",
        "zero_head_and_zero_coefficient": "return exact original reference loss graph at every historical baseline",
        "model_optimizers": {
            "actor_lr": 1e-3,
            "generator_lr": 1e-5,
            "group_clip_norm": 5.0,
            "objective_groups": "one common scalar",
            "original_model_critics": "frozen",
        },
        "critic": {
            "actor_feature_width": 12120,
            "input_width_with_old_baseline": 12121,
            "parameters": 84854,
            "outputs": 7,
            "transform": "tanh(input)/sqrt(12121)",
            "init": "explicit zeros no RNG",
            "optimizer": "Adam",
            "lr": 1e-3,
            "betas": [0.9, 0.999],
            "eps": 1e-8,
            "weight_decay": 0.0,
            "clip_norm": 5.0,
            "label": "F_used",
            "updates": "one MSE step on detached actual current-batch nodes after model step, usable next batch only",
            "empty_node_batch": "no critic optimizer step",
            "trained_in_both_arms": True,
        },
        "policy": "uncoalesced original seven-action law with logical_zero clocks; physical costs retained",
        "TRAIN": {
            "runs": 16,
            "updates_per_run": UPDATES,
            "batch_size": BATCH_SIZE,
            "budgets": list(BUDGETS),
            "horizon": HORIZON,
            "requests": 2560,
            "namespace": namespace("TRAIN"),
            "same_ancestor_replicate_owned_streams_across_arms": True,
        },
        "SELECTION": {
            "models": 20,
            "candidates": 49,
            "sources": 8,
            "draws": 2,
            "requests": 15680,
            "execution_budget": 190,
            "choices": 100,
            "selection": "min service moment among affordable candidates, fixed-index tie break",
            "namespace": namespace("SELECTION"),
        },
        "TEST": {
            "models": 20,
            "sources": 16,
            "draws": 4,
            "budgets": list(BUDGETS),
            "policies": list(POLICIES),
            "requests": 25600,
            "requires_complete_frozen_selection": True,
            "namespace": namespace("TEST"),
        },
        "formal_total_requests": 43840,
        "primary_comparisons": "8 matched action1-minus-action0 dynamic service CE; each model dynamic-minus-own-selected-fixed and STOP",
        "greedy_comparisons": "descriptive",
        "metric": "one CE from the uniform pooled-budget exponential moment; secondary net_with_audit_close",
        "bootstrap": {
            "replicates": BOOTSTRAP_REPLICATES,
            "seed": BOOTSTRAP_SEED,
            "clusters": "16 sources shared over all models/arms/policies/metrics",
            "training_seed_coverage": False,
            "multiplicity_adjusted": False,
        },
        "qualification": {
            "models": 12,
            "historical_endpoints_only_for_wiring": True,
            "contexts": list(QUALIFICATION_CONTEXTS),
            "episode_parity_requests": 24,
            "finite_action_gradient_groups": 24,
            "actual_training_requests": 40,
            "actual_requests": 64,
            "actual_media_files": 256,
            "runs": 4,
            "updates_per_run": 2,
            "action_coefficient_schedule": list(QUALIFICATION_SCHEDULE),
            "formal_endpoint": False,
            "gradient_tolerance": GRADIENT_TOLERANCE,
            "finite_action_coefficients": list(FINITE_ACTION_COEFFICIENTS),
            "probe_critic": "fixed analytic nonzero parameters only for finite-law diagnostics; no outcome fitting",
            "all_named_gradient_forms_retained": True,
            "negative_controls": "record all theoretical/observed discrepancies and resolution coverage; never reseed",
            "raw_gradient_parameter_upper_bound_bytes": 938948160,
        },
        "runtime": "same newly qualified full runtime for both arms, initial models and all evaluation; old ROG results are external history only",
        "execution_failure": "retain full declared population, original attempt, partial state and complete bytes; no success filtering or replacement seeds",
        "checkpoint": "model+modelAdam+critic+criticAdam+criticprogress+baseline+RNG+source/runtime/run/prefix; safe strict restore",
        "checkpoint_transient_gradients": "not saved at complete step boundaries; both owners zero_grad(set_to_none=True) before their next update, exercised in qualification",
        "component_qualification": {
            "mathematical_and_wiring_tests": 6,
            "complete_population_statistical_tests": 5,
            "empty_node_critic_case": "explicit contract fixture; not an extra executed policy or model optimizer step",
        },
        "optimizer_accounting": "started and returned model/critic Adam calls are journaled independently of complete committed updates; failures retain partial state",
        "raw_complete_media_loss_parity_gradients": "byte comparisons and full tensor digests retained; the 24 finite-action probes separately retain every named raw gradient/None",
        "physical_gradient_or_global_optimality_or_test_advantage_claimed": False,
    }
