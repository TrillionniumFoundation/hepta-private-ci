"""Immutable CPU HCSN event stem; authored initialization and no-BP edits."""
from dataclasses import asdict, dataclass
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
from types import MappingProxyType

import numpy as np

from ..direct_stem_20261227.program import DirectProgram, FAMILIES
from ..direct_stem_20261227.upstream.config import HCSNConfig, parameter_manifest
from ..theta_memory_20261229.memory import from_tolerance, preserved_readout_proposal

SCHEMA = "hepta.hcsn.dynamic-lease-model.v1"
ENCODER = "explicit-numeric32-box-v1"


def immutable(value, dtype="<f8"):
    value = np.ascontiguousarray(value, dtype=dtype)
    return np.frombuffer(value.tobytes(), dtype=dtype).reshape(value.shape)


def digest_arrays(metadata, arrays):
    h = hashlib.sha256(json.dumps(metadata, sort_keys=True, allow_nan=False).encode())
    for name in sorted(arrays):
        a = np.ascontiguousarray(arrays[name])
        h.update(name.encode() + str((a.shape, a.dtype.str)).encode() + a.tobytes())
    return h.hexdigest()


def runtime_id():
    root = Path(__file__).parent
    paths = [Path(__file__), root.parent / "theta_memory_20261229/memory.py",
             root.parent / "direct_stem_20261227/upstream/config.py",
             root / "hia_kernel.py", root / "affine_step.hepta"]
    return digest_arrays({"numpy": np.__version__, "arithmetic": "float64",
                          "machine": platform.machine(), "byteorder": sys.byteorder},
                         {str(i): np.frombuffer(p.read_bytes(), dtype="u1")
                          for i, p in enumerate(paths)})


