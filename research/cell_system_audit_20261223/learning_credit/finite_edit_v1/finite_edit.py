"""Bounded fixed trace proposals followed by actual native replay and selection."""

from dataclasses import asdict, dataclass
import hashlib
import json
import time

from native_client import B, Q, require

STEPS = (Q, Q // 4, Q // 16)


@dataclass(frozen=True)
class Episode:
    name: str
    version: str
    initial: tuple
    theta: tuple
    target: int
    matrices: tuple
    inputs: tuple

    @classmethod
    def from_record(cls, value):
        result = cls(value["name"], value["parameter_version"], tuple(value["initial_state_q24"]),
                     tuple(value["theta_q24"]), value["target_q24"],
                     tuple(tuple(row) for row in value["A_lower_q24"]),
                     tuple(tuple(row) for row in value["u_q24"]))
        require(1 <= len(result.inputs) == len(result.matrices) <= 8, "bounded fixed sequence")
        require(len(result.initial) == len(result.theta) == 2 and type(result.target) is int, "state shape")
        for row, limits in [(result.initial, (B, B)), (result.theta, (Q, Q)),
                            *((v, (Q // 2, Q // 4, Q // 2)) for v in result.matrices),
                            *((v, (Q, Q)) for v in result.inputs)]:
            require(len(row) == len(limits) and all(type(v) is int and abs(v) <= limit
                    for v, limit in zip(row, limits, strict=True)), "episode numeric domain")
        require(abs(result.target) <= B, "target domain")
        return result

    @property
    def binding(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Proposal:
    context: str
    parent_version: str
    policy: str
    eta: int
    signal: tuple
    raw_theta: tuple
    theta: tuple


def propose(episode, residual, trace_view, policy):
    """Only the explicitly supplied two-element trace view informs this rule."""
    require(policy in ("full", "diagonal"), "declared proposal policy")
    require(len(trace_view) == 2 and all(type(v) is int and abs(v) <= B for v in trace_view), "trace view")
    signal = tuple(residual * value // Q for value in trace_view)
    rows = []
    for eta in STEPS:
        raw = tuple((theta * Q - eta * g) // Q for theta, g in zip(episode.theta, signal, strict=True))
        rows.append(Proposal(episode.binding, episode.version, policy, eta, signal, raw,
                             tuple(max(-Q, min(Q, value)) for value in raw)))
    return tuple(rows)


def replay(kernel, episode, theta, phase, label):
    require(len(theta) == 2 and all(type(v) is int and abs(v) <= Q for v in theta), "parameter domain")
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    kernel.guard_identity()
    state = episode.initial + (0,) * 6
    path = []
    for t, (matrix, inputs) in enumerate(zip(episode.matrices, episode.inputs, strict=True)):
        state = kernel.step(phase, f"{episode.name}/{label}/{t}", (*matrix, *theta, *inputs, *state))
        path.append(state)
    return dict(theta=theta, context=episode.binding, parent_version=episode.version, path=tuple(path), final=state,
                loss_numerator=(state[1] - episode.target) ** 2,
                wall_ns=time.perf_counter_ns() - start, cpu_ns=time.process_time_ns() - cpu,
                native_calls=len(path))


def assess(kernel, episode, proposal, baseline):
    require(proposal.context == episode.binding and proposal.parent_version == episode.version,
            "candidate context/parameter version mismatch")
    require(baseline["context"] == episode.binding and baseline["theta"] == episode.theta,
            "baseline must belong to the same context and parameter version")
    result = replay(kernel, episode, proposal.theta, "candidate", f"{proposal.policy}/{proposal.eta}")
    if result["loss_numerator"] < baseline["loss_numerator"]:
        reason = "STRICT_DECREASE"
    elif result["loss_numerator"] > baseline["loss_numerator"]:
        reason = "LOSS_INCREASE"
    elif proposal.theta != episode.theta:
        reason = "LOSS_EQUAL"
    elif proposal.signal == (0, 0):
        reason = "ZERO_PROPOSAL"
    elif proposal.raw_theta == episode.theta:
        reason = "PARAMETER_ROUNDING_NOOP"
    else:
        reason = "BOUND_CLIP_NOOP"
    return dict(proposal=asdict(proposal), evaluation=result, reason=reason)


def select(episode, baseline, evaluated):
    require(len(evaluated) == len(STEPS), "all declared candidates must be evaluated")
    require(tuple(row["proposal"]["eta"] for row in evaluated) == STEPS, "fixed step order")
    chosen = next((i for i, row in enumerate(evaluated)
                   if row["evaluation"]["loss_numerator"] < baseline["loss_numerator"]), None)
    value = baseline if chosen is None else evaluated[chosen]["evaluation"]
    return dict(accepted=chosen is not None, selected_index=chosen, theta=value["theta"],
                loss_numerator=value["loss_numerator"], parent_version=episode.version,
                context=episode.binding, production_commit=False)
