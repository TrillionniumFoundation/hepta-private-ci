"""Explicit live pre-action capture for the new logmass replay owner.

The reference replay remains independently callable. This fork changes only
pre-action feature naming and frozen critic capture. No hooks, actor-state
stop-gradient, extra action draws, or current/future target access are used.
"""

from dataclasses import dataclass
from pathlib import Path

import torch

from .budget_v3 import ACTIONS, UNIT, ServiceBudget
from .contract import digest
from .execution_aux_v3 import auxiliary_snapshot_digest
from .media import read_bundle
from .model import tensor_digest
from .model_v3 import ControlContext
from .sampled_action_cv_execution_v1 import model_execution_snapshot, validate_observer
from .sampled_action_cv_reference_replay_v1 import (
    SampledLearningReplay,
    _read_episode,
    _require,
    _trace_noise,
    _validate_account,
)
from .sampled_random_streams_v3 import SampledSeedPlan, core_stream_name, stream_seeds


@dataclass(frozen=True)
class ActionNode:
    action_index: int
    selected_action: int
    features: torch.Tensor
    logits: torch.Tensor
    log_probabilities: torch.Tensor
    legal: torch.Tensor
    critic_residual_values: torch.Tensor
    before_state_sha256: str
    critic_snapshot_sha256: str


@dataclass(frozen=True)
class ActionLearningReplay:
    base: SampledLearningReplay
    action_nodes: tuple
    critic_snapshot_sha256: str


def replay_with_action_nodes(model, public, observer, directory, frozen_critic):
    """Rebuild scores at the exact frozen parameters; consume no global RNG.

    The graph is intended for a single first derivative, as required by the
    scalar implicit operator. No file, model parameter or execution clock is
    updated. Later optimization must occur only after all batch rows replay.
    """
    _require(torch.is_grad_enabled(), "Offline learning replay requires autograd")
    frozen_critic.validate()
    directory = Path(directory)
    record = _read_episode(directory)
    binding = frozen_critic.receipt["binding"]
    _require(
        binding["model_sha256"] == record["parameter_snapshot_sha256"]
        and binding["baseline_sha256"] == record["learning_baseline_sha256"]
        and binding["baseline_mean"]
        == float(record["learning_baseline_receipt"]["mean"]),
        "Pre-batch critic/model/baseline identity differs from this actual episode",
    )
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
    terms, nodes = [], []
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
            live_features = model.features(state, control)
            logits = model.actor(live_features)
            log_law = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
            _require(
                bool(torch.isfinite(log_law[legal]).all())
                and bool((log_law[legal].exp() > 0).all()),
                "A finite positive legal stochastic law is required",
            )
            frozen_values = frozen_critic.values(live_features)
            _require(
                frozen_values.shape == log_law.shape, "Critic action population differs"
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
            nodes.append(
                ActionNode(
                    action_index=index,
                    selected_action=selected,
                    features=live_features,
                    logits=logits,
                    log_probabilities=log_law,
                    legal=legal.detach().clone(),
                    critic_residual_values=frozen_values,
                    before_state_sha256=row["before_state_sha256"],
                    critic_snapshot_sha256=frozen_critic.receipt_sha256,
                )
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
    base = SampledLearningReplay(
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
    expected_indices = [
        i for i, row in enumerate(record["actions"]) if row["stochastic_draw"]
    ]
    _require(
        [node.action_index for node in nodes] == expected_indices,
        "Every actual stochastic decision requires exactly one pre-action node",
    )
    frozen_critic.validate()
    return ActionLearningReplay(base, tuple(nodes), frozen_critic.receipt_sha256)
