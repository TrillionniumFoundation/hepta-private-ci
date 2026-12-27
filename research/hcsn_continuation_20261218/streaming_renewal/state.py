"""Bounded stream state and lossless JSON checkpoints for renewal transport."""

import hashlib
import json
import math
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import scipy

REFERENCE = Path(__file__).resolve().parents[2] / "hcsn_moving_boundary_20261218"
if str(REFERENCE) not in sys.path:
    sys.path.insert(0, str(REFERENCE))
from aggregate_renewal.forward import AggregateProfile

SCHEMA = "hcsn.aggregate-stream.v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def execution_identity():
    sources = [Path(__file__), Path(__file__).with_name("transition.py")]
    sources += [REFERENCE / name for name in (
        "moving_boundary.py", "renewal_transport.py", "aggregate_renewal/forward.py"
    )]
    return digest({
        "schema": SCHEMA, "python": platform.python_version(),
        "numpy": np.__version__, "scipy": scipy.__version__,
        "sources": {str(p.relative_to(REFERENCE.parent)):
                    hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
    })


@dataclass(frozen=True)
class StreamProfile:
    dt: float
    refractory: float
    nodes: int = 128
    cutoff: float = 4.0
    mass_tolerance: float = 1e-8
    max_steps: int = 4096
    array_budget_bytes: int = 64 * 1024 * 1024
    quadrature: AggregateProfile = field(init=False, repr=False)

    def __post_init__(self):
        if (getattr(self.dt, "requires_grad", False) or np.ndim(self.dt) != 0
                or not math.isfinite(float(self.dt)) or float(self.dt) <= 0
                or type(self.max_steps) is not int or not 1 <= self.max_steps <= 1_000_000):
            raise ValueError("positive fixed dt and a bounded integer horizon required")
        base = AggregateProfile(
            [0.0, float(self.dt)], self.refractory, self.nodes, self.cutoff,
            self.mass_tolerance, self.array_budget_bytes,
        )
        if base.delay_steps > self.max_steps:
            raise ValueError("delay queue exceeds the configured maximum horizon")
        estimate = base.estimated_array_bytes + 8 * (self.nodes + base.delay_steps + 1)
        if estimate > self.array_budget_bytes:
            raise MemoryError("stream state and local work exceed the named-array budget")
        for name in ("dt", "refractory", "cutoff", "mass_tolerance"):
            object.__setattr__(self, name, float(getattr(self, name)))
        object.__setattr__(self, "quadrature", base)

    def contract(self):
        return {name: getattr(self, name) for name in (
            "dt", "refractory", "nodes", "cutoff", "mass_tolerance", "max_steps",
            "array_budget_bytes"
        )}


@dataclass(frozen=True)
class StreamModel:
    profile: StreamProfile
    initial_margin: float
    reset_margin: float
    drift: float
    sigma: float
    model_id: str = field(init=False)

    def __post_init__(self):
        if not isinstance(self.profile, StreamProfile):
            raise TypeError("StreamProfile required")
        for name in ("initial_margin", "reset_margin", "drift", "sigma"):
            value = getattr(self, name)
            if getattr(value, "requires_grad", False) or np.ndim(value) != 0:
                raise ValueError("ordinary fixed scalar model parameters required")
            value = float(value)
            if not math.isfinite(value) or (name != "drift" and value <= 0):
                raise ValueError("finite parameters and positive margins/diffusion required")
            object.__setattr__(self, name, value)
        physical = {name: getattr(self, name) for name in (
            "initial_margin", "reset_margin", "drift", "sigma"
        )}
        object.__setattr__(self, "model_id", digest({
            "schema": SCHEMA, "profile": self.profile.contract(), "physical": physical,
        }))


@dataclass(frozen=True)
class StreamState:
    model_id: str
    step: int
    boundary: float
    density: np.ndarray
    queue: np.ndarray
    count: float

    @property
    def state_array_bytes(self):
        return self.density.nbytes + self.queue.nbytes


def make_state(model, step, boundary, density, queue, count):
    profile = model.profile
    rho = np.array(density, dtype=np.float64, copy=True)
    recent = np.array(queue, dtype=np.float64, copy=True)
    if (type(step) is not int or not 0 <= step <= profile.max_steps
            or rho.shape != (profile.nodes,)
            or recent.shape != (profile.quadrature.delay_steps + 1,)
            or not np.isfinite(rho).all() or not np.isfinite(recent).all()
            or np.any(rho < 0) or np.any(recent < 0)
            or np.ndim(boundary) != 0 or not math.isfinite(float(boundary))
            or np.ndim(count) != 0 or not math.isfinite(float(count)) or count < 0):
        raise ValueError("invalid finite stream state")
    fixed_prefix = max(0, profile.quadrature.delay_steps + 1 - step)
    if np.any(recent[:fixed_prefix] != 0):
        raise ValueError("negative-time and initial flux must remain zero")
    if step == 0 and (np.any(rho != 0) or count != 0):
        raise ValueError("initial stream contains only the pending initial atom")
    rho.setflags(write=False)
    recent.setflags(write=False)
    return StreamState(model.model_id, step, float(boundary), rho, recent, float(count))


def begin(model, boundary):
    return make_state(model, 0, boundary, np.zeros(model.profile.nodes),
                      np.zeros(model.profile.quadrature.delay_steps + 1), 0.0)


def checkpoint(model, state):
    if state.model_id != model.model_id:
        raise ValueError("state/model identity mismatch")
    checked = make_state(model, state.step, state.boundary, state.density,
                         state.queue, state.count)
    body = {"schema": SCHEMA, "model_id": model.model_id,
            "execution_id": execution_identity(), "state": {
                "step": checked.step, "boundary": checked.boundary,
                "density": checked.density.tolist(), "queue": checked.queue.tolist(),
                "count": checked.count,
            }}
    return canonical({"body": body, "sha256": digest(body)})


def restore(model, payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate checkpoint field")
            result[key] = value
        return result

    value = json.loads(payload, object_pairs_hook=unique)
    if not isinstance(value, dict) or set(value) != {"body", "sha256"}:
        raise ValueError("invalid checkpoint envelope")
    body = value["body"]
    if (not isinstance(body, dict)
            or set(body) != {"schema", "model_id", "execution_id", "state"}
            or value["sha256"] != digest(body)
            or body["schema"] != SCHEMA or body["model_id"] != model.model_id
            or body["execution_id"] != execution_identity()):
        raise ValueError("checkpoint integrity, model or execution identity mismatch")
    data = body["state"]
    if not isinstance(data, dict) or set(data) != {"step", "boundary", "density", "queue", "count"}:
        raise ValueError("invalid checkpoint state fields")
    return make_state(model, data["step"], data["boundary"], data["density"],
                      data["queue"], data["count"])
