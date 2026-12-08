"""Explicit new terminal-coalescing runtime derived from unchanged sampled V3.

Three runtime-owned random streams separate policy, core innovations and final
emission. This executor is graph-free; it does not pretend the smooth kernel
gradient differentiates codecs, actual clocks or failure indicators. Learning
must use a separately declared reconstruction/objective, never a legacy replay.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import time

import torch

from .budget_v3 import ACTIONS, FEES, UNIT, InfeasibleBudget, ServiceBudget
from .contract import digest
from .execution_aux_v3 import auxiliary_snapshot_digest
from .media import write_read
from .model import EMISSION_SIGMA, tensor_digest
from .model_v3 import ControlContext
from .runtime import TARIFF, cpu_seconds
from .predictable_baseline_v3 import FrozenResidualBaseline
from .sampled_model_v3 import PROFILE as STATE_PROFILE, SampledJointGeneratorV3
from .sampled_execution_contract_v3 import model_execution_snapshot, validate_observer
from .sampled_random_streams_v3 import SampledSeedPlan, core_stream_name, stream_seeds
from .terminal_coalescing_policy_v1 import dominated, policy_laws, choose


PROFILE = "hepta.joint-generation.terminal-coalesced-execution.v1"
TRAJECTORY_SCHEMA = "hepta.joint-output.terminal-coalesced-actual-trajectory.v1"


@dataclass
class SampledEpisode:
    record: dict
    net_return: float
    terminal_state: object
    core_trace_files: list


def make_terminal_profile(
    horizon, resource_observation="logical_zero", segmented_core=False
):
    if type(horizon) is not int or not 0 <= horizon <= 64:
        raise ValueError("A finite integer execution horizon in [0,64] is required")
    if resource_observation != "logical_zero":
        raise ValueError(
            "The terminal-coalescing profile requires logical_zero policy clock features"
        )
    if type(segmented_core) is not bool:
        raise ValueError("Explicit random-stream segmentation mode required")
    names = (
        "sampled_runtime_v3.py",
        "sampled_model_v3.py",
        "sampled_hepta_core_v3.py",
        "sampled_hepta_torch_v3.py",
        "sampled_hepta_inference_v3.py",
        "sampled_hepta_kernel_v3.py",
        "hepta_transport_stability_v3.py",
        "sampled_execution_contract_v3.py",
        "sampled_random_streams_v3.py",
        "predictable_baseline_v3.py",
        "hepta_core.py",
        "model.py",
        "model_v3.py",
        "budget_v3.py",
        "media.py",
        "runtime.py",
        "execution_aux_v3.py",
        "contract.py",
        "../unified_20261028/profile.py",
        "terminal_coalescing_policy_v1.py",
        "terminal_coalescing_runtime_v1.py",
    )
    return {
        "schema": PROFILE,
        "state_schema": STATE_PROFILE,
        "horizon": horizon,
        "inherited_execution_profile": "hepta.joint-generation.sampled-execution.v3",
        "policy_coalescing": "sample_old_then_map_terminal_VERIFY;_greedy_maps_old_argmax",
        "effective_STOP_score": "logsumexp_original_VERIFY_and_STOP",
        "old_learning_replay_supported": False,
        "gamma": 2.0,
        "objective": "joint_restore_v1_post_codec",
        "utility_bounds": [-1.0, 1.0],
        "required_outputs": ["image", "audio", "video", "text"],
        "initial_stop": True,
        "service_fees": dict(FEES),
        "service_credit_tariff_value": UNIT,
        "physical_tariff": {k: TARIFF[k] for k in ("cpu_second", "wall_second")},
        "physical_time_hard_bound": False,
        "execution_autograd": False,
        "random_streams": (
            ["policy", "sampled_core_prefix", "sampled_core_continuation", "emission"]
            if segmented_core
            else ["policy", "sampled_core", "emission"]
        ),
        "core_stream_segmentation": "one_content_prefix_then_independent_continuation"
        if segmented_core
        else "one_episode_stream",
        "numerical_precision": "cpu_float64",
        "core_reset": "end_of_each_frozen_interval",
        "content_information": "public_input_and_realized_past_content_voltage_event_adaptation",
        "resource_information": "deterministic_service_ledger_and_steps; policy_resource_clock_features_zero",
        "resource_observation": resource_observation,
        "logical_zero_scope": "only_policy_clock_features_are_zero;_actual_cpu_wall_costs_are_still_measured_and_priced",
        "raw_innovations": "audit_only; never appended to policy features",
        "forced_stop": "no_actor_or_policy_RNG_when_STOP_is_forced_or_is_the_only_legal_action",
        "deployed_core_path": "forward_only; no implicit transport or training-score computation",
        "meter_boundary": "after_preflight_snapshots_and_directory_creation_through_delivery_readback_observer_final_snapshots_and_draft",
        "setup_and_final_seal_cost": "outer_runner_whole_process_receipt; not claimed_zero",
        "core_trace_completeness": "every_successful_content_transition; failures_retain_RNG_boundary_and_failure_record",
        "observer_access": "after_STOP_and_actual_four_file_readback_only",
        "emission": {"media_sigma": EMISSION_SIGMA, "text": "two_categorical_heads"},
        "kernel_gradient_of_full_cost_claimed": False,
        "semantic_qualification": False,
        "source_sha256": {
            name: hashlib.sha256(
                (Path(__file__).parent / name).read_bytes()
            ).hexdigest()
            for name in names
        },
    }


def execute_terminal_coalesced(
    model,
    public,
    observe,
    directory,
    *,
    seed,
    source_id,
    initial_credits=115,
    horizon=6,
    strategy="dynamic",
    fixed_actions=("shared", "image", "audio", "video", "text", "stop"),
    deterministic_emission=False,
    declared_fault=None,
    resource_observation="logical_zero",
    sampled_seed_plan=None,
    learning_baseline=None,
):
    if learning_baseline is not None:
        raise ValueError(
            "This new execution schema has no qualified training replay owner"
        )
    if torch.is_grad_enabled():
        raise ValueError(
            "Sampled deployed execution requires torch.no_grad(); training is a separate objective"
        )
    if (
        type(model) is not SampledJointGeneratorV3
        or model.config.get("execution_profile") != STATE_PROFILE
    ):
        raise ValueError("Only the explicit sampled-model profile is supported")
    if strategy not in {"dynamic", "greedy", "fixed", "stop0"}:
        raise ValueError("Unknown sampled execution strategy")
    if declared_fault not in (
        None,
        "before_core",
        "after_core_trace",
        "after_readback",
    ):
        raise ValueError("Unknown explicitly declared qualification fault")
    if (
        type(seed) is not int
        or not 0 <= seed < 2**63
        or type(deterministic_emission) is not bool
    ):
        raise ValueError("Integer random seed and explicit emission mode required")
    if not isinstance(fixed_actions, (tuple, list)):
        raise ValueError("A finite explicit fixed-action sequence is required")
    fixed_actions = tuple(fixed_actions)
    if (
        not fixed_actions
        or any(action not in ACTIONS for action in fixed_actions)
        or len(public["image"]) != 1
        or any(
            p.device.type != "cpu" or p.dtype != torch.float64
            for p in model.parameters()
        )
    ):
        raise ValueError(
            "Single-context CPU float64 execution and declared actions required"
        )
    seeds = stream_seeds(seed, sampled_seed_plan)
    seed_plan_receipt = (
        None if sampled_seed_plan is None else sampled_seed_plan.receipt()
    )
    if seed_plan_receipt is not None:
        sampled_seed_plan = SampledSeedPlan(**seed_plan_receipt)
    baseline_receipt = None
    if learning_baseline is not None:
        if (
            type(learning_baseline) is not FrozenResidualBaseline
            or resource_observation != "logical_zero"
            or learning_baseline.strength != 1.0
            or not math.isfinite(learning_baseline.mean)
            or type(learning_baseline.expected_episodes) is not int
            or learning_baseline.expected_episodes < 1
            or learning_baseline.update != learning_baseline.prior_updates
            or learning_baseline.prior_episodes < 0
        ):
            raise ValueError(
                "Learning needs one finite, pre-batch history snapshot and logical clocks"
            )
        baseline_receipt = json.loads(
            json.dumps(learning_baseline.receipt(), sort_keys=True, allow_nan=False)
        )
    baseline_sha = digest(baseline_receipt)
    profile = make_terminal_profile(
        horizon, resource_observation, sampled_seed_plan is not None
    )
    tariff = dict(profile["physical_tariff"])
    budget = ServiceBudget(initial_credits)
    if not budget.affordable("encode"):
        raise InfeasibleBudget("Encoding must reserve a complete STOP and delivery")
    observer_identity = validate_observer(observe, source_id=source_id)
    execution_snapshot = model_execution_snapshot(model)
    execution_sha, observer_sha = digest(execution_snapshot), digest(observer_identity)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    started, started_cpu = time.perf_counter(), cpu_seconds()
    last_wall, last_cpu = started, started_cpu
    model_sha, auxiliary_sha = (
        tensor_digest(model.state_dict()),
        auxiliary_snapshot_digest(model),
    )
    config = json.loads(json.dumps(model.config, sort_keys=True, allow_nan=False))
    config_sha = digest(config)
    input_sha = tensor_digest(public)
    streams = {
        name: torch.Generator(device="cpu").manual_seed(value)
        for name, value in seeds.items()
    }
    initial_rng_hashes = {
        name: tensor_digest(rng.get_state()) for name, rng in streams.items()
    }
    events, actions, traces = [], [], []
    state, failure, observed, artifacts, sample_sha = None, None, -1.0, {}, None
    fault_triggered = False
    policy_identity = digest(
        {
            "model": model_sha,
            "auxiliary": auxiliary_sha,
            "config": config_sha,
            "profile": profile,
            "strategy": strategy,
            "fixed_actions": fixed_actions,
            "execution_snapshot": execution_sha,
            "observer_snapshot": observer_sha,
            "learning_baseline_sha256": baseline_sha,
            "initial_credits": initial_credits,
            "deterministic_emission": deterministic_emission,
            "declared_fault": declared_fault,
        }
    )

    def fault_at(point):
        nonlocal fault_triggered
        if declared_fault == point:
            fault_triggered = True
            raise RuntimeError("declared_qualification_fault:" + point)

    def record(action, before, after, details=None):
        nonlocal last_wall, last_cpu
        wall, cpu = time.perf_counter(), cpu_seconds()
        wall_delta, cpu_delta = wall - last_wall, max(0.0, cpu - last_cpu)
        physical = tariff["wall_second"] * wall_delta + tariff["cpu_second"] * cpu_delta
        events.append(
            {
                "index": len(events),
                "action": action,
                "before": before.receipt(),
                "after": after.receipt(),
                "service_credits": FEES[action],
                "service_cost": FEES[action] * UNIT,
                "wall_seconds": wall_delta,
                "cpu_seconds": cpu_delta,
                "physical_cost": physical,
                "amount": physical + FEES[action] * UNIT,
                "details": details or {},
            }
        )
        last_wall, last_cpu = wall, cpu

    def control():
        return ControlContext(
            remaining=budget.remaining * UNIT,
            initial=budget.initial * UNIT,
            horizon=horizon,
            elapsed_cpu_seconds=max(0.0, cpu_seconds() - started_cpu)
            if resource_observation == "measured"
            else 0.0,
            elapsed_wall_seconds=time.perf_counter() - started
            if resource_observation == "measured"
            else 0.0,
        )

    before = budget
    budget = budget.charge("encode")
    try:
        state = model.encode(public)
    except Exception as exc:
        failure = f"encode_failed:{type(exc).__name__}:{exc}"
    record("encode", before, budget)
    try:
        for index in range(horizon + 1) if failure is None else ():
            context = control()
            service_mask = budget.mask()
            legal = model.action_mask(state, context, service_mask)
            forced_stop = (
                strategy == "stop0" or index == horizon or int(legal[0].sum()) == 1
            )
            log_law, law, decision = None, None, None
            dominated_now = False
            policy_before = tensor_digest(streams["policy"].get_state())
            need_head = strategy in {"dynamic", "greedy"} and not forced_stop
            if need_head:
                dominated_now = dominated(
                    remaining=budget.remaining,
                    steps=state.steps,
                    horizon=horizon,
                    fresh=state.verify_fresh,
                    stopped=state.stopped,
                )
                logits = model.actor(model.features(state, context))
                law = policy_laws(logits, legal, coalesce=dominated_now)
                log_law = law.latent_log_probabilities
            requested = (
                fixed_actions[min(index, len(fixed_actions) - 1)]
                if strategy == "fixed"
                else None
            )
            if forced_stop:
                selected = ACTIONS.index("stop")
            elif strategy == "fixed":
                selected = ACTIONS.index(requested)
                if not bool(legal[0, selected]):
                    selected = ACTIONS.index("stop")
            else:
                decision = choose(law, strategy=strategy, generator=streams["policy"])
                selected = decision.effective_index
            if not bool(legal[0, selected]):
                raise ValueError("Selected action is not feasible")
            action = ACTIONS[selected]
            stochastic = strategy == "dynamic" and not forced_stop
            probabilities = (
                law.effective_log_probabilities.exp()[0].tolist()
                if stochastic
                else [float(i == selected) for i in range(len(ACTIONS))]
            )
            before = budget
            budget = budget.charge(action)
            core_stream = core_stream_name(
                state.core_transition_count, sampled_seed_plan
            )
            core_rng = streams[core_stream]
            core_before = tensor_digest(core_rng.get_state())
            details = {
                "requested_action": requested,
                "selected_action": action,
                "stochastic_draw": stochastic,
                "legal_mask": legal[0].tolist(),
                "joint_action_probabilities": probabilities,
                "control": asdict(context),
                "policy_head_executed": need_head,
                "before_state_sha256": tensor_digest(state.tensors()),
                "core_rng_before_sha256": core_before,
                "core_stream": core_stream,
                "coalescing_admissible": dominated_now,
                "latent_selected_action": ACTIONS[decision.latent_index]
                if decision is not None
                else action,
                "terminal_VERIFY_mapped": decision is not None
                and decision.latent_index == ACTIONS.index("verify")
                and selected == ACTIONS.index("stop"),
                "base_policy_probabilities": log_law.exp()[0].tolist()
                if need_head
                else None,
                "effective_policy_probabilities": law.effective_log_probabilities.exp()[
                    0
                ].tolist()
                if need_head
                else None,
                "effective_legal_mask": law.effective_legal_mask[0].tolist()
                if need_head
                else legal[0].tolist(),
                "latent_log_probability": float(log_law[0, decision.latent_index])
                if stochastic
                else 0.0,
                "effective_log_probability": float(
                    law.effective_log_probabilities[0, selected]
                )
                if stochastic
                else 0.0,
                "policy_rng_before_sha256": policy_before,
                "policy_rng_after_sha256": tensor_digest(streams["policy"].get_state()),
            }
            try:
                if action in ACTIONS[:5]:
                    fault_at("before_core")
                state, auxiliary = model.advance(
                    state, action, public, core_generator=core_rng
                )
                details["transition"] = auxiliary["sampled_receipt"]
                if auxiliary["trace"]:
                    trace = {
                        "schema": "hepta.sampled-core-transition-trace.v3",
                        "action_index": index,
                        "action": action,
                        "trace": auxiliary["trace"],
                        "kernel_log_mass": None,
                    }
                    if auxiliary["kernel_log_mass"] is not None:
                        raise ValueError(
                            "Deployed forward-only execution unexpectedly produced training scores"
                        )
                    path = directory / f"CORE-{index:03d}.pt"
                    torch.save(trace, path)
                    reopened = torch.load(path, weights_only=True, map_location="cpu")
                    if tensor_digest(reopened) != tensor_digest(trace):
                        raise ValueError(
                            "Actual sampled-core trace changed on write/readback"
                        )
                    descriptor = {
                        "path": path.name,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "tensor_tree_sha256": tensor_digest(reopened),
                        "action_index": index,
                        "action": action,
                    }
                    traces.append(descriptor)
                    details["core_trace"] = descriptor
                    fault_at("after_core_trace")
            except Exception as exc:
                failure = f"transition_failed:{type(exc).__name__}:{exc}"
            details["core_rng_after_sha256"] = tensor_digest(core_rng.get_state())
            details["after_state_sha256"] = tensor_digest(state.tensors())
            record(action, before, budget, details)
            actions.append(details)
            if failure or action == "stop":
                break
    except Exception as exc:
        failure = f"controller_failed:{type(exc).__name__}:{exc}"
        record("control_failure", budget, budget, {"failure": failure})
    if budget.phase == "active":
        before = budget
        budget = budget.charge("stop")
        record("stop", before, budget, {"failure_completion": True})
    before = budget
    budget = budget.charge("delivery")
    if not failure:
        try:
            sampled, _, _ = model.sample(
                state, streams["emission"], deterministic=deterministic_emission
            )
            sample_sha = tensor_digest(sampled)
            readback, artifacts = write_read(sampled, directory / "outputs", 2048, 120)
            fault_at("after_readback")
            observed = float(observe(readback))
            if not math.isfinite(observed) or not -1 <= observed <= 1:
                raise ValueError("Terminal utility is outside the frozen range")
        except Exception as exc:
            failure, observed = f"delivery_failed:{type(exc).__name__}:{exc}", -1.0
    parameters_unchanged = (
        tensor_digest(model.state_dict()) == model_sha
        and digest(model.config) == config_sha
    )
    auxiliary_unchanged = auxiliary_snapshot_digest(model) == auxiliary_sha
    source_unchanged = all(
        hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest() == pin
        for name, pin in profile["source_sha256"].items()
    )
    snapshot_errors = {}
    try:
        execution_unchanged = digest(model_execution_snapshot(model)) == execution_sha
    except Exception as exc:
        execution_unchanged = False
        snapshot_errors["model"] = f"{type(exc).__name__}:{exc}"
    try:
        observer_unchanged = (
            digest(validate_observer(observe, source_id=source_id)) == observer_sha
        )
    except Exception as exc:
        observer_unchanged = False
        snapshot_errors["observer"] = f"{type(exc).__name__}:{exc}"
    if not all(
        (
            parameters_unchanged,
            auxiliary_unchanged,
            source_unchanged,
            execution_unchanged,
            observer_unchanged,
        )
    ):
        failure, observed = "sampled_execution_snapshot_changed", -1.0
    (directory / "AUDIT_DRAFT.json").write_text(
        json.dumps(
            {
                "events": events,
                "artifacts": artifacts,
                "observed": observed,
                "failure": failure,
                "core_trace_files": traces,
            },
            sort_keys=True,
            allow_nan=False,
        )
    )
    record("delivery", before, budget, {"artifacts": artifacts, "failure": failure})
    replay = ServiceBudget(initial_credits)
    for event in events:
        if event["before"] != replay.receipt():
            raise ValueError("Broken service-credit prefix")
        replay = replay.charge(event["action"])
        if (
            event["after"] != replay.receipt()
            or event["service_credits"] != FEES[event["action"]]
        ):
            raise ValueError("Broken service-credit settlement")
    if replay != budget or budget.phase != "delivered":
        raise ValueError("Incomplete final settlement")
    actual_cost = math.fsum(event["amount"] for event in events)
    net = observed - actual_cost
    data = {
        "schema": TRAJECTORY_SCHEMA,
        "profile": profile,
        "profile_sha256": digest(profile),
        "parameter_snapshot_sha256": model_sha,
        "auxiliary_snapshot_sha256": auxiliary_sha,
        "model_execution_snapshot": execution_snapshot,
        "model_execution_snapshot_sha256": execution_sha,
        "observer_snapshot": observer_identity,
        "observer_snapshot_sha256": observer_sha,
        "model_config": config,
        "model_config_sha256": config_sha,
        "policy_snapshot_sha256": policy_identity,
        "input_sha256": input_sha,
        "source_id": source_id,
        "seeds": seeds,
        "strategy": strategy,
        "fixed_actions": list(fixed_actions),
        "sampled_seed_plan": seed_plan_receipt,
        "sampled_seed_plan_sha256": digest(seed_plan_receipt),
        "learning_baseline_receipt": baseline_receipt,
        "learning_baseline_sha256": baseline_sha,
        "initial_rng_sha256": initial_rng_hashes,
        "final_rng_sha256": {
            name: tensor_digest(rng.get_state()) for name, rng in streams.items()
        },
        "events": events,
        "actions": actions,
        "budget": budget.receipt(),
        "core_trace_files": traces,
        "observed_utility": observed,
        "actual_cost": actual_cost,
        "net_return": net,
        "failure": failure,
        "service_cost": budget.spent * UNIT,
        "service_only_return": observed - budget.spent * UNIT,
        "service_only_return_scope": "separate_training_diagnostic; not_the_full_physical_cost_objective",
        "artifact_sha256": artifacts,
        "emitted_sample_sha256": sample_sha,
        "terminal_state_sha256": tensor_digest(state.tensors())
        if state is not None
        else None,
        "service_budget_validated": True,
        "physical_hard_budget_claimed": False,
        "parameter_snapshot_unchanged": parameters_unchanged,
        "auxiliary_snapshot_unchanged": auxiliary_unchanged,
        "source_snapshot_unchanged": source_unchanged,
        "model_execution_snapshot_unchanged": execution_unchanged,
        "observer_snapshot_unchanged": observer_unchanged,
        "snapshot_errors": snapshot_errors,
        "declared_qualification_fault": declared_fault,
        "declared_fault_triggered": fault_triggered,
        "autograd_enabled_at_entry": False,
        "collected_learning_values": False,
        "emission_law": "degenerate_mean_argmax"
        if deterministic_emission
        else "stochastic",
        "semantic_qualification": False,
        "confirmation": False,
    }
    trajectory = directory / "TRAJECTORY.json"
    trajectory.write_text(
        json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    audit_cpu, audit_wall = (
        max(0.0, cpu_seconds() - last_cpu),
        time.perf_counter() - last_wall,
    )
    data.update(
        audit_close_cpu_seconds=audit_cpu,
        audit_close_wall_seconds=audit_wall,
        net_with_audit_close=net
        - tariff["cpu_second"] * audit_cpu
        - tariff["wall_second"] * audit_wall,
    )
    (directory / "AUDIT_CLOSE.json").write_text(
        json.dumps(
            {
                "schema": "hepta.joint-output.terminal-coalesced-audit-close.v1",
                "trajectory_sha256": hashlib.sha256(
                    trajectory.read_bytes()
                ).hexdigest(),
                "audit_close_cpu_seconds": audit_cpu,
                "audit_close_wall_seconds": audit_wall,
                "net_with_audit_close": data["net_with_audit_close"],
                "scope": "delivery_meter_end_through_trajectory_write; excludes_this_receipt_write",
                "whole_process_cost_must_be_reported_separately": True,
            },
            sort_keys=True,
        )
        + "\n"
    )
    return SampledEpisode(data, net, state, traces)
