# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Read-only, source-bound learning replay for logical-clock sampled episodes.

Actual four-file delivery is performed by the graph-free runtime. This module
reconstructs its content law and conditional scores offline. It deliberately
rejects unsupported failures, greedy argmax actions, deterministic emission and
measured-clock policies. A caller must preserve/reject a whole training batch
on replay failure; selecting successful rows would change the training law.

The exact-arithmetic gradient claim concerns an explicitly declared ideal
service-cost law. This implementation has finite-precision transport guards and
does not identify direct physical timing/fault effects. Full actual returns
remain in the original episode and are never overwritten with service returns.
"""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import torch

from .budget_v3 import ACTIONS, FEES, UNIT, ServiceBudget
from .contract import digest
from .execution_aux_v3 import auxiliary_snapshot_digest
from .media import read_bundle
from .model import tensor_digest
from .model_v3 import ControlContext
from .sampled_action_cv_execution_v1 import model_execution_snapshot, validate_observer
from .sampled_action_cv_runtime_v1 import TRAJECTORY_SCHEMA, make_sampled_profile
from .sampled_random_streams_v3 import SampledSeedPlan, core_stream_name, stream_seeds


class UnsupportedSampledReplay(ValueError):
    """Keep the admitted episode and stop/reject the complete learning batch."""


@dataclass
class SampledLearningReplay:
    record: dict
    terminal_state: object
    readback: dict
    action_log_probability: torch.Tensor
    kernel_log_probability: torch.Tensor
    media_log_probability: torch.Tensor
    text_log_probability: torch.Tensor
    joint_log_probability: torch.Tensor
    conditional_scores: list


def _require(condition, message):
    if not condition:
        raise UnsupportedSampledReplay(message)


def _read_episode(directory):
    raw = (directory / "TRAJECTORY.json").read_bytes()
    record = json.loads(raw)
    close = json.loads((directory / "AUDIT_CLOSE.json").read_text())
    _require(
        close["trajectory_sha256"] == hashlib.sha256(raw).hexdigest(),
        "Trajectory/audit seal changed",
    )
    _require(
        record.get("schema") == TRAJECTORY_SCHEMA,
        "An old or unknown episode schema is not a sampled replay",
    )
    _require(
        record["failure"] is None,
        "Failed episodes require an explicit fault-law gradient; never drop this row",
    )
    _require(
        record.get("declared_qualification_fault") is None,
        "Qualification faults are not training trajectories",
    )
    _require(
        record["profile"].get("resource_observation") == "logical_zero",
        "Observed hardware clocks are not an identified differentiable transition law",
    )
    _require(
        record["emission_law"] == "stochastic",
        "Degenerate diagnostic emission is not a likelihood-ratio sample",
    )
    _require(
        record["strategy"] in {"dynamic", "fixed", "stop0"},
        "Greedy argmax is not the declared sampled policy",
    )
    _require(
        record["profile_sha256"] == digest(record["profile"]),
        "Execution profile digest changed",
    )
    segmented = record.get("sampled_seed_plan") is not None
    _require(
        record["profile"]
        == make_sampled_profile(
            record["profile"]["horizon"], "logical_zero", segmented
        ),
        "The complete supported execution profile differs",
    )
    for name, pin in record["profile"]["source_sha256"].items():
        _require(
            hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            == pin,
            "Frozen source differs: " + name,
        )
    _require(
        close.get("schema") == "hepta.joint-output.action-cv-logmass-audit-close.v1",
        "Unknown audit-close schema",
    )
    cpu, wall = close["audit_close_cpu_seconds"], close["audit_close_wall_seconds"]
    _require(
        type(cpu) in (int, float)
        and type(wall) in (int, float)
        and math.isfinite(cpu)
        and math.isfinite(wall)
        and cpu >= 0
        and wall >= 0,
        "Invalid measured audit-close costs",
    )
    expected_net = (
        record["net_return"] - record["profile"]["physical_tariff"]["cpu_second"] * cpu
    )
    expected_net -= record["profile"]["physical_tariff"]["wall_second"] * wall
    _require(
        close["net_with_audit_close"] == expected_net,
        "Measured audit-close return changed",
    )
    record.update(
        audit_close_cpu_seconds=cpu,
        audit_close_wall_seconds=wall,
        net_with_audit_close=expected_net,
    )
    return record


def _validate_account(record):
    budget = ServiceBudget(record["budget"]["initial_service_credits"])
    for event in record["events"]:
        _require(event["before"] == budget.receipt(), "Broken service account prefix")
        budget = budget.charge(event["action"])
        _require(
            event["after"] == budget.receipt()
            and event["service_credits"] == FEES[event["action"]],
            "Broken service account settlement",
        )
        _require(
            event["service_cost"] == FEES[event["action"]] * UNIT,
            "Service tariff changed",
        )
        expected = math.fsum(
            (
                record["profile"]["physical_tariff"]["cpu_second"]
                * event["cpu_seconds"],
                record["profile"]["physical_tariff"]["wall_second"]
                * event["wall_seconds"],
            )
        )
        _require(
            event["cpu_seconds"] >= 0
            and event["wall_seconds"] >= 0
            and abs(expected - event["physical_cost"]) <= 1e-15,
            "Recorded physical cost does not match the frozen tariff",
        )
        _require(
            event["amount"] == event["physical_cost"] + event["service_cost"],
            "Event amount changed",
        )
    _require(
        budget.phase == "delivered" and record["budget"] == budget.receipt(),
        "Incomplete final delivery",
    )
    _require(
        record["actual_cost"] == math.fsum(row["amount"] for row in record["events"]),
        "Total actual cost changed",
    )
    _require(
        record["net_return"] == record["observed_utility"] - record["actual_cost"],
        "Full return changed",
    )
    _require(
        record["service_cost"] == budget.spent * UNIT
        and record["service_only_return"]
        == record["observed_utility"] - budget.spent * UNIT,
        "Separate service diagnostic changed",
    )


def _trace_noise(directory, row, core_rng, *, depth, width):
    descriptor = row["core_trace"]
    expected_name = f"CORE-{descriptor['action_index']:03d}.pt"
    _require(descriptor["path"] == expected_name, "Noncanonical core trace path")
    path = directory / expected_name
    _require(
        hashlib.sha256(path.read_bytes()).hexdigest() == descriptor["sha256"],
        "Core trace file changed",
    )
    payload = torch.load(path, weights_only=True, map_location="cpu")
    _require(
        tensor_digest(payload) == descriptor["tensor_tree_sha256"],
        "Core trace tensor tree changed",
    )
    _require(
        payload["action"] == row["selected_action"] and len(payload["trace"]) == depth,
        "Trace does not cover this action and every layer",
    )
    _require(
        tensor_digest(core_rng.get_state()) == row["core_rng_before_sha256"],
        "Core RNG prefix changed",
    )
    innovations = []
    for layer in payload["trace"]:
        _require(
            bool(layer["active"].all()) and tuple(layer["active"].shape) == (1, width),
            "This generation profile requires one complete positive-duration layer",
        )
        gaussian = torch.randn((1, width), dtype=torch.float64, generator=core_rng)
        uniform = torch.rand((1, width), dtype=torch.float64, generator=core_rng)
        _require(
            torch.equal(gaussian, layer["gaussian"])
            and torch.equal(uniform, layer["uniform"]),
            "Recorded innovations do not belong to the declared core stream",
        )
        innovations.append({"gaussian": gaussian, "uniform": uniform})
    _require(
        tensor_digest(core_rng.get_state()) == row["core_rng_after_sha256"],
        "Core RNG suffix changed",
    )
    return innovations


def replay_sampled(model, public, observer, directory):
    """Rebuild scores at the exact frozen parameters; consume no global RNG.

    The graph is intended for a single first derivative, as required by the
    scalar implicit operator. No file, model parameter or execution clock is
    updated. Later optimization must occur only after all batch rows replay.
    """
    _require(torch.is_grad_enabled(), "Offline learning replay requires autograd")
    directory = Path(directory)
    record = _read_episode(directory)
    _validate_account(record)
    _require(
        digest(model_execution_snapshot(model))
        == record["model_execution_snapshot_sha256"],
        "Model behavior/parameter/environment snapshot changed",
    )
    _require(
        digest(record["model_execution_snapshot"])
        == record["model_execution_snapshot_sha256"],
        "Recorded model metadata changed",
    )
    _require(
        tensor_digest(model.state_dict()) == record["parameter_snapshot_sha256"]
        and auxiliary_snapshot_digest(model) == record["auxiliary_snapshot_sha256"]
        and model.config == record["model_config"]
        and digest(model.config) == record["model_config_sha256"],
        "Inconsistent model/auxiliary/configuration identity",
    )
    _require(
        digest(validate_observer(observer, source_id=record["source_id"]))
        == record["observer_snapshot_sha256"],
        "Private observer registration changed",
    )
    _require(
        digest(record["observer_snapshot"]) == record["observer_snapshot_sha256"],
        "Recorded observer metadata changed",
    )
    _require(
        digest(record["learning_baseline_receipt"])
        == record["learning_baseline_sha256"],
        "Frozen baseline metadata changed",
    )
    _require(
        digest(record["sampled_seed_plan"]) == record["sampled_seed_plan_sha256"],
        "Frozen stream plan changed",
    )
    plan = (
        None
        if record["sampled_seed_plan"] is None
        else SampledSeedPlan(**record["sampled_seed_plan"])
    )
    _require(
        stream_seeds(record["seeds"]["policy"], plan) == record["seeds"],
        "Named seed identities changed",
    )
    expected_policy = digest(
        {
            "model": record["parameter_snapshot_sha256"],
            "auxiliary": record["auxiliary_snapshot_sha256"],
            "config": record["model_config_sha256"],
            "profile": record["profile"],
            "strategy": record["strategy"],
            "fixed_actions": record["fixed_actions"],
            "execution_snapshot": record["model_execution_snapshot_sha256"],
            "observer_snapshot": record["observer_snapshot_sha256"],
            "learning_baseline_sha256": record["learning_baseline_sha256"],
            "initial_credits": record["budget"]["initial_service_credits"],
            "deterministic_emission": False,
            "declared_fault": None,
        }
    )
    _require(
        expected_policy == record["policy_snapshot_sha256"],
        "Policy/randomness/baseline identity changed",
    )
    _require(tensor_digest(public) == record["input_sha256"], "Public input changed")
    readback, identities = read_bundle(directory / "outputs")
    _require(identities == record["artifact_sha256"], "Actual delivered media changed")
    _require(
        observer(readback) == record["observed_utility"],
        "Actual post-codec utility changed",
    )
    rngs = {
        name: torch.Generator().manual_seed(seed)
        for name, seed in record["seeds"].items()
    }
    _require(
        {name: tensor_digest(rng.get_state()) for name, rng in rngs.items()}
        == record["initial_rng_sha256"],
        "Initial random stream identities changed",
    )
    state = model.encode(public)
    action_score, kernel_score = state.shared.new_zeros(()), state.shared.new_zeros(())
    terms = []
    _require(
        record["core_trace_files"]
        == [
            row["core_trace"]
            for row in record["actions"]
            if row["selected_action"] in ACTIONS[:5]
        ],
        "Incomplete or extraneous trace inventory",
    )
    budget = ServiceBudget(record["budget"]["initial_service_credits"]).charge("encode")
    for index, row in enumerate(record["actions"]):
        _require(
            tensor_digest(state.tensors()) == row["before_state_sha256"],
            "Forward prefix state differs",
        )
        control = ControlContext(**row["control"])
        _require(
            control.elapsed_cpu_seconds == control.elapsed_wall_seconds == 0.0,
            "Nonlogical clock leaked into replay",
        )
        _require(
            control.remaining == budget.remaining * UNIT
            and control.initial == budget.initial * UNIT
            and control.horizon == record["profile"]["horizon"],
            "Control budget/horizon changed",
        )
        legal = model.action_mask(state, control, budget.mask())
        _require(legal[0].tolist() == row["legal_mask"], "Feasible action set changed")
        forced = (
            record["strategy"] == "stop0"
            or index == control.horizon
            or int(legal.sum()) == 1
        )
        selected = ACTIONS.index(row["selected_action"])
        stochastic = record["strategy"] == "dynamic" and not forced
        _require(
            row["stochastic_draw"] == stochastic
            and row["policy_head_executed"] == stochastic,
            "Policy query/draw contract changed",
        )
        if stochastic:
            log_law = (
                model.actor(model.features(state, control))
                .masked_fill(~legal, -torch.inf)
                .log_softmax(-1)
            )
            _require(
                log_law.exp()[0].tolist() == row["joint_action_probabilities"],
                "Conditional action law changed",
            )
            replayed_action = int(
                torch.multinomial(log_law.exp(), 1, generator=rngs["policy"]).item()
            )
            _require(
                replayed_action == selected,
                "Owned policy stream selected a different action",
            )
            term = log_law[0, selected]
            action_score = action_score + term
            terms.append(
                {"kind": "action", "action_index": index, "log_probability": term}
            )
        else:
            requested = (
                record["fixed_actions"][min(index, len(record["fixed_actions"]) - 1)]
                if record["strategy"] == "fixed"
                else "stop"
            )
            expected = (
                ACTIONS.index("stop")
                if forced or not bool(legal[0, ACTIONS.index(requested)])
                else ACTIONS.index(requested)
            )
            _require(expected == selected, "Fixed/forced action law changed")
        innovations = None
        stream = core_stream_name(state.core_transition_count, plan)
        _require(
            row["core_stream"] == stream, "The prefix/future stream boundary changed"
        )
        core_rng = rngs[stream]
        if row["selected_action"] in ACTIONS[:5]:
            _require(
                row["core_trace"]["action_index"] == index, "Trace action index changed"
            )
            innovations = _trace_noise(
                directory, row, core_rng, depth=model.config["depth"], width=model.width
            )
        else:
            _require(
                row["core_rng_before_sha256"]
                == row["core_rng_after_sha256"]
                == tensor_digest(core_rng.get_state()),
                "STOP/verification consumed core randomness",
            )
        state, auxiliary = model.advance(
            state, row["selected_action"], public, innovations=innovations
        )
        _require(
            tensor_digest(state.tensors()) == row["after_state_sha256"],
            "Forward replay state differs",
        )
        for layer, term in enumerate(auxiliary["kernel_log_mass"][0]):
            if innovations is not None:
                kernel_score = kernel_score + term
                terms.append(
                    {
                        "kind": "kernel",
                        "action_index": index,
                        "layer": layer,
                        "log_probability": term,
                    }
                )
        budget = budget.charge(row["selected_action"])
    _require(state.stopped and budget.phase == "stopped", "No valid STOP prefix")
    _require(
        tensor_digest(state.tensors()) == record["terminal_state_sha256"],
        "Terminal state differs",
    )
    sampled, _, emission_score = model.sample(state, rngs["emission"])
    _require(
        tensor_digest(sampled) == record["emitted_sample_sha256"],
        "Terminal emission draw differs",
    )
    _require(
        {name: tensor_digest(rng.get_state()) for name, rng in rngs.items()}
        == record["final_rng_sha256"],
        "Final random streams differ",
    )
    raw = model.outputs(state)
    text_score = sum(
        logits.log_softmax(-1).gather(1, sampled["text"][:, i : i + 1]).sum()
        for i, logits in enumerate(raw["text"])
    )
    media_score = emission_score.sum() - text_score
    return SampledLearningReplay(
        record,
        state,
        readback,
        action_score,
        kernel_score,
        media_score,
        text_score,
        action_score + kernel_score + emission_score.sum(),
        terms,
    )
