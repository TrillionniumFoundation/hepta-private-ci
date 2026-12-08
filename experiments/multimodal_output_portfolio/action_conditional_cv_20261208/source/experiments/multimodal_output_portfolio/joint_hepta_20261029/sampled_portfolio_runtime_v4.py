"""Paid live public selection under a separate, closed four-output profile.

The model/core/observer law derives from qualified sampled V3. This version
adds only registered numeric Q5/Q41 decisions within actual measured requests.
It is not compatible with old replay or checkpoint claims. An outer runner must
also measure the complete invocation, including preflight and audit-close write.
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
from .model import tensor_digest
from .model_v3 import ControlContext
from .runtime import cpu_seconds
from .sampled_model_v3 import PROFILE as STATE_PROFILE, SampledJointGeneratorV3
from .sampled_execution_contract_v3 import model_execution_snapshot, validate_observer
from .sampled_random_streams_v3 import SampledSeedPlan, core_stream_name, stream_seeds
from .sampled_runtime_v3 import make_sampled_profile
from .online_portfolio_policy_v4 import OnlinePortfolioPolicyV4, source_pins


PROFILE = "hepta.joint-generation.closed-online-portfolio-execution.v4"
TRAJECTORY_SCHEMA = "hepta.joint-output.online-portfolio-actual-trajectory.v4"


@dataclass
class OnlinePortfolioEpisodeV4:
    record: dict
    net_return: float
    terminal_state: object
    core_trace_files: list


def make_portfolio_profile():
    profile = make_sampled_profile(2, "logical_zero", True)
    profile.update(schema=PROFILE, ancestor_execution_schema=profile["schema"],
        registered_budget_service_credits=140, policy_class="closed_numeric_5_or_41_output_argmin",
        policy_actor_or_critic_execution=False, private_observer_in_policy_API=False,
        query_service_credits=0, query_CPU_wall_priced=True,
        query_cost_scope="subset_of_next_ledger_interval_not_an_additional_charge",
        full_invocation_cost_requires_outer_meter=True,
        initial_public_schedule="committed_before_first_content_transition",
        conditional_schedule="one_paid_shared_prefix_then_one_live_public_suffix_query",
        information_ablation="initial_ordered_and_feedback_coordinates; preserve_current_deterministic_history")
    profile["source_sha256"].update(source_pins())
    profile["source_sha256"][Path(__file__).name] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return profile


def execute_portfolio(model, public, observe, directory, *, selector, seed, source_id,
                      sampled_seed_plan, initial_credits=140, horizon=2,
                      deterministic_emission=False, declared_fault=None):
    if torch.is_grad_enabled():
        raise ValueError("Sampled deployed execution requires torch.no_grad(); training is a separate objective")
    if type(model) is not SampledJointGeneratorV3 or model.config.get("execution_profile") != STATE_PROFILE:
        raise ValueError("Only the explicit sampled-model profile is supported")
    if type(selector) is not OnlinePortfolioPolicyV4:
        raise ValueError("Only a registered closed numeric portfolio policy is supported")
    selector_snapshot = selector.snapshot()
    selector_sha = digest(selector_snapshot)
    strategy = selector.arm
    resource_observation = "logical_zero"
    if initial_credits != 140 or type(initial_credits) is not int or horizon != 2 or type(horizon) is not int:
        raise ValueError("The registered online profile fixes budget 140 and horizon 2")
    if model.observation != "full_public" or (selector.head is not None and selector.head.feature_width != model.feature_width):
        raise ValueError("Online predictors require the model's exact complete public feature schema")
    if type(sampled_seed_plan) is not SampledSeedPlan:
        raise ValueError("The online profile requires four independently declared runtime-owned streams")
    if declared_fault not in (None, "before_core", "after_core_trace", "after_readback", "before_query", "after_query"):
        raise ValueError("Unknown explicitly declared qualification fault")
    if type(seed) is not int or not 0 <= seed < 2 ** 63 or type(deterministic_emission) is not bool:
        raise ValueError("Integer random seed and explicit emission mode required")
    if len(public["image"]) != 1 or any(p.device.type != "cpu" or p.dtype != torch.float64 for p in model.parameters()):
        raise ValueError("Single-context CPU float64 execution is required")
    committed = selector.fixed_schedule if strategy == "global_fixed" else (("stop",) if strategy == "stop0" else None)
    seeds = stream_seeds(seed, sampled_seed_plan)
    seed_plan_receipt = None if sampled_seed_plan is None else sampled_seed_plan.receipt()
    if seed_plan_receipt is not None:
        sampled_seed_plan = SampledSeedPlan(**seed_plan_receipt)
    profile = make_portfolio_profile()
    tariff = dict(profile["physical_tariff"])
    budget = ServiceBudget(initial_credits)
    if not budget.affordable("encode"):
        raise InfeasibleBudget("Encoding must reserve a complete STOP and delivery")
    observer_identity = validate_observer(observe, source_id=source_id)
    execution_snapshot = model_execution_snapshot(model)
    execution_sha, observer_sha = digest(execution_snapshot), digest(observer_identity)
    if selector.expected_model_sha256 != execution_snapshot["parameter_state_sha256"]:
        raise ValueError("Public selector belongs to a different frozen generator/model")
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    started, started_cpu = time.perf_counter(), cpu_seconds()
    last_wall, last_cpu = started, started_cpu
    model_sha, auxiliary_sha = tensor_digest(model.state_dict()), auxiliary_snapshot_digest(model)
    config = json.loads(json.dumps(model.config, sort_keys=True, allow_nan=False)); config_sha = digest(config)
    input_sha = tensor_digest(public)
    streams = {name: torch.Generator(device="cpu").manual_seed(value) for name, value in seeds.items()}
    initial_rng_hashes = {name: tensor_digest(rng.get_state()) for name, rng in streams.items()}
    events, actions, traces, queries = [], [], [], []
    initial_features = None
    state, failure, observed, artifacts, sample_sha = None, None, -1., {}, None
    fault_triggered = False
    policy_identity = digest({"model": model_sha, "auxiliary": auxiliary_sha, "config": config_sha,
        "profile": profile, "strategy": strategy, "selector_snapshot_sha256": selector_sha,
        "execution_snapshot": execution_sha, "observer_snapshot": observer_sha,
        "initial_credits": initial_credits, "deterministic_emission": deterministic_emission,
        "declared_fault": declared_fault})

    def fault_at(point):
        nonlocal fault_triggered
        if declared_fault == point:
            fault_triggered = True
            raise RuntimeError("declared_qualification_fault:" + point)

    def record(action, before, after, details=None):
        nonlocal last_wall, last_cpu
        wall, cpu = time.perf_counter(), cpu_seconds()
        wall_delta, cpu_delta = wall - last_wall, max(0., cpu - last_cpu)
        physical = tariff["wall_second"] * wall_delta + tariff["cpu_second"] * cpu_delta
        events.append({"index": len(events), "action": action, "before": before.receipt(), "after": after.receipt(),
            "service_credits": FEES[action], "service_cost": FEES[action] * UNIT,
            "wall_seconds": wall_delta, "cpu_seconds": cpu_delta, "physical_cost": physical,
            "amount": physical + FEES[action] * UNIT, "details": details or {}})
        last_wall, last_cpu = wall, cpu

    def control():
        return ControlContext(remaining=budget.remaining * UNIT, initial=budget.initial * UNIT,
            horizon=horizon,
            elapsed_cpu_seconds=max(0., cpu_seconds() - started_cpu) if resource_observation == "measured" else 0.,
            elapsed_wall_seconds=time.perf_counter() - started if resource_observation == "measured" else 0.)

    def query_public(current, context, action_index):
        query_started_wall, query_started_cpu = time.perf_counter(), cpu_seconds()
        before_state = tensor_digest(current.tensors())
        before_rng = {name: tensor_digest(rng.get_state()) for name, rng in streams.items()}
        features = model.features(current, context).detach().clone()
        if strategy == "paid_prefix_input_history_q5":
            if initial_features is None:
                raise ValueError("Initial public cache is missing")
            features[:, :model.ordered_width] = initial_features[:, :model.ordered_width]
            metadata = model.ordered_width + model.public_width
            features[:, metadata:metadata + 3] = initial_features[:, metadata:metadata + 3]
        entry = {"index": len(queries), "action_index": action_index, "arm": strategy,
            "control": asdict(context), "feature_schema": "full_public_ordered_core_logical_clocks.v4",
            "feature_width": model.feature_width, "ordered_width": model.ordered_width,
            "public_width": model.public_width, "feature_sha256": tensor_digest(features[0]),
            "selector_sha256": selector_sha, "state_before_sha256": before_state,
            "rng_before_sha256": before_rng, "started_wall": query_started_wall,
            "started_cpu": query_started_cpu, "service_credits": 0, "choice": None, "failure": None}
        queries.append(entry)
        try:
            fault_at("before_query")
            # This copied numeric vector is the complete public selector API.
            # Neither the source ID, private observer nor any future RNG is passed.
            entry["choice"] = selector.query(features.numpy().copy())
            fault_at("after_query")
        except Exception as exc:
            entry["failure"] = f"{type(exc).__name__}:{exc}"
            raise
        finally:
            entry["state_after_sha256"] = tensor_digest(current.tensors())
            entry["rng_after_sha256"] = {name: tensor_digest(rng.get_state()) for name, rng in streams.items()}
            entry["wall_seconds"] = time.perf_counter() - query_started_wall
            entry["cpu_seconds"] = max(0., cpu_seconds() - query_started_cpu)
            entry["ledger_scope"] = "subset_of_next_action_or_control_failure_interval"
        if entry["state_after_sha256"] != before_state or entry["rng_after_sha256"] != before_rng:
            raise ValueError("An online public query mutated generation state or a runtime-owned RNG")
        json.dumps(entry, sort_keys=True, allow_nan=False)
        return entry

    before = budget; budget = budget.charge("encode")
    try:
        state = model.encode(public)
        if strategy == "paid_prefix_input_history_q5":
            initial_features = model.features(state, control()).detach().clone()
    except Exception as exc:
        failure = f"encode_failed:{type(exc).__name__}:{exc}"
    record("encode", before, budget)
    try:
        for index in range(horizon + 1) if failure is None else ():
            context = control(); service_mask = budget.mask()
            legal = model.action_mask(state, context, service_mask)
            query = None
            if strategy == "initial_public_q41" and index == 0:
                query = query_public(state, context, index)
                committed = tuple(query["choice"]["schedule"])
            elif strategy in {"paid_prefix_input_history_q5", "paid_prefix_innovation_q5"} and index == 1:
                if state.steps != 1 or state.core_transition_count != 1 or actions[0]["selected_action"] != "shared":
                    raise ValueError("Paid suffix selection requires its own actual single shared prefix")
                query = query_public(state, context, index)
                committed = ("shared", *query["choice"]["schedule"])
            requested = "shared" if committed is None else committed[min(index, len(committed) - 1)]
            if index == horizon and requested != "stop":
                raise ValueError("A committed complete schedule exceeded its declared horizon")
            selected = ACTIONS.index(requested)
            if not bool(legal[0, selected]):
                raise ValueError("A committed action is infeasible; no hidden replacement schedule is allowed")
            action = ACTIONS[selected]
            probabilities = [float(i == selected) for i in range(len(ACTIONS))]
            before = budget; budget = budget.charge(action)
            core_stream = core_stream_name(state.core_transition_count, sampled_seed_plan)
            core_rng = streams[core_stream]
            core_before = tensor_digest(core_rng.get_state())
            details = {"requested_action": requested, "selected_action": action, "stochastic_draw": False,
                "legal_mask": legal[0].tolist(), "joint_action_probabilities": probabilities, "control": asdict(context),
                "policy_head_executed": False, "public_policy_executed": query is not None,
                "public_query_index": None if query is None else query["index"],
                "before_state_sha256": tensor_digest(state.tensors()), "core_rng_before_sha256": core_before,
                "core_stream": core_stream}
            try:
                if action in ACTIONS[:5]:
                    fault_at("before_core")
                state, auxiliary = model.advance(state, action, public, core_generator=core_rng)
                details["transition"] = auxiliary["sampled_receipt"]
                if auxiliary["trace"]:
                    trace = {"schema": "hepta.sampled-core-transition-trace.v3", "action_index": index,
                        "action": action, "trace": auxiliary["trace"],
                        "kernel_log_mass": None}
                    if auxiliary["kernel_log_mass"] is not None:
                        raise ValueError("Deployed forward-only execution unexpectedly produced training scores")
                    path = directory / f"CORE-{index:03d}.pt"
                    torch.save(trace, path)
                    reopened = torch.load(path, weights_only=True, map_location="cpu")
                    if tensor_digest(reopened) != tensor_digest(trace):
                        raise ValueError("Actual sampled-core trace changed on write/readback")
                    descriptor = {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "tensor_tree_sha256": tensor_digest(reopened), "action_index": index, "action": action}
                    traces.append(descriptor); details["core_trace"] = descriptor
                    fault_at("after_core_trace")
            except Exception as exc:
                failure = f"transition_failed:{type(exc).__name__}:{exc}"
            details["core_rng_after_sha256"] = tensor_digest(core_rng.get_state())
            details["after_state_sha256"] = tensor_digest(state.tensors())
            record(action, before, budget, details); actions.append(details)
            if failure or action == "stop":
                break
    except Exception as exc:
        failure = f"controller_failed:{type(exc).__name__}:{exc}"
        record("control_failure", budget, budget, {"failure": failure})
    if budget.phase == "active":
        before = budget; budget = budget.charge("stop")
        record("stop", before, budget, {"failure_completion": True})
    before = budget; budget = budget.charge("delivery")
    if not failure:
        try:
            sampled, _, _ = model.sample(state, streams["emission"], deterministic=deterministic_emission)
            sample_sha = tensor_digest(sampled)
            readback, artifacts = write_read(sampled, directory / "outputs", 2048, 120)
            fault_at("after_readback")
            observed = float(observe(readback))
            if not math.isfinite(observed) or not -1 <= observed <= 1:
                raise ValueError("Terminal utility is outside the frozen range")
        except Exception as exc:
            failure, observed = f"delivery_failed:{type(exc).__name__}:{exc}", -1.
    parameters_unchanged = tensor_digest(model.state_dict()) == model_sha and digest(model.config) == config_sha
    auxiliary_unchanged = auxiliary_snapshot_digest(model) == auxiliary_sha
    source_unchanged = all(hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest() == pin
                           for name, pin in profile["source_sha256"].items())
    snapshot_errors = {}
    try:
        execution_unchanged = digest(model_execution_snapshot(model)) == execution_sha
    except Exception as exc:
        execution_unchanged = False
        snapshot_errors["model"] = f"{type(exc).__name__}:{exc}"
    try:
        observer_unchanged = digest(validate_observer(observe, source_id=source_id)) == observer_sha
    except Exception as exc:
        observer_unchanged = False
        snapshot_errors["observer"] = f"{type(exc).__name__}:{exc}"
    try:
        selector_unchanged = digest(selector.snapshot()) == selector_sha
    except Exception as exc:
        selector_unchanged = False
        snapshot_errors["public_selector"] = f"{type(exc).__name__}:{exc}"
    if not all((parameters_unchanged, auxiliary_unchanged, source_unchanged, execution_unchanged, observer_unchanged, selector_unchanged)):
        failure, observed = "online_portfolio_execution_snapshot_changed", -1.
    (directory / "AUDIT_DRAFT.json").write_text(json.dumps({"events": events, "artifacts": artifacts,
        "observed": observed, "failure": failure, "core_trace_files": traces}, sort_keys=True, allow_nan=False))
    record("delivery", before, budget, {"artifacts": artifacts, "failure": failure})
    replay = ServiceBudget(initial_credits)
    for event in events:
        if event["before"] != replay.receipt():
            raise ValueError("Broken service-credit prefix")
        replay = replay.charge(event["action"])
        if event["after"] != replay.receipt() or event["service_credits"] != FEES[event["action"]]:
            raise ValueError("Broken service-credit settlement")
    if replay != budget or budget.phase != "delivered":
        raise ValueError("Incomplete final settlement")
    actual_cost = math.fsum(event["amount"] for event in events); net = observed - actual_cost
    data = {"schema": TRAJECTORY_SCHEMA, "profile": profile, "profile_sha256": digest(profile),
        "parameter_snapshot_sha256": model_sha, "auxiliary_snapshot_sha256": auxiliary_sha,
        "model_execution_snapshot": execution_snapshot, "model_execution_snapshot_sha256": execution_sha,
        "observer_snapshot": observer_identity, "observer_snapshot_sha256": observer_sha,
        "model_config": config, "model_config_sha256": config_sha, "policy_snapshot_sha256": policy_identity,
        "input_sha256": input_sha, "source_id": source_id, "seeds": seeds, "strategy": strategy,
        "committed_actions": None if committed is None else list(committed),
        "public_selector_snapshot": selector_snapshot, "public_selector_snapshot_sha256": selector_sha,
        "public_selector_snapshot_unchanged": selector_unchanged, "public_queries": queries,
        "query_cost_counting": "physical_CPU_wall_subset_of_action_ledger; not_an_extra_charge",
        "sampled_seed_plan": seed_plan_receipt, "sampled_seed_plan_sha256": digest(seed_plan_receipt),
        "initial_rng_sha256": initial_rng_hashes,
        "final_rng_sha256": {name: tensor_digest(rng.get_state()) for name, rng in streams.items()},
        "events": events, "actions": actions, "budget": budget.receipt(), "core_trace_files": traces,
        "observed_utility": observed, "actual_cost": actual_cost, "net_return": net, "failure": failure,
        "service_cost": budget.spent * UNIT, "service_only_return": observed - budget.spent * UNIT,
        "service_only_return_scope": "separate_training_diagnostic; not_the_full_physical_cost_objective",
        "artifact_sha256": artifacts, "emitted_sample_sha256": sample_sha,
        "terminal_state_sha256": tensor_digest(state.tensors()) if state is not None else None,
        "service_budget_validated": True, "physical_hard_budget_claimed": False,
        "parameter_snapshot_unchanged": parameters_unchanged, "auxiliary_snapshot_unchanged": auxiliary_unchanged,
        "source_snapshot_unchanged": source_unchanged,
        "model_execution_snapshot_unchanged": execution_unchanged, "observer_snapshot_unchanged": observer_unchanged,
        "snapshot_errors": snapshot_errors, "declared_qualification_fault": declared_fault,
        "declared_fault_triggered": fault_triggered,
        "autograd_enabled_at_entry": False, "collected_learning_values": False,
        "emission_law": "degenerate_mean_argmax" if deterministic_emission else "stochastic",
        "semantic_qualification": False, "confirmation": False}
    trajectory = directory / "TRAJECTORY.json"
    trajectory.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")
    audit_cpu, audit_wall = max(0., cpu_seconds() - last_cpu), time.perf_counter() - last_wall
    data.update(audit_close_cpu_seconds=audit_cpu, audit_close_wall_seconds=audit_wall,
        net_with_audit_close=net - tariff["cpu_second"] * audit_cpu - tariff["wall_second"] * audit_wall)
    (directory / "AUDIT_CLOSE.json").write_text(json.dumps({"schema": "hepta.joint-output.online-portfolio-audit-close.v4",
        "trajectory_sha256": hashlib.sha256(trajectory.read_bytes()).hexdigest(),
        "audit_close_cpu_seconds": audit_cpu, "audit_close_wall_seconds": audit_wall,
        "net_with_audit_close": data["net_with_audit_close"],
        "scope": "delivery_meter_end_through_trajectory_write; excludes_this_receipt_write",
        "whole_process_cost_must_be_reported_separately": True}, sort_keys=True) + "\n")
    return OnlinePortfolioEpisodeV4(data, net, state, traces)
