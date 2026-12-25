"""Exact public-observation keys; no history symbols or unknown targets."""
from dataclasses import dataclass, field
import hashlib
import json
import math
import struct
import sys
from types import MappingProxyType
import numpy as np
from root_dependencies import core, dep, FrozenVisibleKernel

PROFILE = "hepta.qvi.observable-floor.lookup.v1.h1.eta4.cap40"


def words(value):
    return np.asarray(value, dtype="<f8").tobytes(order="C")


def model_identity(parameters, mean, signal):
    digest = hashlib.sha256(b"hepta.fixed-runtime-model.v1")
    for key in core.SHAPES:
        digest.update(key.encode("ascii"))
        digest.update(words(parameters[key]))
    digest.update(words(mean))
    digest.update(signal.source_id.encode("ascii"))
    return digest.hexdigest()


@dataclass(frozen=True)
class RuntimeModel:
    parameters: dict
    mean: np.ndarray
    signal: object
    model_id: str = field(init=False)

    def __post_init__(self):
        if set(self.parameters) != set(core.SHAPES) or type(self.signal) is not FrozenVisibleKernel:
            raise ValueError("the exact original nine-block model and frozen visible law are required")
        parameters = {k: np.array(v, dtype=np.float64, copy=True) for k, v in self.parameters.items()}
        mean = np.array(self.mean, dtype=np.float64, copy=True)
        if (any(v.shape != core.SHAPES[k] or not np.isfinite(v).all() for k, v in parameters.items())
                or mean.shape != (64,) or not np.isfinite(mean).all()
                or np.any(mean < 0) or np.any(mean > 1) or np.any(mean[core.MISSING] != 0)):
            raise ValueError("invalid fixed-runtime model admission")
        for value in parameters.values():
            value.flags.writeable = False
        mean.flags.writeable = False
        object.__setattr__(self, "parameters", MappingProxyType(parameters))
        object.__setattr__(self, "mean", mean)
        object.__setattr__(self, "model_id", model_identity(parameters, mean, self.signal))
        self.check()

    def check(self):
        self.signal.check()
        if model_identity(self.parameters, self.mean, self.signal) != self.model_id:
            raise ValueError("the frozen runtime model changed")


def observation_key(observed, generation, remaining_units, state):
    observed = np.asarray(observed, dtype=np.float64)
    if (observed.shape != (1, 64) or not np.isfinite(observed).all()
            or np.any(observed < 0) or np.any(observed > 1) or np.any(observed[:, core.MISSING] != 0)
            or type(generation) is not int or type(remaining_units) is not int
            or remaining_units != core.remaining(generation)):
        raise ValueError("one masked public request and the actual cap40 clock are required")
    if type(state) is not dep.q.State:
        raise ValueError("an actual original QVI state is required")
    state.validate()
    flat = state.flat()
    if flat.shape != (1, 400) or not np.isfinite(flat).all():
        raise ValueError("one complete 400-coordinate state is required")
    return hashlib.sha256(b"hepta.public-observation-key.v1" + words(observed)
        + struct.pack("<II", generation, remaining_units) + words(flat)).hexdigest()


@dataclass(frozen=True)
class ObservablePolicy:
    model_id: str
    rows: dict
    policy_id: str = field(init=False)

    def __post_init__(self):
        def valid_key(key):
            return isinstance(key, str) and len(key) == 64 and all(c in "0123456789abcdef" for c in key)
        if not valid_key(self.model_id) or not self.rows:
            raise ValueError("a bound immutable nonempty policy table is required")
        rows = {}
        for key, value in self.rows.items():
            probability = tuple(float(x) for x in value)
            if (not valid_key(key) or len(probability) != 3
                    or any(not math.isfinite(x) or not 0 <= x <= 1 for x in probability)
                    or abs(math.fsum(probability)-1) > 16*sys.float_info.epsilon
                    or (probability != (1., 0., 0.) and min(probability) < 1/16)):
                raise ValueError("invalid visible policy row")
            rows[key] = probability
        payload = {"profile": PROFILE, "model_id": self.model_id, "rows": rows}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        object.__setattr__(self, "rows", MappingProxyType(rows))
        object.__setattr__(self, "policy_id", hashlib.sha256(raw).hexdigest())

    def lookup(self, public_key):
        try:
            return self.rows[public_key]
        except KeyError as error:
            raise ValueError("unknown exact public observation key") from error