def affine_coefficients(drive, time, dt_min, dt_max):
    """Current upstream triangular flow, with stable slow-decay integral."""
    dt = dt_min + (dt_max - dt_min) / (1 + np.exp(-np.clip(time, -700, 700)))
    distance = .825 - drive
    y = np.maximum(distance, 0.)
    z, gap = np.exp(-y), -np.expm1(-y)
    call = gap * gap * ((469/2474)*(2+z) + (2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*np.exp(-4*y)-gap)
    call = np.clip(call, 0., 1.)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(distance >= 0, (.625+.5*y)*z*z,
                   1-.375*np.exp(2*np.minimum(distance, 0.)))
    lam, eq = .5+hit, .5/(.5+hit)
    steady = (3*call+9*put+4*eq*hit)/16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    absolute = np.abs(lam-.75)*dt
    ratio = np.divide(-np.expm1(-absolute), absolute,
                      out=np.ones_like(absolute), where=absolute != 0)
    g = .75*.25*hit*dt*np.exp(-np.minimum(lam, .75)*dt)*ratio
    return dict(db=db, g=g, rb=-np.expm1(-.75*dt)*steady-g*eq,
                da=da, ra=-np.expm1(-lam*dt)*eq, dt=dt,
                call=call, put=put, hit=hit)


@dataclass(frozen=True)
class State:
    core_id: str
    cursor: int
    physical_time: float
    boundary: np.ndarray
    ready: np.ndarray
    memory: np.ndarray
    receipt: int = 0
    receipt_cursor: int = -1


class Stem:
    """Immutable parameters; every step returns a fresh complete state."""

    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("model parameters and contracts are immutable")
        object.__setattr__(self, name, value)

    def __init__(self, config, core, readout, rates, memory_weights, *,
                 encoder=ENCODER, backend="numpy", parent=None,
                 contract="numeric-probes-and-theta-v1", exact_receipt=False):
        self.config_json = json.dumps(asdict(config), sort_keys=True, allow_nan=False)
        self.encoder, self.backend, self.parent = encoder, backend, parent
        self.contract = contract
        if type(exact_receipt) is not bool:
            raise ValueError("explicit exact-memory profile required")
        self.exact_receipt = exact_receipt
        self.core = MappingProxyType({k: immutable(v, "<f4") for k, v in core.items()})
        self.readout = immutable(readout, "<f4")
        self.rates, self.memory_weights = immutable(rates), immutable(memory_weights)
        self.runtime = runtime_id()
        c = self.config
        if c.bias is not True or c.width < 4:
            raise ValueError("biased width >= 4 event profile required")
        if c.input_dim != 32 or self.readout.shape != (28, c.width+7):
            raise ValueError("explicit 32-input/seven-family readout contract required")
        if (self.rates.ndim != 1 or self.rates.shape != self.memory_weights.shape
                or not len(self.rates) or np.any(self.rates <= 0)
                or np.any(self.memory_weights <= 0)
                or abs(float(self.memory_weights.sum())-1) > 1e-12):
            raise ValueError("positive normalized memory profile required")
        if not all(np.isfinite(v).all() for v in
                   [*self.core.values(), self.readout, self.rates, self.memory_weights]):
            raise ValueError("finite weights required")
        if (backend not in ("numpy", "hia-f64") or not isinstance(encoder, str) or not encoder
                or not isinstance(contract, str) or not contract):
            raise ValueError("unsupported execution/encoder contract")
        required = {s["name"]: tuple(s["shape"]) for s in parameter_manifest(c)
                    if not s["name"].startswith("heads.")}
        if set(self.core) != set(required) or any(self.core[k].shape != v for k, v in required.items()):
            raise ValueError("complete core parameter manifest required")
        self.core_id = digest_arrays(
            dict(schema=SCHEMA, config=self.config_json, runtime=self.runtime,
                 encoder=encoder, backend=backend, exact_receipt=exact_receipt),
            dict(self.core, rates=self.rates, memory_weights=self.memory_weights))
        self.identity = digest_arrays(dict(core=self.core_id, contract=contract), {"readout": self.readout})
        self._sealed = True

    @property
    def config(self):
        return HCSNConfig(**json.loads(self.config_json))

    @classmethod
    def direct(cls, preset="smoke", backend="numpy"):
        program = DirectProgram(preset)
        arrays = {s.name: program.fill(s, 0, s.numel).reshape(s.shape) for s in program.specs}
        c = program.config
        w = np.zeros((28, c.width+7), dtype=np.float32)
        for i, family in enumerate(FAMILIES):
            w[4*i:4*i+4, :c.width] = arrays["heads."+family+".weight"]
            w[4*i:4*i+4, -1] = arrays["heads."+family+".bias"]
        # MEM reads four explicit physical-time lowpass channels.
        w[4:8] = 0
        w[4:8, c.width:c.width+4] = np.eye(4)
        memory = from_tolerance(.05)
        return cls(c, {k: v for k, v in arrays.items() if not k.startswith("heads.")},
                   w, memory.rates, memory.weights, backend=backend)

    def initial(self):
        c = self.config
        return State(self.core_id, 0, 0.,
                     immutable(np.full((c.layers, c.width), c.initial_boundary)),
                     immutable(np.full((c.layers, c.width), c.initial_ready)),
                     immutable(np.full((4, len(self.rates)), .5)))

    def validate_state(self, state):
        c = self.config
        if (not isinstance(state, State) or state.core_id != self.core_id
                or type(state.cursor) is not int or not 0 <= state.cursor < 2**63
                or not np.isfinite(state.physical_time) or state.physical_time < 0):
            raise ValueError("state core/encoder/clock/runtime identity mismatch")
        if (type(state.receipt) is not int or state.receipt not in (-1, 0, 1)
                or type(state.receipt_cursor) is not int
                or (state.receipt == 0 and state.receipt_cursor != -1)
                or (state.receipt != 0 and not 0 <= state.receipt_cursor < state.cursor)
                or (not self.exact_receipt and state.receipt != 0)):
            raise ValueError("exact-memory value/frontier mismatch")
        for v, shape in ((state.boundary, (c.layers, c.width)),
                         (state.ready, (c.layers, c.width)),
                         (state.memory, (4, len(self.rates)))):
            if (v.shape != shape or v.dtype != np.dtype("<f8")
                    or not np.isfinite(v).all() or np.any(v < -1e-12) or np.any(v > 1+1e-12)):
                raise ValueError("invalid dynamic state")

    def step(self, inputs, state=None, *, elapsed=1., native=None):
        state = self.initial() if state is None else state
        self.validate_state(state)
        if np.iscomplexobj(inputs):
            raise ValueError("real numeric32 input required")
        x = np.asarray(inputs, dtype=np.float64)
        if x.shape != (32,) or not np.isfinite(x).all() or np.max(abs(x)) > 1:
            raise ValueError("finite numeric32 input in [-1,1] required")
        if self.exact_receipt and x[0] not in (-1., 0., 1.):
            raise ValueError("receipt coordinate must be -1, 0 or +1")
        if not np.isfinite(elapsed) or not 0 <= elapsed <= 1e6:
            raise ValueError("physical elapsed time outside profile")
        if self.backend == "hia-f64":
            from .hia_kernel import NativeAffineStep
            expected = hashlib.sha256(Path(__file__).with_name("affine_step.hepta").read_bytes()).hexdigest()
            if (not isinstance(native, NativeAffineStep)
                    or native.receipt["source_sha256"] != expected):
                raise ValueError("pinned native backend must be explicitly supplied")
        c = self.config
        hidden = self.core["input_projection.weight"] @ x + self.core["input_projection.bias"]
        boundary, ready = [], []
        for i in range(c.layers):
            prefix = "blocks."+str(i)+"."
            norm = np.sqrt(np.mean(hidden*hidden)+c.rms_eps)
            if not np.isfinite(norm):
                raise ValueError("nonfinite hidden normalization")
            u = hidden / norm
            pre = {site: self.core[prefix+site+".weight"] @ u + self.core[prefix+site+".bias"]
                   for site in ("drive", "time", "gate")}
            if not all(np.isfinite(value).all() for value in pre.values()):
                raise ValueError("nonfinite HCSN preactivation")
            q = affine_coefficients(pre["drive"], pre["time"], c.dt_min, c.dt_max)
            if self.backend == "hia-f64":
                b, a = native.step(state.boundary[i], state.ready[i], q)
            else:
                b = q["db"]*state.boundary[i]+q["g"]*state.ready[i]+q["rb"]
                a = q["da"]*state.ready[i]+q["ra"]
            mix = 6*(b-.375)/(1+np.exp(-np.clip(pre["gate"], -700, 700)))
            hidden = hidden + c.effective_residual_scale*(
                self.core[prefix+"out.weight"] @ mix + self.core[prefix+"out.bias"])
            if not np.isfinite(hidden).all():
                raise ValueError("nonfinite residual hidden state")
            boundary.append(b)
            ready.append(a)
        decay = np.exp(-self.rates*elapsed)
        gain = -np.expm1(-self.rates*elapsed)
        drive = np.broadcast_to(np.asarray(boundary)[-1, :4, None], state.memory.shape)
        if self.backend == "hia-f64":
            zero = np.zeros_like(state.memory)
            memory, _ = native.step(state.memory, drive,
                                    dict(db=np.broadcast_to(decay, state.memory.shape),
                                         g=np.broadcast_to(gain, state.memory.shape),
                                         rb=zero, da=zero, ra=zero))
        else:
            memory = decay*state.memory + gain*drive
        receipt, receipt_cursor = state.receipt, state.receipt_cursor
        if self.exact_receipt and x[0] != 0:
            receipt, receipt_cursor = int(x[0]), state.cursor
        features = np.r_[hidden, 2*(memory @ self.memory_weights-.5),
                         receipt, float(self.exact_receipt and receipt == 0), 1.]
        next_state = State(self.core_id, state.cursor+1, state.physical_time+float(elapsed),
                           immutable(boundary), immutable(ready), immutable(memory),
                           receipt, receipt_cursor)
        self.validate_state(next_state)
        outputs = self.readout.astype(np.float64) @ features
        if not np.isfinite(features).all() or not np.isfinite(outputs).all():
            raise ValueError("nonfinite features or readout")
        return outputs, next_state, immutable(features)

    def replace_readout(self, readout):
        return Stem(self.config, self.core, readout, self.rates, self.memory_weights,
                    encoder=self.encoder, backend=self.backend, parent=self.identity,
                    contract=self.contract, exact_receipt=self.exact_receipt)

    def edit(self, family, features, targets, protected, *, max_norm=10.):
        """Reuse the existing field solver; check the materialized F32 result."""
        if family not in FAMILIES:
            raise ValueError("unknown role family")
        first = 4*FAMILIES.index(family)
        old = self.readout[first:first+4].T.astype(np.float64)
        candidate, metrics = preserved_readout_proposal(
            old, features, targets, protected, max_update_norm=max_norm)
        w = self.readout.copy()
        with np.errstate(over="ignore", invalid="ignore"):
            w[first:first+4] = candidate.T.astype(np.float32)
        actual = w[first:first+4].T.astype(np.float64)
        if not np.isfinite(actual).all():
            raise ValueError("nonfinite stored F32 candidate")
        stored_norm = float(np.linalg.norm(actual-old))
        if not np.isfinite(stored_norm) or stored_norm > max_norm:
            raise ValueError("stored F32 candidate exceeds the declared update norm budget")
        edit_error = float(np.max(abs(features @ actual-targets), initial=0))
        preserve_error = float(np.max(abs(protected @ (actual-old)), initial=0))
        if edit_error > 2e-5 or preserve_error > 2e-6:
            raise ValueError("stored F32 edit/retention residual exceeds profile")
        metrics = dict(metrics, stored_edit_error=edit_error, stored_protect_error=preserve_error,
                       stored_update_norm=stored_norm,
                       stored_constraints_evaluated_on="materialized F32 candidate")
        return self.replace_readout(w), metrics

    def dumps(self):
        meta = dict(schema=SCHEMA, config=self.config_json, encoder=self.encoder,
                    backend=self.backend, parent=self.parent, runtime=self.runtime,
                    identity=self.identity, core_id=self.core_id, contract=self.contract,
                    exact_receipt=self.exact_receipt)
        stream = io.BytesIO()
        np.savez(stream, metadata=np.frombuffer(json.dumps(meta, sort_keys=True).encode(), dtype="u1"),
                 readout=self.readout, rates=self.rates, memory_weights=self.memory_weights, **self.core)
        return stream.getvalue()

    @classmethod
    def loads(cls, raw):
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            meta = json.loads(archive["metadata"].tobytes())
            if meta["schema"] != SCHEMA or meta["runtime"] != runtime_id():
                raise ValueError("model schema/runtime changed")
            arrays = {k: archive[k] for k in archive.files if k != "metadata"}
        result = cls(HCSNConfig(**json.loads(meta["config"])),
                     {k: v for k, v in arrays.items() if k not in ("readout", "rates", "memory_weights")},
                     arrays["readout"], arrays["rates"], arrays["memory_weights"],
                     encoder=meta["encoder"], backend=meta["backend"], parent=meta["parent"],
                     contract=meta["contract"], exact_receipt=meta["exact_receipt"])
        if result.identity != meta["identity"] or result.core_id != meta["core_id"]:
            raise ValueError("model payload identity mismatch")
        return result
