"""A directly programmed HCSN stem with eleven concrete numerical readouts.

Inputs are structured observations. These heads implement specified state and
control calculations; they do not supply general semantic representations.
"""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from . import dynamics

ROLES = ("Representation", "MemoryRead", "Predictor", "Value", "Decision",
         "Evaluator", "Planner", "Router", "ActionProposal", "Plasticity", "Communication")
FAMILIES = {"PERC": ("Representation",), "MEM": ("MemoryRead",),
            "PRED": ("Predictor",), "CTRL": ("Value", "Decision", "Planner", "Router"),
            "VERIFY": ("Evaluator",), "ACT": ("ActionProposal",), "LEARN": ("Plasticity",)}
FEATURE_NAMES = ("bias", "risk", "evidence", "progress", "uncertainty", "budget") + tuple(
    f"b_{i}" for i in range(4)) + tuple(f"ready_{i}" for i in range(4)) + tuple(
    f"memory_{i}_{j}" for i in range(4) for j in range(3))
ACTIONS = ("ACT", "WAIT", "OBSERVE", "STOP")
SCHEMA = "hepta.hcsn.structured-stem.direct.v1"
CORE_ID = hashlib.sha256(json.dumps(dict(
    schema=SCHEMA, rho=dynamics.RHO, kappa=dynamics.KAPPA, taus=dynamics.TAUS,
    channel_source=dynamics.SOURCE_COMMIT, feature_names=FEATURE_NAMES,
    clock="physical-seconds-piecewise-constant",
), sort_keys=True).encode()).hexdigest()


def frozen(values):
    value = np.array(values, dtype="<f8", order="C")
    return np.frombuffer(value.tobytes(), dtype="<f8").reshape(value.shape)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def direct_weights():
    """Compile explicit affine formulas into actual CPU parameter arrays."""
    weights = np.zeros((len(ROLES), 4, len(FEATURE_NAMES)), dtype=np.float64)
    def row(role, index, terms):
        for name, number in terms.items():
            weights[ROLES.index(role), index, FEATURE_NAMES.index(name)] = number
    for i, name in enumerate(("risk", "evidence", "progress", "uncertainty")):
        row("Representation", i, {name: 1})
    for i, name in enumerate(("memory_0_0", "memory_0_1", "memory_0_2", "memory_1_2")):
        row("MemoryRead", i, {name: 1})
    for i, name in enumerate(("b_0", "ready_0", "b_1", "b_2")):
        row("Predictor", i, {name: 1})
    row("Value", 0, {"progress": 1, "evidence": .5, "risk": -.5, "memory_0_2": -.5})
    row("Value", 1, {"budget": .1, "bias": -.1})
    row("Value", 2, {"uncertainty": 1, "evidence": -.25})
    row("Value", 3, {"progress": 1, "bias": -.95})
    decision = [dict(ready_0=1, bias=-.6, memory_0_2=-.3, risk=-.5, evidence=.2, budget=.1),
                {}, dict(uncertainty=1, bias=-.5, evidence=-.2), dict(progress=1, bias=-.95)]
    for i, terms in enumerate(decision):
        row("Decision", i, terms)
        row("ActionProposal", i, terms)
    row("Evaluator", 0, {"evidence": 1, "uncertainty": -1})
    row("Evaluator", 1, {"ready_0": 1, "bias": -.65})
    row("Evaluator", 2, {"bias": .3, "memory_0_2": -1})
    row("Evaluator", 3, {"budget": 1})
    row("Planner", 0, {"ready_0": 1, "bias": -.65})
    row("Planner", 1, {"uncertainty": 1, "evidence": -1})
    row("Planner", 2, {"memory_0_0": 1, "memory_0_2": -1})
    row("Planner", 3, {"progress": 1, "bias": -.95})
    row("Router", 0, {"evidence": 1})
    row("Router", 1, {"memory_0_2": 1})
    row("Router", 2, {"uncertainty": 1})
    row("Router", 3, {"budget": 1, "risk": -1})
    row("Plasticity", 0, {"uncertainty": 1, "evidence": -.5})
    row("Plasticity", 1, {"memory_0_0": 1, "memory_0_2": -1})
    row("Plasticity", 2, {"budget": 1})
    row("Plasticity", 3, {"progress": 1})
    for i, name in enumerate(("risk", "evidence", "uncertainty", "budget")):
        row("Communication", i, {name: 1})
    return frozen(weights)


