"""One fixed-domain kinetic clock. This module grants no owner permission."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
import struct

import numpy as np


class Backend(Enum):
    HCSN = "hcsn"
    LINEAR = "ordinary_linear"
    TANH = "ordinary_tanh"


THETA_LIMIT = math.log(1.25)
DOMAIN_MAX_RATE = 1.25
PERIOD_NS = 25_000_000
REFRACTORY_NS = 50_000_000
SCHEMA = "hepta.native-kinetic-clock.v1"


def fp64(value):
    return struct.pack("<d", value).hex()


def static_stamp(metadata, arrays):
    """Bind complete static bytes, not a substitute for retaining those bytes."""
    record = {"metadata": metadata, "arrays": {}}
    for name, array in sorted(arrays.items()):
        if name.startswith(("fast.", "eligibility.", "slow.")):
            continue
        if array.dtype.hasobject:
            raise TypeError("object array cannot be a static parameter")
        raw = array.tobytes(order="C")
        record["arrays"][name] = {"dtype": array.dtype.str, "shape": list(array.shape),
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class KineticClock:
    backend: Backend
    step_ns: int
    theta: float
    kappa: float
    original_rate_bound: float | None
    domain_rate_bound: float | None
    half_substeps: int
    full_substeps: int
    arrays: dict

    @classmethod
    def create(cls, backend, model, step_ns, theta, original_rate_admission):
        if not isinstance(backend, Backend) or type(step_ns) is not int:
            raise TypeError("typed backend and integer physical step required")
        if step_ns not in (12_500_000, 25_000_000) or PERIOD_NS % step_ns or REFRACTORY_NS % step_ns:
            raise ValueError("only the original two physical meshes are admitted")
        if model.dt != step_ns / 1_000_000_000 or model.dtype != np.dtype(np.float64):
            raise ValueError("model physical step or FP64 identity differs")
        if type(theta) is not float or not math.isfinite(theta) or abs(theta) > THETA_LIMIT:
            raise ValueError("kinetic log-rate outside the predeclared domain")
        kappa = math.exp(theta)
        if not math.isfinite(kappa) or not 0.8 <= kappa <= DOMAIN_MAX_RATE:
            raise ValueError("kinetic multiplier outside the predeclared domain")
        if backend is Backend.HCSN:
            if model.arm == "tanh":
                raise ValueError("H model cannot use an ordinary clock")
            bound = original_rate_admission(model)["exit_rate_bound"]
            if bound is None or not math.isfinite(bound) or bound <= 0:
                raise ValueError("actual original whole-domain rate bound required")
            margin = 1 + 64 * np.finfo(np.float64).eps
            domain = float(np.nextafter(DOMAIN_MAX_RATE * bound * margin, np.inf))
            if not math.isfinite(domain) or domain <= 0:
                raise ArithmeticError("finite fixed-domain rate bound unavailable")
            half = max(1, math.ceil(0.5 * model.dt * domain * margin))
            full = max(1, math.ceil(model.dt * domain * margin))
            if min(1 - 0.5 * model.dt * domain / half, 1 - model.dt * domain / full) < 0:
                raise ArithmeticError("fixed-domain positive substeps unavailable")
            return cls(backend, step_ns, theta, kappa, float(bound), domain, half, full, {})
        if model.arm != "tanh":
            raise ValueError("ordinary model must retain its original native geometry")
        tau = np.geomspace(0.05, 2, 28)
        full_time = model.dt * kappa / tau
        half_time = 0.5 * model.dt * kappa / tau
        arrays = {"tau": tau, "half_alpha": -np.expm1(-half_time),
            "alpha": -np.expm1(-full_time), "half_dalpha": half_time * np.exp(-half_time),
            "dalpha": full_time * np.exp(-full_time)}
        for value in arrays.values():
            if value.dtype != np.float64 or value.shape != (28,) or not np.isfinite(value).all():
                raise ArithmeticError("complete ordinary kinetic clock array")
            value.setflags(write=False)
        if any(np.any(arrays[name] <= 0) or np.any(arrays[name] >= 1) for name in ("alpha", "half_alpha")):
            raise ArithmeticError("ordinary kinetic interpolation is outside (0,1)")
        return cls(backend, step_ns, theta, kappa, None, None, 0, 0, arrays)

    def record(self):
        return {"schema": SCHEMA, "backend": self.backend.value, "step_ns": self.step_ns,
            "input_period_ns": PERIOD_NS, "refractory_ns": REFRACTORY_NS,
            "theta_fp64_le": fp64(self.theta), "kappa_fp64_le": fp64(self.kappa),
            "domain_theta_limit_fp64_le": fp64(THETA_LIMIT), "domain_max_rate_fp64_le": fp64(DOMAIN_MAX_RATE),
            "original_rate_bound_fp64_le": None if self.original_rate_bound is None else fp64(self.original_rate_bound),
            "domain_rate_bound_fp64_le": None if self.domain_rate_bound is None else fp64(self.domain_rate_bound),
            "half_substeps": self.half_substeps, "full_substeps": self.full_substeps,
            "half_order": 1 if self.backend is Backend.HCSN else None,
            "full_order": 3 if self.backend is Backend.HCSN else None,
            "clock_arrays": sorted(self.arrays), "constant_parameter_epoch": True}
