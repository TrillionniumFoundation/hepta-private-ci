"""Finite Gaussian heat fields with a directly fitted shared semantic channel.

The forward drift uses the potential-gradient block of Y.  The semantic block
is a heat-solution quotient under that same drift.  It is not a second force.
This numerical profile uses NumPy binary64, stable log weights and bounded work;
it does not promise bit identity across BLAS implementations.
"""

from dataclasses import dataclass, replace
import json
import math
import numbers

import numpy as np
from scipy.special import logsumexp


SCHEMA = "hepta.gaussian-decoupling-field.v1"
FAMILY = "gaussian-mixture-analytic-fbsde-v1"
NUMERIC_PROFILE = "numpy-binary64-logsumexp-v1"
MAX_COORDINATES = 4_194_304
MAX_QUERY_TERMS = 16_777_216
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024


def _real(value, name, positive=False):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} must be a finite real number")
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{name} is not representable") from exc
    if not math.isfinite(result) or (positive and result <= 0):
        raise ValueError(f"{name} is outside the finite numerical domain")
    return result


def _array(value, name, ndim):
    raw = np.asarray(value)
    if raw.dtype.kind not in "iuf" or raw.ndim != ndim or not raw.size:
        raise ValueError(f"{name} must be a nonempty real {ndim}-D array")
    result = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(result).all():
        raise ValueError(f"{name} contains a nonfinite coordinate")
    result.setflags(write=False)
    return result


@dataclass(frozen=True)
class GaussianField:
    centers: np.ndarray
    masses: np.ndarray
    readout: np.ndarray
    ell2: float
    sigma: float
    nu: float
    horizon: float

    def __post_init__(self):
        for key, ndim in (("centers", 2), ("masses", 1), ("readout", 2)):
            object.__setattr__(self, key, _array(getattr(self, key), key, ndim))
        k = len(self.centers)
        if len(self.masses) != k or len(self.readout) != k:
            raise ValueError("centers, masses and readout must have the same rows")
        if self.centers.size + self.readout.size + k > MAX_COORDINATES:
            raise ValueError("field exceeds the coordinate budget")
        if (self.masses < 0).any() or not (self.masses > 0).any():
            raise ValueError("masses must be nonnegative with positive total mass")
        for key in ("ell2", "sigma", "nu", "horizon"):
            object.__setattr__(self, key, _real(getattr(self, key), key, True))
        sigma2 = self.sigma * self.sigma
        if not math.isfinite(sigma2) or sigma2 <= 0:
            raise ValueError("sigma squared is not positive and representable")
        lam = sigma2 / self.nu
        if not math.isfinite(lam) or lam <= 0:
            raise ValueError("lambda is not positive and representable")
        if not math.isfinite(self.ell2 + sigma2 * self.horizon):
            raise ValueError("heat width is not representable")

    @property
    def lam(self):
        return self.sigma**2 / self.nu

    def _state(self, t, inputs):
        t = _real(t, "time")
        if t < 0 or t > self.horizon:
            raise ValueError("time must belong to [0, T]")
        x = _array(inputs, "inputs", 2)
        n, d = x.shape
        if d != self.centers.shape[1]:
            raise ValueError("input dimension differs from the field state")
        if n * self.centers.size > MAX_QUERY_TERMS:
            raise ValueError("query exceeds the declared numerical work budget")
        width = self.ell2 + self.sigma**2 * (self.horizon - t)
        log_mass = np.full(len(self.masses), -np.inf)
        active = self.masses > 0
        log_mass[active] = np.log(self.masses[active])
        log_mass -= logsumexp(log_mass)
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            difference = x[:, None, :] - self.centers[None, :, :]
            squared = np.einsum("nkd,nkd->nk", difference, difference)
            logits = log_mass[None, :] - 0.5 * (squared / width)
        if not np.isfinite(squared).all() or not np.isfinite(logits[:, active]).all():
            raise ValueError("distance is outside the representable profile")
        partition = logsumexp(logits, axis=1)
        probabilities = np.exp(logits - partition[:, None])
        log_heat = (d / 2) * (math.log(self.ell2) - math.log(width)) + partition
        return x, width, probabilities, log_heat

    def features(self, t, inputs):
        """Shared normalized heat basis; independent of semantic readout."""
        return self._state(t, inputs)[2]

    def evaluate(self, t, inputs):
        x, width, probabilities, log_heat = self._state(t, inputs)
        mean_center = probabilities @ self.centers
        control = (self.lam / width) * (x - mean_center)
        result = {
            "potential": -self.lam * log_heat,
            "control_u": control,
            "semantic_u": probabilities @ self.readout,
            "drift": -self.nu * control,
        }
        if any(not np.isfinite(a).all() for a in result.values()):
            raise ValueError("field output is outside the finite profile")
        return result

    def noise_fields(self, t, inputs):
        """Return the control and semantic Z blocks, without sampling paths."""
        x, width, p, _ = self._state(t, inputs)
        n, d = x.shape
        m = self.readout.shape[1]
        if n * (d * d + m * d + len(self.masses) * (d + m)) > MAX_QUERY_TERMS:
            raise ValueError("noise-field query exceeds the work budget")
        dc = self.centers[None, :, :] - (p @ self.centers)[:, None, :]
        db = self.readout[None, :, :] - (p @ self.readout)[:, None, :]
        covariance = np.einsum("nk,nki,nkj->nij", p, dc, dc)
        cross = np.einsum("nk,nkm,nkd->nmd", p, db, dc)
        inverse_width = 1.0 / width
        result = {
            "control_z": self.sigma * self.lam *
                (np.eye(d)[None, :, :] * inverse_width -
                 (covariance * inverse_width) * inverse_width),
            "semantic_z": (self.sigma / width) * cross,
        }
        if any(not np.isfinite(a).all() for a in result.values()):
            raise ValueError("noise-field output is outside the finite profile")
        return result

    def with_readout(self, readout):
        return replace(self, readout=readout)

    def to_dict(self):
        return {
            "schema": SCHEMA, "family": FAMILY, "numeric_profile": NUMERIC_PROFILE,
            "centers": self.centers.tolist(), "masses": self.masses.tolist(),
            "readout": self.readout.tolist(), "ell2": self.ell2,
            "sigma": self.sigma, "nu": self.nu, "T": self.horizon,
        }

    def to_json(self):
        result = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False)
        if len(result.encode()) > MAX_ARTIFACT_BYTES:
            raise ValueError("serialized field exceeds the artifact budget")
        return result

    @classmethod
    def from_dict(cls, obj):
        keys = {"schema", "family", "numeric_profile", "centers", "masses",
                "readout", "ell2", "sigma", "nu", "T"}
        if not isinstance(obj, dict) or set(obj) != keys:
            raise ValueError("field artifact keys do not match the schema")
        if (obj["schema"], obj["family"], obj["numeric_profile"]) != (
                SCHEMA, FAMILY, NUMERIC_PROFILE):
            raise ValueError("field identity/profile is unsupported")
        return cls(obj["centers"], obj["masses"], obj["readout"],
                   obj["ell2"], obj["sigma"], obj["nu"], obj["T"])

    @classmethod
    def from_json(cls, text):
        if not isinstance(text, str) or len(text.encode()) > MAX_ARTIFACT_BYTES:
            raise ValueError("invalid or oversized field JSON")
        def unique_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate JSON field")
                result[key] = value
            return result
        return cls.from_dict(json.loads(text, object_pairs_hook=unique_keys))


