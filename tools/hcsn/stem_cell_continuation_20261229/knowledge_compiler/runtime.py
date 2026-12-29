"""Numeric execution only: saved weights, HIA kernels, threshold and convergence."""

from dataclasses import dataclass
import hashlib
import math
import numpy as np
from .compiler import Q

GATE_NAMES = ("history_safe", "evidence_held", "ready_window")


class Executor:
    def __init__(self, network, bridge, *, packing="compact"):
        self.network, self.bridge = network, bridge
        self.index = {atom: i for i, atom in enumerate(network.atoms)}
        self.sources = dict(zip(network.atoms, network.sources))
        self.and_layer = network.conjunction.prepare(bridge, packing)
        self.or_layer = network.conclusion.prepare(bridge, packing)

    def infer(self, facts, gates=(), *, trace=False, max_rounds=None):
        state = np.zeros(len(self.network.atoms), dtype="<i8")
        for supplied, source in ((facts, "input"), (gates, "temporal")):
            for atom in supplied:
                atom = tuple(atom)
                if self.sources.get(atom) != source:
                    raise ValueError("fact source or typed atom is invalid")
                state[self.index[atom]] = Q
        rounds = []
        budget = len(state) + 1 if max_rounds is None else max_rounds
        for step in range(budget):
            activated = (self.and_layer.apply(self.bridge, state) > 0).astype("<i8") * Q
            combined = np.concatenate((state, activated))
            following = (self.or_layer.apply(self.bridge, combined) > 0).astype("<i8") * Q
            changed = np.flatnonzero(following != state)
            if np.any(following < state):
                raise ArithmeticError("compiled Horn closure lost monotonicity")
            row = dict(round=step + 1, active_rules=int(np.count_nonzero(activated)),
                       new_atoms=int(len(changed)), state_sha256=hashlib.sha256(following.tobytes()).hexdigest())
            if trace:
                row["added"] = [self.network.atoms[int(i)] for i in changed]
                row["active_rule_neurons"] = np.flatnonzero(activated).tolist()
            rounds.append(row)
            state = following
            if len(changed) == 0:
                return frozenset(self.network.atoms[i] for i in np.flatnonzero(state)), rounds
        raise RuntimeError("closure did not reach a fixed point within the declared budget")


@dataclass(frozen=True)
class TemporalState:
    boundary: np.ndarray
    ready: np.ndarray
    memory: np.ndarray
    clock: float


def initial_state():
    return TemporalState(np.full(4, .25), np.full(4, .5), np.zeros((4, 3)), 0.0)


class TemporalBank:
    """Scope-specific original HCSN state, with three explicitly weighted gates."""

    def __init__(self, bridge):
        self.bridge, self.states = bridge, {}
        self.weights = np.zeros((3, 20))
        self.weights[0, 8 + 2] = -1.0
        self.weights[1, 8 + 3 + 1] = 1.0
        self.weights[2, 4] = 1.0
        self.bias = np.array([.30, -.60, -.45])

    def advance(self, scope, signals, dt, *, reset_history=False):
        if not isinstance(scope, str) or not scope:
            raise ValueError("nonempty temporal scope required")
        if len(signals) != 4 or any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float))
                                    or not math.isfinite(v) or not 0 <= v <= 1 for v in signals):
            raise ValueError("four typed finite [0,1] signals required")
        previous = initial_state() if reset_history else self.states.get(scope, initial_state())
        values = np.asarray(signals)
        coeff = self.bridge.dynamics.coefficients(values, dt)
        b, a = self.bridge.owner.step(previous.boundary, previous.ready,
                                     {k: coeff[k] for k in ("db", "g", "rb", "da", "ra")})
        decay = np.broadcast_to(np.exp(-dt / np.asarray(self.bridge.dynamics.TAUS)), (4, 3))
        memory = self.bridge.owner.lowpass(previous.memory, decay, np.broadcast_to(values[:, None], (4, 3)))
        state = TemporalState(b, a, memory, previous.clock + dt)
        self.states[scope] = state
        features = np.concatenate((b, a, memory.ravel()))
        margins = self.bridge.owner.readout(features, self.weights, self.bias)
        gates = frozenset((name,) for name, margin in zip(GATE_NAMES, margins) if margin > 0)
        record = dict(scope=scope, dt=float(dt), signals=list(signals),
                      before_q=np.rint(np.concatenate((previous.boundary, previous.ready, previous.memory.ravel())) * Q).astype("<i8").tolist(),
                      coefficients_q=np.floor(np.stack([coeff[k] for k in ("db", "g", "rb", "da", "ra")], axis=1) * Q).astype("<i8").tolist(),
                      decay_q=np.rint(decay * Q).astype("<i8").tolist(),
                      after_q=np.rint(features * Q).astype("<i8").tolist(),
                      margins_q=np.rint(margins * Q).astype("<i8").tolist(), gates=sorted(gates))
        return gates, record
