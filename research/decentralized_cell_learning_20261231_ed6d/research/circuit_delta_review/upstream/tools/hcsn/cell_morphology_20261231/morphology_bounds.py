"""Exact conditional bounds for dimension-changing asynchronous error graphs.

Finite records do not measure Agentd gains, authenticate queues, or authorize
runtime adoption. See MORPHOLOGY_THEORY_ZH.md for the sufficient conditions.
"""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import sys

try:
    from gain_bounds import GainBound, GainMode, check_trace, rational
except ModuleNotFoundError as error:
    if error.name != "gain_bounds":
        raise
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cell_graph_20261229"))
    from gain_bounds import GainBound, GainMode, check_trace, rational


def _integer(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(label)
    return value


def _state(raw, size):
    if len(raw) != size:
        raise ValueError("error dimension mismatch")
    row = tuple(map(rational, raw))
    if min(row) < 0:
        raise ValueError("nonnegative error state required")
    return row


def history_norm(history, weights):
    if not history:
        raise ValueError("nonempty complete history required")
    return max(value / weight for raw in history
               for value, weight in zip(_state(raw, len(weights)), weights))


@dataclass(frozen=True)
class Message:
    identifier: str
    epoch: int
    fence: int
    age: int
    errors: tuple


@dataclass(frozen=True)
class Resolution:
    identifier: str
    action: str
    rebound: Message | None = None


@dataclass(frozen=True, init=False)
class Migration:
    old_weights: tuple
    new_weights: tuple
    matrix: tuple
    residual: tuple
    old_delay: int
    new_delay: int
    old_epoch: int
    new_epoch: int
    old_fence: int
    new_fence: int
    gain: Fraction
    residual_norm: Fraction

    def __init__(self, old_weights, new_weights, matrix, residual, *,
                 old_delay, new_delay, old_epoch, new_epoch, old_fence, new_fence):
        old = tuple(map(rational, old_weights))
        new = tuple(map(rational, new_weights))
        if not 1 <= len(old) <= 64 or not 1 <= len(new) <= 64:
            raise ValueError("bounded nonempty dimensions required")
        if min(old) <= 0 or min(new) <= 0:
            raise ValueError("strictly positive weights required")
        if len(matrix) != len(new) or any(len(row) != len(old) for row in matrix):
            raise ValueError("rectangular migration shape mismatch")
        rows = tuple(tuple(map(rational, row)) for row in matrix)
        noise = _state(residual, len(new))
        _integer(old_delay, 0, 256, "old delay out of range")
        _integer(new_delay, 0, old_delay, "new delay needs unavailable old history")
        for value in (old_epoch, new_epoch, old_fence, new_fence):
            _integer(value, 0, 2**63-1, "invalid epoch or fence")
        if new_epoch != old_epoch+1 or new_fence <= old_fence:
            raise ValueError("fresh successor epoch and increasing fence required")
        values = dict(old_weights=old, new_weights=new, matrix=rows, residual=noise,
                      old_delay=old_delay, new_delay=new_delay,
                      old_epoch=old_epoch, new_epoch=new_epoch,
                      old_fence=old_fence, new_fence=new_fence,
                      gain=max(sum(abs(a)*w for a, w in zip(row, old))/new[i]
                               for i, row in enumerate(rows)),
                      residual_norm=max(x/w for x, w in zip(noise, new)))
        for name, value in values.items():
            object.__setattr__(self, name, value)

    def check(self, old_history, new_history, pending=(), resolutions=()):
        """Check retained ages and a declared complete pending-message cut.

        Payload errors denote full source-state vectors. Every pending message
        is discarded or rebound at the same age. Draining belongs to the old
        phase's execution; it is not a boolean accepted here.
        """
        if (len(old_history) != self.old_delay+1
                or len(new_history) != self.new_delay+1):
            raise ValueError("complete old and new delay histories required")
        old = tuple(_state(row, len(self.old_weights)) for row in old_history)
        new = tuple(_state(row, len(self.new_weights)) for row in new_history)
        for age in range(self.new_delay+1):
            for i, row in enumerate(self.matrix):
                upper = sum(abs(a)*e for a, e in zip(row, old[-1-age]))
                if new[-1-age][i] > upper+self.residual[i]:
                    raise ValueError("history migration exceeds declared residual")
        if len(pending) > 4096 or len(resolutions) != len(pending):
            raise ValueError("bounded exact queue disposition required")
        pending_ids = []
        for msg in pending:
            if (not isinstance(msg, Message) or type(msg.identifier) is not str
                    or not 1 <= len(msg.identifier) <= 128):
                raise ValueError("valid pending message required")
            _integer(msg.epoch, 0, 2**63-1, "invalid message epoch")
            _integer(msg.fence, 0, 2**63-1, "invalid message fence")
            _integer(msg.age, 0, self.old_delay, "pending message outside history")
            if (msg.epoch != self.old_epoch or msg.fence != self.old_fence
                    or _state(msg.errors, len(self.old_weights)) != old[-1-msg.age]):
                raise ValueError("pending message does not bind old history/epoch/fence")
            pending_ids.append(msg.identifier)
        if len(set(pending_ids)) != len(pending_ids):
            raise ValueError("duplicate pending message identifier")
        if (any(not isinstance(item, Resolution) or type(item.identifier) is not str
                for item in resolutions)
                or len({item.identifier for item in resolutions}) != len(resolutions)
                or {item.identifier for item in resolutions} != set(pending_ids)):
            raise ValueError("each pending message needs exactly one resolution")
        source = {msg.identifier: msg for msg in pending}
        for item in resolutions:
            if item.action == "discard" and item.rebound is None:
                continue
            msg = item.rebound
            if item.action != "rebind" or not isinstance(msg, Message):
                raise ValueError("only explicit discard or rebind is supported")
            _integer(msg.epoch, 0, 2**63-1, "invalid rebound epoch")
            _integer(msg.fence, 0, 2**63-1, "invalid rebound fence")
            _integer(msg.age, 0, self.new_delay, "rebound outside new history")
            if (msg.identifier != item.identifier or msg.epoch != self.new_epoch
                    or msg.fence != self.new_fence or msg.age != source[item.identifier].age
                    or _state(msg.errors, len(self.new_weights)) != new[-1-msg.age]):
                raise ValueError("rebound must preserve identity/age and bind new fence/history")
        old_norm = history_norm(old, self.old_weights)
        actual = history_norm(new, self.new_weights)
        limit = self.gain*old_norm+self.residual_norm
        if actual > limit:
            raise ValueError("derived migration envelope violated")
        return {"gain":str(self.gain), "residual_norm":str(self.residual_norm),
                "old_history_norm":str(old_norm), "new_history_norm":str(actual),
                "new_history_bound":str(limit), "pending_resolved":len(pending)}


@dataclass(frozen=True)
class Phase:
    bound: GainBound
    history: tuple
    events: tuple
    epoch: int
    fence: int


@dataclass(frozen=True)
class Boundary:
    migration: Migration
    pending: tuple = ()
    resolutions: tuple = ()

def check_piecewise(phases, boundaries):
    """Compose exact phase and migration bounds for a supplied finite record."""
    if not 1 <= len(phases) <= 64 or len(boundaries) != len(phases)-1:
        raise ValueError("one boundary between each bounded pair of phases required")
    incoming = None
    records = []
    for index, phase in enumerate(phases):
        if not isinstance(phase, Phase) or not isinstance(phase.bound, GainBound):
            raise ValueError("Phase and GainBound required")
        _integer(phase.epoch, 0, 2**63-1, "invalid phase epoch")
        _integer(phase.fence, 0, 2**63-1, "invalid phase fence")
        bound = phase.bound
        exact_excess = bound.initial_excess(phase.history)
        observed_start = history_norm(phase.history, bound.weights)
        if incoming is None:
            incoming = observed_start
        if observed_start > incoming:
            raise ValueError("initial history exceeds incoming morphology budget")
        trace = check_trace(bound, phase.history, phase.events) if phase.events else None
        duration = len(phase.events)
        excess = max(Fraction(0), incoming-bound.steady_radius)
        exit_bound = bound.envelope(excess, duration)
        tail = list(phase.history)+[event[3] for event in phase.events]
        tail = tail[-bound.max_delay-1:]
        if history_norm(tail, bound.weights) > exit_bound:
            raise ValueError("terminal complete history exceeds segment envelope")
        factor = bound.contraction**(duration//(bound.sweep_steps+bound.max_delay))
        record = {"phase":index, "epoch":phase.epoch, "duration":duration,
                  "initial_excess_observed":str(exact_excess),
                  "incoming_bound":str(incoming), "segment_factor":str(factor),
                  "exit_history_bound":str(exit_bound), "trace":trace}
        if index < len(boundaries):
            boundary = boundaries[index]
            if not isinstance(boundary, Boundary) or not isinstance(boundary.migration, Migration):
                raise ValueError("Boundary with Migration required")
            nxt, m = phases[index+1], boundary.migration
            if not isinstance(nxt, Phase) or not isinstance(nxt.bound, GainBound):
                raise ValueError("next Phase and GainBound required")
            if ((m.old_weights, m.new_weights, m.old_delay, m.new_delay,
                 m.old_epoch, m.new_epoch, m.old_fence, m.new_fence)
                    != (bound.weights, nxt.bound.weights, bound.max_delay,
                        nxt.bound.max_delay, phase.epoch, nxt.epoch, phase.fence, nxt.fence)):
                raise ValueError("migration does not bind adjacent phase contracts")
            record["migration"] = m.check(tail, nxt.history, boundary.pending, boundary.resolutions)
            incoming = m.gain*exit_bound+m.residual_norm
            record["next_initial_bound"] = str(incoming)
            record["excess_factor"] = str(m.gain*factor)
            record["excess_forcing"] = str(max(Fraction(0), m.gain*bound.steady_radius
                                                   +m.residual_norm-nxt.bound.steady_radius))
        records.append(record)
    return {"schema":"hepta.cell.morphology-comparison.v1", "phases":records,
            "scope":"declared comparison systems and supplied finite records only",
            "agentd_qualified":False}
