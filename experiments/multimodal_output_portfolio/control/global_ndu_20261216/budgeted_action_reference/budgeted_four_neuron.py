"""Small CPU/F64 active-channel policy reference; no training or RNG.

Named channels are TEXT/AUDIO/IMAGE/VIDEO. Only the selected channel evolves.
Logical deployment work units are declared costs, not measured time/FLOPs.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction
import math

import torch
from torch.nn import functional as F

from renewal.initial_gap_20261217 import torch_initial_gap as gap_bridge

CHANNELS = ("TEXT", "AUDIO", "IMAGE", "VIDEO")
ACTIONS = CHANNELS + ("STOP",)
PARAMETER_COUNT = 147
FEATURE_COUNT = 16
POLICY_LOGIT_BOUND = 1.5


def _fixed_integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(name + " must be a fixed integer >= " + str(minimum))


def _fixed_real(value, name, minimum=0.0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ValueError(name + " must be a fixed finite scalar in its declared range")


@dataclass(frozen=True)
class BudgetProfile:
    budget: int = 14
    horizon: int = 4
    cost_init: int = 2
    cost_policy: int = 1
    cost_refine: tuple = (2, 3, 3, 4)
    cost_decoder: int = 2
    price_init: float = 0.01
    price_policy: float = 0.01
    price_refine: tuple = (0.01, 0.01, 0.01, 0.01)
    price_decoder: float = 0.01
    gamma: float = 0.9

    def __post_init__(self):
        for name in ("budget", "horizon"):
            _fixed_integer(getattr(self, name), name)
        for name in ("cost_init", "cost_policy", "cost_decoder"):
            _fixed_integer(getattr(self, name), name, 1)
        if type(self.cost_refine) is not tuple or len(self.cost_refine) != 4:
            raise ValueError("cost_refine must be a fixed four-channel tuple")
        for value in self.cost_refine:
            _fixed_integer(value, "cost_refine", 1)
        if type(self.price_refine) is not tuple or len(self.price_refine) != 4:
            raise ValueError("price_refine must be a fixed four-channel tuple")
        for name in ("price_init", "price_policy", "price_decoder"):
            _fixed_real(getattr(self, name), name)
        for value in self.price_refine:
            _fixed_real(value, "price_refine")
        _fixed_real(self.gamma, "gamma")
        if not 0 < self.gamma <= 1:
            raise ValueError("gamma must be in (0,1]")
        if self.budget < self.cost_init + self.cost_decoder:
            raise ValueError("budget cannot fund initialization and decoder reserve")
        if not all(math.isfinite(x) for x in self.fees()):
            raise ArithmeticError("declared fee outside F64 range")

    def fees(self):
        return (self.cost_init * self.price_init, self.cost_policy * self.price_policy,
                *(c * p for c, p in zip(self.cost_refine, self.price_refine)),
                self.cost_decoder * self.price_decoder)

    def reward_bounds(self):
        init, policy, *tail = self.fees()
        refinements, decoder = tail[:4], tail[4]
        lower = -init - self.horizon * (policy + max(refinements)) - decoder
        if not math.isfinite(lower):
            raise ArithmeticError("declared payoff bound outside F64 range")
        return lower, 1.0


def _f64(value, name, detached=False):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or value.layout != torch.strided):
        raise TypeError(name + " must be a strided CPU float64 tensor")
    if not bool(torch.isfinite(value).all()):
        raise ArithmeticError(name + " contains a nonfinite value")
    if detached and value.requires_grad:
        raise ValueError(name + " must be detached")
    return value


def _activation(value, name, kind):
    _f64(value, name)
    return torch.tanh(value) if kind == "tanh" else torch.sigmoid(value)


def deterministic_parameters(requires_grad=False):
    """Explicit arithmetic fixture initializer, not a learned checkpoint or RNG."""
    if type(requires_grad) is not bool:
        raise TypeError("requires_grad must be boolean")
    values = [(((17 * index + 11) % 53) - 26) / 1000 for index in range(PARAMETER_COUNT)]
    return torch.tensor(values, dtype=torch.float64, requires_grad=requires_grad)


def _encode_once(theta, prompt):
    _f64(theta, "theta")
    _f64(prompt, "prompt", detached=True)
    if theta.shape != (PARAMETER_COUNT,) or prompt.shape != (2,):
        raise ValueError("theta[147] and fixed prompt[2] required")
    encoded = _activation(prompt @ theta[:4].reshape(2, 2) + theta[4:6], "encoder", "tanh")
    barrier = 0.9 + 0.15 * _activation(
        encoded @ theta[6:14].reshape(2, 4) + theta[14:18], "barrier input", "sigmoid")
    raw_gap = encoded @ theta[18:26].reshape(2, 4) + theta[26:30] - 0.7
    _f64(raw_gap, "initial gap input")
    initial_gap = F.softplus(raw_gap)
    if not bool(torch.isfinite(initial_gap).all()) or bool((initial_gap <= 0).any()):
        raise ArithmeticError("positive initial gap outside F64 range")
    return encoded, tuple(barrier.unbind()), tuple(initial_gap.unbind())


def _policy(theta, encoded, barriers, gaps, counts, remaining, step, profile):
    g = torch.stack(gaps)
    voltage = torch.stack(barriers) - g
    feature = torch.cat((encoded, torch.tanh(g), torch.tanh(voltage),
                         torch.tanh(theta.new_tensor(counts)),
                         theta.new_tensor([remaining / max(1, profile.budget),
                                           step / max(1, profile.horizon)])))
    _f64(feature, "policy features")
    raw = feature @ theta[42:122].reshape(FEATURE_COUNT, 5) + theta[122:127]
    logits = POLICY_LOGIT_BOUND * _activation(raw, "policy input", "tanh")
    legal = tuple(index for index, cost in enumerate(profile.cost_refine) if cost <= remaining) + (4,)
    log_probabilities = torch.log_softmax(logits[list(legal)], dim=0)
    probabilities = torch.exp(log_probabilities)
    _f64(probabilities, "policy probabilities")
    if bool((probabilities <= 0).any()):
        raise ArithmeticError("legal policy probability outside F64 range")
    return feature, logits, legal, log_probabilities, probabilities


def _choose(probabilities, legal, uniform):
    """Exact inverse-CDF comparisons for normalized represented F64 weights."""
    weights = [Fraction.from_float(float(value)) for value in probabilities.detach()]
    threshold = Fraction.from_float(float(uniform)) * sum(weights, Fraction(0))
    cumulative = Fraction(0)
    for action, weight in zip(legal, weights):
        cumulative += weight
        if threshold < cumulative:
            return action
    raise ArithmeticError("categorical represented-weight invariant failed")


def _physical(theta, encoded, barriers, gaps, action):
    voltage = barriers[action] - gaps[action]
    drift = 0.3 * _activation(
        theta[30 + action] + 0.05 * voltage + 0.03 * encoded[0], "drift input", "tanh")
    sigma = 0.65 + 0.03 * _activation(
        theta[34 + action] + 0.1 * encoded[1], "sigma input", "sigmoid")
    duration = 0.8 + 0.05 * _activation(
        theta[38 + action] + 0.05 * voltage, "duration input", "sigmoid")
    return gaps[action], drift, sigma, barriers[action], duration


def _decode(theta, encoded, barriers, gaps, counts):
    rows = [torch.cat((encoded, torch.tanh(barriers[j] - gaps[j]).reshape(1),
                       torch.tanh(theta.new_tensor(float(counts[j]))).reshape(1)))
            for j in range(4)]
    raw = (torch.stack(rows) * theta[127:143].reshape(4, 4)).sum(-1) + theta[143:147]
    heads = _activation(raw, "decoder input", "sigmoid")
    quality = 0.55 * heads.mean() + 0.45 * heads.prod()
    return heads, quality


def _ledger(profile, spent, reserved, remaining):
    if (min(spent, reserved, remaining) < 0
            or spent + reserved + remaining != profile.budget):
        raise ArithmeticError("logical work ledger invariant failed")
    return {"spent": spent, "reserved": reserved, "remaining": remaining}


def _replay_record(record, legal):
    if not isinstance(record, dict) or record.get("action") not in ACTIONS:
        raise ValueError("replay record needs a canonical named action")
    action = ACTIONS.index(record["action"])
    expected = {"action"} if action == 4 else {"action", "count", "gap"}
    if set(record) != expected or action not in legal:
        raise ValueError("replay action fields or fixed-history mask are invalid")
    if action == 4:
        return action, None
    count, gap = record["count"], record["gap"]
    if type(count) is not int or not 0 <= count <= gap_bridge.reference.MAX_COUNT:
        raise ValueError("replay count must be an integer within the frozen cap")
    if type(gap) not in (int, float) or not math.isfinite(gap) or gap <= 0:
        raise ValueError("replay gap must be a fixed positive finite scalar")
    return action, {"count": torch.tensor(count, dtype=torch.int64),
                    "gap": torch.tensor(gap, dtype=torch.float64)}


def _run(theta, prompt, profile, bases=None, histories=None, static=False):
    if (not isinstance(profile, BudgetProfile) or type(static) is not bool
            or sum((bases is not None, histories is not None, static)) != 1):
        raise ValueError("one declared profile and exactly one rollout/replay/static mode required")
    if static:
        replicas = 1
    elif bases is not None:
        action_uniform, normal, exponential = bases
        for name, value in zip(("action_uniform", "normal", "exponential"), bases):
            _f64(value, name, detached=True)
        if (action_uniform.ndim != 2 or action_uniform.shape[1] != profile.horizon
                or action_uniform.shape[0] < 1 or normal.shape != action_uniform.shape
                or exponential.shape != action_uniform.shape):
            raise ValueError("supplied bases must share nonempty [M,H] shape")
        if bool(((action_uniform <= 0) | (action_uniform >= 1)).any()) or bool((exponential <= 0).any()):
            raise ValueError("uniforms must be in (0,1) and exponentials positive")
        replicas = action_uniform.shape[0]
    else:
        if not isinstance(histories, (tuple, list)) or not histories:
            raise ValueError("replay requires one or more complete histories")
        if any(not isinstance(path, (tuple, list)) for path in histories):
            raise ValueError("each replay history must be a sequence of decision records")
        replicas = len(histories)
    encoded, barriers, initial_gaps = _encode_once(theta, prompt)
    init_fee, policy_fee, *fee_tail = profile.fees()
    refine_fees, decoder_fee = fee_tail[:4], fee_tail[4]
    actual = {"cached_encoder_calls": 1, "policy_calls": 0, "physical_parameter_calls": 0,
              "reset_sample_calls": 0, "reset_log_density_calls": 0, "state_update_calls": 0,
              "decoder_calls": 0, "scalar_head_outputs": 0}
    trajectories = []
    for replica in range(replicas):
        gaps, counts = list(initial_gaps), [0, 0, 0, 0]
        spent, reserved = profile.cost_init, profile.cost_decoder
        remaining = profile.budget - spent - reserved
        payoff, joint_log = theta.new_tensor(-init_fee), theta.new_zeros(())
        physical_time = theta.new_zeros(())
        trace, step, explicit_stop = [], 0, False
        while not static:
            if step == profile.horizon:
                reason = "horizon"
                break
            if not any(profile.cost_policy + cost <= remaining for cost in profile.cost_refine):
                reason = "budget"
                break
            before = _ledger(profile, spent, reserved, remaining)
            state_before = {"gap": tuple(gaps), "last_count": tuple(counts)}
            spent += profile.cost_policy
            remaining -= profile.cost_policy
            feature, logits, legal, legal_logs, probabilities = _policy(
                theta, encoded, barriers, gaps, counts, remaining, step, profile)
            actual["policy_calls"] += 1
            if bases is None:
                if len(trace) >= len(histories[replica]):
                    raise ValueError("replay ended before a required policy decision")
                action, sample = _replay_record(histories[replica][len(trace)], legal)
                used_uniform = None
            else:
                used_uniform = float(action_uniform[replica, step])
                action, sample = _choose(probabilities, legal, used_uniform), None
            selected_log = legal_logs[legal.index(action)]
            joint_log = joint_log + selected_log
            discount = profile.gamma**step
            if not math.isfinite(discount) or discount <= 0:
                raise ArithmeticError("discount outside positive F64 range")
            payoff = payoff - discount * policy_fee
            event = {"decision_index": step, "action": ACTIONS[action], "action_index": action,
                     "state_before": state_before, "ledger_before_policy": before,
                     "ledger_after_policy": _ledger(profile, spent, reserved, remaining),
                     "policy_features": feature, "policy_logits": logits, "legal_indices": legal,
                     "legal_probabilities": probabilities, "selected_policy_log_density": selected_log,
                     "action_uniform": used_uniform, "discount": discount,
                     "policy_fee": policy_fee, "refine_fee": 0.0, "reset": None}
            if action == 4:
                explicit_stop, reason = True, "stop"
                event["ledger_after_action"] = _ledger(profile, spent, reserved, remaining)
                trace.append(event)
                break
            physical = _physical(theta, encoded, barriers, gaps, action)
            actual["physical_parameter_calls"] += 1
            if bases is not None:
                sample = gap_bridge.sample_initial_gap_from_base(
                    normal[replica, step], exponential[replica, step], *physical)
                actual["reset_sample_calls"] += 1
            reset_log = gap_bridge.initial_gap_log_density(sample["count"], sample["gap"], *physical)
            actual["reset_log_density_calls"] += 1
            joint_log = joint_log + reset_log
            spent += profile.cost_refine[action]
            remaining -= profile.cost_refine[action]
            payoff = payoff - discount * refine_fees[action]
            physical_time = physical_time + physical[-1]
            gaps[action], counts[action] = sample["gap"], int(sample["count"])
            actual["state_update_calls"] += 1
            event.update({"refine_fee": refine_fees[action],
                          "reset": {"physical": physical, "sample": sample, "log_density": reset_log},
                          "state_after": {"gap": tuple(gaps), "last_count": tuple(counts)},
                          "ledger_after_action": _ledger(profile, spent, reserved, remaining)})
            trace.append(event)
            step += 1
        if static:
            reason = "static_stop"
        if histories is not None and len(trace) != len(histories[replica]):
            raise ValueError("replay contains actions after STOP or a forced terminal")
        before_decoder = _ledger(profile, spent, reserved, remaining)
        heads, quality = _decode(theta, encoded, barriers, gaps, counts)
        actual["decoder_calls"] += 1
        actual["scalar_head_outputs"] += 4
        spent += reserved
        reserved = 0
        terminal_discount = profile.gamma**step
        if not math.isfinite(terminal_discount) or terminal_discount <= 0:
            raise ArithmeticError("terminal discount outside positive F64 range")
        payoff = payoff + terminal_discount * (quality - decoder_fee)
        _f64(payoff, "net payoff")
        _f64(joint_log, "joint log density")
        lower, upper = profile.reward_bounds()
        if float(payoff.detach()) < lower or float(payoff.detach()) > upper:
            raise ArithmeticError("net payoff escaped the declared conservative bounds")
        modeled = {"encoder": 1, "policy": len(trace), "physical": step,
                   "reset": step, "state_update": step, "decoder": 1}
        trajectories.append({"trace": trace, "reward": payoff, "joint_log_density": joint_log,
            "heads": heads, "quality": quality, "terminal_step": step,
            "terminal_reason": reason, "explicit_stop": explicit_stop,
            "terminal_discount": terminal_discount, "physical_time": physical_time,
            "terminal_gap": tuple(gaps), "terminal_last_count": tuple(counts),
            "ledger_before_decoder": before_decoder,
            "ledger_final": _ledger(profile, spent, reserved, remaining),
            "modeled_deployment_calls": modeled})
    return {"reward": torch.stack([path["reward"] for path in trajectories]),
            "joint_log_density": torch.stack([path["joint_log_density"] for path in trajectories]),
            "trajectories": trajectories, "encoded": encoded, "barriers": barriers,
            "initial_gaps": initial_gaps, "profile": profile, "actual_reference_calls": actual,
            "mode": "static_stop" if static else (
                "sample_from_supplied_bases" if bases is not None else "fixed_history_replay"),
            "policy_class": "deterministic_immediate_stop" if static else "bounded_masked_categorical",
            "channel_order": CHANNELS, "action_order": ACTIONS,
            "fee_schedule": {"init": init_fee, "policy": policy_fee,
                             "refine": dict(zip(CHANNELS, refine_fees)), "decoder": decoder_fee},
            "fixed_reward_bounds": profile.reward_bounds(),
            "logical_budget_is_per_trajectory": True, "actual_encoder_is_cached_across_replicas": True}


def rollout(theta, prompt, action_uniform, normal, exponential, profile=BudgetProfile()):
    """Evaluate supplied-base trajectories; all three base tensors are detached."""
    return _run(theta, prompt, profile, bases=(action_uniform, normal, exponential))


def replay(theta, prompt, histories, profile=BudgetProfile()):
    """Recompute the full graph at fixed action/N/U histories; no sampling calls."""
    return _run(theta, prompt, profile, histories=histories)


def static_stop(theta, prompt, profile=BudgetProfile()):
    """Independent deterministic baseline: init and decode, with no policy call.

    This bypasses the policy loop, not a learned-policy STOP history. It charges
    neither policy work nor policy fee and adds no selected-action log density.
    """
    return _run(theta, prompt, profile, static=True)


def freeze_histories(result):
    """Detach only canonical action/N/U data for a later independent replay."""
    histories = []
    for path in result["trajectories"]:
        records = []
        for event in path["trace"]:
            record = {"action": event["action"]}
            if event["reset"] is not None:
                sample = event["reset"]["sample"]
                record.update({"count": int(sample["count"]), "gap": float(sample["gap"])})
            records.append(record)
        histories.append(records)
    return histories


def detached_trace(value):
    """Convert graph-bearing results to JSON-safe data; never pickle a graph."""
    if isinstance(value, torch.Tensor):
        if not bool(torch.isfinite(value).all()):
            raise ArithmeticError("nonfinite tensor in detached trace")
        return value.detach().tolist()
    if isinstance(value, BudgetProfile):
        return detached_trace(asdict(value))
    if isinstance(value, dict):
        return {key: detached_trace(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [detached_trace(item) for item in value]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise TypeError("unsupported value in detached trace")
