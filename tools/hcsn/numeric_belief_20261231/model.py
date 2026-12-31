"""Numeric filtering with immutable F32 weights and complete log-state."""
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

SCHEMA = "hepta.numeric-belief-weights.v1"
STATE_SCHEMA = "hepta.numeric-belief-state.v1"
ARRAYS = ("prior", "transition", "emission", "readout")
RUNTIME_ID = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def frozen(value, dtype):
    a = np.ascontiguousarray(value, dtype=dtype)
    return np.frombuffer(a.tobytes(), dtype=dtype).reshape(a.shape)


def digest(arrays):
    h = hashlib.sha256(SCHEMA.encode())
    for name in ARRAYS:
        a = arrays[name]
        h.update(name.encode()+str((a.shape, a.dtype.str)).encode()+a.tobytes())
    return h.hexdigest()


def log_total(values):
    return float(np.logaddexp.reduce(values.ravel()))


def message(transition, emission, old, cursor, observation):
    with np.errstate(divide="ignore"):
        log_t = np.log(transition.astype(np.float64))
    prior = np.logaddexp.reduce(log_t+old[:, None, :], axis=2) if cursor else old
    return prior+np.log(emission[:, (observation+1)//2].astype(np.float64))


@dataclass(frozen=True)
class State:
    model_id: str
    runtime_id: str
    cursor: int
    log_joint: np.ndarray

    def __post_init__(self):
        if not isinstance(self.log_joint, np.ndarray):
            raise ValueError("numeric array state required")
        object.__setattr__(self, "log_joint", frozen(self.log_joint, self.log_joint.dtype))

    @property
    def joint(self):
        return np.exp(self.log_joint)


class Belief:
    """transition[k,next,previous]; emission[k,minus-or-plus,plus-or-minus]."""
    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("immutable belief weights")
        object.__setattr__(self, name, value)

    def __init__(self, prior, transition, emission, readout, *, parent=None):
        for name, value in zip(ARRAYS, (prior, transition, emission, readout)):
            if np.iscomplexobj(value):
                raise ValueError("real numeric weights required")
            setattr(self, name, frozen(value, "<f4"))
        if self.prior.ndim != 2:
            raise ValueError("bounded two-state tensor layout required")
        k = len(self.prior)
        if not (1 <= k <= 64 and self.prior.shape == (k, 2)
                and self.transition.shape == (k, 2, 2)
                and self.emission.shape == (k, 2, 2)
                and self.readout.shape == (2, 2*k)):
            raise ValueError("bounded two-state tensor layout required")
        if not all(np.isfinite(getattr(self, name)).all() for name in ARRAYS):
            raise ValueError("finite stored F32 weights required")
        if np.any(self.prior <= 0):
            raise ValueError("strictly positive prior mass required")
        if (np.any(self.transition < 0)
                or np.any(np.diagonal(self.transition, axis1=1, axis2=2) <= 0)
                or np.any(self.emission <= 0) or np.any(self.emission >= 1)):
            raise ValueError("positive self transitions and interior emissions required")
        for a in (self.transition, self.emission):
            if np.max(abs(a.astype(np.float64).sum(axis=1)-1)) > 1e-12:
                raise ValueError("stored conditional columns must sum to one")
        if np.any(abs(self.readout) > 1):
            raise ValueError("readout coefficient outside bounded profile")
        self.identity = digest({name: getattr(self, name) for name in ARRAYS})
        self.parent = parent
        self._sealed = True

    def initial(self):
        q = np.log(self.prior.astype(np.float64))
        return State(self.identity, RUNTIME_ID, 0, frozen(q-log_total(q), "<f8"))

    def validate(self, state):
        if (not isinstance(state, State) or state.model_id != self.identity
                or state.runtime_id != RUNTIME_ID or type(state.cursor) is not int
                or not 0 <= state.cursor < 2**63):
            raise ValueError("model/runtime/frontier identity mismatch")
        q = state.log_joint
        if (q.shape != self.prior.shape or q.dtype != np.dtype("<f8")
                or not np.isfinite(q).all() or abs(log_total(q)) > 1e-12):
            raise ValueError("normalized finite log posterior required")

    def step(self, observation, state=None):
        state = self.initial() if state is None else state
        self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer observation, minus or plus, required")
        proposal = message(self.transition, self.emission, state.log_joint, state.cursor, observation)
        normalizer = log_total(proposal)
        if not np.isfinite(normalizer):
            raise ValueError("nonfinite evidence normalizer")
        next_state = State(self.identity, RUNTIME_ID, state.cursor+1,
                           frozen(proposal-normalizer, "<f8"))
        self.validate(next_state)
        return next_state, float(np.exp(normalizer))

    def outputs(self, state):
        self.validate(state)
        return self.readout.astype(np.float64) @ state.joint.ravel()

    def forecast_plus(self, state):
        self.validate(state)
        return float(np.exp(log_total(message(self.transition, self.emission,
                                              state.log_joint, state.cursor, 1))))

    def dumps(self):
        meta = dict(schema=SCHEMA, identity=self.identity, parent=self.parent)
        stream = io.BytesIO()
        np.savez(stream, metadata=np.frombuffer(json.dumps(meta, sort_keys=True).encode(), dtype="u1"),
                 **{name: getattr(self, name) for name in ARRAYS})
        return stream.getvalue()

    @classmethod
    def loads(cls, raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(info.file_size for info in z.infolist()) > 1048576:
                raise ValueError("bounded weight archive required")
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            if set(z.files) != set(ARRAYS)|{"metadata"}:
                raise ValueError("exact weight manifest required")
            if any(z[name].dtype != np.dtype("<f4") for name in ARRAYS):
                raise ValueError("stored weights must be exact little-endian F32")
            meta = json.loads(z["metadata"].tobytes())
            if meta["schema"] != SCHEMA:
                raise ValueError("unknown weight schema")
            model = cls(*(z[name] for name in ARRAYS), parent=meta["parent"])
        if model.identity != meta["identity"]:
            raise ValueError("weight identity mismatch")
        return model

    def checkpoint(self, state):
        self.validate(state)
        return json.dumps(dict(schema=STATE_SCHEMA, model_id=state.model_id,
            runtime_id=state.runtime_id, cursor=state.cursor, log_joint=state.log_joint.tolist()),
            sort_keys=True, allow_nan=False).encode()

    def restore(self, raw):
        item = json.loads(raw)
        if item["schema"] != STATE_SCHEMA:
            raise ValueError("unknown state schema")
        state = State(item["model_id"], item["runtime_id"], item["cursor"],
                      frozen(item["log_joint"], "<f8"))
        self.validate(state)
        return state


class DividedBelief:
    """Grouped computation with one owner/frontier and global posterior mass."""
    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("division topology and state are owned by this actor")
        object.__setattr__(self, name, value)

    def __init__(self, model, state, partitions):
        model.validate(state)
        groups = tuple(tuple(g) for g in partitions)
        flat = [i for g in groups for i in g]
        if (not groups or any(not g for g in groups)
                or any(type(i) is not int for i in flat)
                or sorted(flat) != list(range(len(model.prior)))):
            raise ValueError("disjoint complete nonempty hypothesis partition required")
        self.model, self.state, self.partitions = model, state, groups
        self._sealed = True

    def step(self, observation):
        self.model.validate(self.state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one integer observation required")
        proposal = np.zeros_like(self.state.log_joint)
        for group in self.partitions:
            ids = np.array(group)
            proposal[ids] = message(self.model.transition[ids], self.model.emission[ids],
                                   self.state.log_joint[ids], self.state.cursor, observation)
        scale = log_total(proposal)
        if not np.isfinite(scale):
            raise ValueError("nonfinite global evidence")
        result = State(self.model.identity, RUNTIME_ID, self.state.cursor+1,
                       frozen(proposal-scale, "<f8"))
        self.model.validate(result)
        object.__setattr__(self, "state", result)
        return result, float(np.exp(scale))

    def child_masses(self):
        return tuple(float(np.exp(log_total(self.state.log_joint[list(g)])))
                     for g in self.partitions)