def fit_readout(field, inputs, targets, ridge, *, sample_weights=None,
                protected_inputs=None):
    """Direct weighted ridge fit in the shared heat basis, with optional protection.

    The mean squared data loss plus ridge/2 times the squared readout change is
    minimized.  Protection fixes semantic values on declared input anchors only.
    An SVD nullspace uses a recorded numerical rank threshold; deployed checks
    report the actual residual instead of asserting exact arithmetic.
    """
    ridge = _real(ridge, "ridge", True)
    x = _array(inputs, "training inputs", 2)
    y = _array(targets, "training targets", 2)
    phi = field.features(0.0, x)
    if len(y) != len(x) or y.shape[1] != field.readout.shape[1]:
        raise ValueError("target dimensions disagree with the field")
    weights = np.ones(len(x)) if sample_weights is None else _array(sample_weights, "sample weights", 1)
    if weights.shape != (len(x),) or (weights < 0).any() or not np.any(weights > 0):
        raise ValueError("invalid sample weights")
    total = float(np.sum(weights))
    if not math.isfinite(total):
        raise ValueError("sample weight total is not representable")
    scale = np.sqrt(weights / total)[:, None]
    k = phi.shape[1]
    if k > 1024 or len(x) * k + k * k > MAX_QUERY_TERMS:
        raise ValueError("fit exceeds the dense-SVD work profile")
    nullspace = np.eye(k)
    protected_phi = None
    rank_tolerance = 0.0
    protected_rank = 0
    if protected_inputs is not None:
        protected_phi = field.features(0.0, protected_inputs)
        _, singular, vt = np.linalg.svd(
            protected_phi, full_matrices=len(protected_phi) < k)
        rank_tolerance = float(max(protected_phi.shape) * np.finfo(float).eps * singular[0])
        protected_rank = int(np.sum(singular > rank_tolerance))
        nullspace = vt[protected_rank:].T
    design = (scale * phi) @ nullspace
    residual_target = scale * (y - phi @ field.readout)
    if nullspace.shape[1]:
        u, singular, vt = np.linalg.svd(design, full_matrices=False)
        coefficients = vt.T @ ((singular / (singular**2 + ridge))[:, None] * (u.T @ residual_target))
        delta = nullspace @ coefficients
        kkt = design.T @ (design @ coefficients - residual_target) + ridge * coefficients
        kkt_norm = float(np.linalg.norm(kkt))
    else:
        delta = np.zeros_like(field.readout)
        kkt_norm = 0.0
    candidate = field.with_readout(field.readout + delta)
    error = scale * (phi @ candidate.readout - y)
    protection_error = 0.0 if protected_phi is None else float(np.max(np.abs(protected_phi @ delta)))
    report = {
        "solver": "weighted-ridge-svd-in-protection-nullspace-v1",
        "training_rows": len(x), "basis_count": k,
        "outputs": y.shape[1], "ridge": ridge,
        "protected_rank": protected_rank,
        "protection_rank_tolerance": rank_tolerance,
        "free_basis_dimension": nullspace.shape[1],
        "reduced_stationarity_l2": kkt_norm,
        "protected_semantic_max_abs_change": protection_error,
        "weighted_data_half_mse": float(0.5 * np.sum(error**2)),
        "readout_change_l2": float(np.linalg.norm(delta)),
        "regularized_objective": float(0.5 * np.sum(error**2) + ridge * np.sum(delta**2) / 2),
        "neural_backward_calls": 0,
        "gradient_optimizer_steps": 0,
        "model_quality_evaluated": False,
    }
    if not all(math.isfinite(v) for v in report.values() if isinstance(v, float)):
        raise ValueError("fit diagnostics left the finite numerical profile")
    return candidate, report