@dataclass(frozen=True)
class Event:
    risk: float = 0.0
    evidence: float = 1.0
    progress: float = 0.0
    uncertainty: float = 0.0
    budget: float = 1.0
    dt: float = 1.0

    def values(self):
        vals = (self.risk, self.evidence, self.progress, self.uncertainty, self.budget)
        for x in (*vals, self.dt):
            if isinstance(x, (bool, np.bool_)) or not isinstance(x, (int, float, np.number)):
                raise ValueError("event fields must be real numbers")
            if np.iscomplexobj(x) or not math.isfinite(float(x)):
                raise ValueError("event fields must be finite")
        if any(not 0 <= x <= 1 for x in vals) or not 0 <= self.dt <= 3600:
            raise ValueError("event signal or duration outside declared domain")
        return np.array(vals, dtype=np.float64)


@dataclass(frozen=True)
class State:
    b: np.ndarray
    ready: np.ndarray
    memory: np.ndarray
    clock: float
    scope: str
    model_id: str


@dataclass(frozen=True)
class StepResult:
    state: State
    features: np.ndarray
    heads: dict
    action: str
    role: str | None


class StemCell:
    def __init__(self, weights, *, scope="root", role=None, backend=None, generation=0):
        array = np.asarray(weights)
        if array.shape != (len(ROLES), 4, len(FEATURE_NAMES)) or np.iscomplexobj(array):
            raise ValueError("weight shape or type mismatch")
        if not np.isfinite(array).all() or np.max(np.abs(array)) > 8:
            raise ValueError("finite weights within [-8,8] required")
        if not isinstance(scope, str) or not scope or len(scope) > 512:
            raise ValueError("invalid state scope")
        if role is not None and role not in ROLES:
            raise ValueError("unknown cell role")
        if type(generation) is not int or generation < 0:
            raise ValueError("invalid generation")
        self.weights = frozen(array)
        self.scope, self.role, self.backend, self.generation = scope, role, backend, generation
        self.core_id = CORE_ID
        self.arithmetic = "numpy-f64" if backend is None else "hia-q24-v1:" + _digest({
            key: backend.identity[key] for key in ("core_sha256", "elf_sha256", "coefficient_quantization", "value_quantization")})
        self.model_id = _digest(dict(core=CORE_ID, weights=hashlib.sha256(self.weights.tobytes()).hexdigest(),
                                     role=role, generation=generation, arithmetic=self.arithmetic))

    @classmethod
    def direct(cls, *, scope="root", backend=None):
        return cls(direct_weights(), scope=scope, backend=backend)

    def initial_state(self):
        return State(frozen(np.full(4, .25)), frozen(np.full(4, .5)),
                     frozen(np.zeros((4, 3))), 0.0, self.scope, self.model_id)

    def _check_state(self, state):
        if not isinstance(state, State) or state.scope != self.scope or state.model_id != self.model_id:
            raise ValueError("state belongs to a different model, arithmetic, generation or scope")
        for x, shape in ((state.b, (4,)), (state.ready, (4,)), (state.memory, (4, 3))):
            if x.shape != shape or not np.isfinite(x).all() or np.any(x < -1e-12) or np.any(x > 1 + 1e-12):
                raise ValueError("state violates declared domain")
        if isinstance(state.clock, bool) or not math.isfinite(state.clock) or state.clock < 0:
            raise ValueError("invalid state clock")

    def step(self, event, state):
        if not isinstance(event, Event):
            raise ValueError("expected typed Event")
        values = event.values()
        self._check_state(state)
        coeff = dynamics.coefficients(values[:4], event.dt)
        if self.backend is None:
            b, ready = dynamics.step(state.b, state.ready, coeff)
            memory = dynamics.lowpass(state.memory, values[:4], event.dt)
        else:
            b, ready = self.backend.step(state.b, state.ready,
                                        {k: coeff[k] for k in ("db", "g", "rb", "da", "ra")})
            decay = np.broadcast_to(np.exp(-event.dt / np.asarray(dynamics.TAUS)), (4, 3))
            memory = self.backend.lowpass(state.memory, decay,
                                          np.broadcast_to(values[:4, None], (4, 3)))
        new = State(frozen(b), frozen(ready), frozen(memory), state.clock + event.dt,
                    self.scope, self.model_id)
        self._check_state(new)
        features = frozen(np.concatenate(([1.0], values, b, ready, memory.ravel())))
        active_roles = ROLES if self.role is None else (self.role,)
        active_weights = np.stack([self.weights[ROLES.index(role)] for role in active_roles]).reshape(-1, len(features))
        if self.backend is None:
            output = np.einsum("ij,j->i", active_weights, features, optimize=False)
        else:
            output = self.backend.readout(features, active_weights, np.zeros(len(active_roles) * 4))
        heads = {role: frozen(output.reshape(len(active_roles), 4)[i]) for i, role in enumerate(active_roles)}
        decision_role = "Decision" if self.role is None else self.role
        action = "WAIT"
        if event.budget > 0 and decision_role in ("Decision", "ActionProposal"):
            action = ACTIONS[int(np.argmax(heads[decision_role]))]
        return StepResult(new, features, heads, action, self.role)

    def run(self, events, state=None):
        state = self.initial_state() if state is None else state
        self._check_state(state)
        results = []
        for event in events:
            result = self.step(event, state)
            results.append(result)
            state = result.state
        return results, state

    def with_weights(self, weights):
        return StemCell(weights, scope=self.scope, role=self.role, backend=self.backend,
                        generation=self.generation + 1)

    def migrate_state(self, state, source_model):
        source_model._check_state(state)
        if self.core_id != source_model.core_id or self.arithmetic != source_model.arithmetic or self.scope != source_model.scope:
            raise ValueError("only same-core same-arithmetic same-scope readout migration is supported")
        return State(frozen(state.b), frozen(state.ready), frozen(state.memory), state.clock,
                     self.scope, self.model_id)

    def differentiate(self, role):
        return StemCell(self.weights, scope=self.scope + "/" + role, role=role,
                        backend=self.backend, generation=self.generation)

    def split(self, count, state):
        self._check_state(state)
        if type(count) is not int or not 2 <= count <= 64:
            raise ValueError("split count must be 2..64")
        children = []
        for i in range(count):
            child = StemCell(self.weights, scope=self.scope + "/child-" + str(i), role=self.role,
                             backend=self.backend, generation=self.generation)
            copied = State(frozen(state.b), frozen(state.ready), frozen(state.memory), state.clock,
                           child.scope, child.model_id)
            children.append((child, copied))
        return children

    def save(self, path):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=False)
        np.save(path / "weights.npy", self.weights, allow_pickle=False)
        info = dict(schema=SCHEMA, core_id=CORE_ID, model_id=self.model_id,
                    scope=self.scope, role=self.role, generation=self.generation,
                    arithmetic=self.arithmetic, roles=ROLES, feature_names=FEATURE_NAMES,
                    weights_sha256=hashlib.sha256((path / "weights.npy").read_bytes()).hexdigest(),
                    construction="explicit formulas and CPU equality-constrained edits",
                    optimizer_steps=0, parameter_count=int(self.weights.size))
        (path / "manifest.json").write_text(json.dumps(info, indent=2, allow_nan=False) + "\n")
        return info

    @classmethod
    def load(cls, path, *, backend=None):
        path = Path(path)
        info = json.loads((path / "manifest.json").read_text())
        raw = (path / "weights.npy").read_bytes()
        if info["schema"] != SCHEMA or info["core_id"] != CORE_ID or hashlib.sha256(raw).hexdigest() != info["weights_sha256"]:
            raise ValueError("model content or schema mismatch")
        model = cls(np.load(path / "weights.npy", allow_pickle=False), scope=info["scope"],
                    role=info["role"], generation=info["generation"], backend=backend)
        if model.model_id != info["model_id"] or tuple(info["roles"]) != ROLES or tuple(info["feature_names"]) != FEATURE_NAMES:
            raise ValueError("model identity mismatch")
        return model

    def save_state(self, state, path):
        self._check_state(state)
        data = dict(schema=SCHEMA, b=state.b.tolist(), ready=state.ready.tolist(),
                    memory=state.memory.tolist(), clock=state.clock, scope=state.scope, model_id=state.model_id)
        data["content_digest"] = _digest(data)
        with Path(path).open("x") as handle:
            handle.write(json.dumps(data, allow_nan=False) + "\n")
        return data["content_digest"]

    def load_state(self, path, *, expected_digest=None):
        data = json.loads(Path(path).read_text())
        digest = data.pop("content_digest")
        if _digest(data) != digest or expected_digest is not None and digest != expected_digest:
            raise ValueError("state content mismatch")
        if data["schema"] != SCHEMA:
            raise ValueError("state schema mismatch")
        state = State(frozen(data["b"]), frozen(data["ready"]), frozen(data["memory"]),
                      data["clock"], data["scope"], data["model_id"])
        self._check_state(state)
        return state
