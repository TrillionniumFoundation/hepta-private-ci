"""Observation-span coordinates for a GELU body edit and one shared scorer.

This evaluates a nonlinear model, not a piecewise-affine/convex problem or an
optimizer. QR bases retain containing spaces, including possible null directions;
their column counts are not numerical ranks or minimal dimensions. Coordinates
need not be unique minimum-norm representatives of observation-equivalence classes.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.special import ndtr


def _array(value, name, ndim):
    a = np.asarray(value)
    if a.ndim != ndim or min(a.shape) < 1 or np.iscomplexobj(a) or not np.issubdtype(a.dtype, np.number):
        raise ValueError(name + ' must be a nonempty real numeric array')
    a = np.array(a, dtype=np.float64, copy=True)
    if not np.isfinite(a).all():
        raise ValueError(name + ' must be finite')
    a.flags.writeable = False
    return a


def gelu_exact(x):
    """Exact-form GELU x*Phi(x), evaluated numerically in float64."""
    x = np.asarray(x, dtype=np.float64)
    return x * ndtr(x)


def gelu_derivative(x):
    x = np.asarray(x, dtype=np.float64)
    with np.errstate(over='ignore', under='ignore'):
        pdf = np.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)
    return ndtr(x) + x * pdf


@dataclass(frozen=True)
class GeluEvaluation:
    logits: np.ndarray
    hidden: np.ndarray
    preactivation4: np.ndarray
    jacobian: np.ndarray | None


@dataclass(frozen=True)
class GeluPhysicalUpdate:
    adapter: np.ndarray
    head: np.ndarray
    fixed_b: np.ndarray
    delta_adapter: np.ndarray
    delta_head: np.ndarray
    delta_weight4: np.ndarray
    diagnostics: dict


@dataclass(frozen=True)
class GeluScorer:
    h1: np.ndarray
    z4: np.ndarray
    h3: np.ndarray
    b: np.ndarray
    a: np.ndarray
    head: np.ndarray
    bias: float
    qb: np.ndarray
    rb: np.ndarray
    v: np.ndarray
    vh: np.ndarray
    projected_h1: np.ndarray
    diagnostics: dict

    @property
    def body_shape(self):
        return self.b.shape[1], self.v.shape[1]

    @property
    def parameter_count(self):
        return math.prod(self.body_shape) + self.vh.shape[1]

    def pack(self, body=None, head=None):
        """Flatten physical-norm coordinates C and c in row-major order."""
        body = np.zeros(self.body_shape) if body is None else _array(body, 'C', 2)
        head = np.zeros(self.vh.shape[1]) if head is None else _array(head, 'c', 1)
        if body.shape != self.body_shape or head.shape != (self.vh.shape[1],):
            raise ValueError('coordinate dimensions disagree')
        return _array(np.concatenate((body.ravel(), head)), 'coordinates', 1)

    def unpack(self, theta):
        theta = _array(theta, 'coordinates', 1)
        if theta.shape != (self.parameter_count,):
            raise ValueError('coordinate length disagrees')
        count = math.prod(self.body_shape)
        return theta[:count].reshape(self.body_shape), theta[count:]

    def evaluate(self, theta, *, jacobian=False):
        """Return raw logits and optional analytic Jacobian, before group centering.

        For grouped probabilities the caller must center logits, Jacobian and
        targets by the same groups. Uses H3 + GELU(z+dz)-GELU(z): if baseline
        consistency is only approximate this is the explicitly anchored surrogate.
        """
        c_body, c_head = self.unpack(theta)
        with np.errstate(over='raise', invalid='raise'):
            z = self.z4 + self.projected_h1 @ c_body.T @ self.qb.T
            hidden = self.h3.copy()
            hidden[:, :self.b.shape[0]] += gelu_exact(z) - gelu_exact(self.z4)
            head = self.head + self.vh @ c_head
            logits = hidden @ head + self.bias
            jac = None
            if jacobian:
                factor = (gelu_derivative(z) * head[:self.b.shape[0]]) @ self.qb
                body_jac = np.einsum('ir,ik->irk', factor, self.projected_h1).reshape(len(z), -1)
                jac = _array(np.column_stack((body_jac, hidden @ self.vh)), 'Jacobian', 2)
        return GeluEvaluation(_array(logits, 'logits', 1), _array(hidden, 'hidden', 2),
                              _array(z, 'preactivation', 2), jac)

    def remainder_bounds(self, theta, step):
        """Raw first-order output remainder bounds, including body/head coupling.

        These analytic-real bounds are computed in float64, not interval-certified.
        They apply to the represented anchored model at any finite step, subject
        to representable numerical scale. Group centering must be handled outside.
        """
        _, head_now = self.unpack(theta)
        body_step, head_step = self.unpack(step)
        current = self.head + self.vh @ head_now
        dz = self.projected_h1 @ body_step.T @ self.qb.T
        dw4 = (self.vh @ head_step)[:self.b.shape[0]]
        sizes = np.linalg.norm(dz, axis=1)
        curvature = math.sqrt(2 / math.pi)
        slope = float(ndtr(math.sqrt(2)) + math.exp(-1) / math.sqrt(math.pi))
        bound = 0.5 * curvature * np.max(np.abs(current[:self.b.shape[0]])) * sizes ** 2
        bound += slope * np.linalg.norm(dw4) * sizes
        return {'raw_bounds': _array(bound, 'remainder bounds', 1),
                'gelu_second_derivative_abs_bound': curvature, 'gelu_first_derivative_abs_bound': slope,
                'includes_body_head_cross_term': True, 'interval_rounding_verified': False}

    def physical_updates(self, theta, *, storage_dtype='float64'):
        """Reconstruct A+deltaA and w+deltaw, then remeasure stored physical edits.

        Norms compare stored before/after arrays with the same stored fixed B.
        Baseline casts are reported separately. No native float32 execution is
        implied, and coordinate budgets are not enforced as stored-field budgets.
        """
        body, head = self.unpack(theta)
        if storage_dtype not in ('float32', 'float64'):
            raise ValueError('storage_dtype must be float32 or float64')
        with np.errstate(over='raise', invalid='raise'):
            da = np.linalg.solve(self.rb, body @ self.v.T)
            dh = self.vh @ head
            a0, w0, b0 = [value.astype(storage_dtype) for value in (self.a, self.head, self.b)]
            anew, wnew = (self.a + da).astype(storage_dtype), (self.head + dh).astype(storage_dtype)
            actual_a = anew.astype(np.float64) - a0.astype(np.float64)
            actual_h = wnew.astype(np.float64) - w0.astype(np.float64)
            actual_w = b0.astype(np.float64) @ actual_a
            nominal_w = self.qb @ body @ self.v.T
        diagnostics = {
            'coordinate_body_norm': float(np.linalg.norm(body)),
            'coordinate_head_norm': float(np.linalg.norm(head)),
            'stored_physical_body_norm': float(np.linalg.norm(actual_w)),
            'stored_physical_head_norm': float(np.linalg.norm(actual_h)),
            'stored_adapter_update_norm_not_physical_budget': float(np.linalg.norm(actual_a)),
            'body_reconstruction_max_abs_error': float(np.max(np.abs(actual_w - nominal_w))),
            'baseline_adapter_cast_norm': float(np.linalg.norm(a0.astype(np.float64) - self.a)),
            'baseline_head_cast_norm': float(np.linalg.norm(w0.astype(np.float64) - self.head)),
            'fixed_b_cast_norm': float(np.linalg.norm(b0.astype(np.float64) - self.b)),
            'storage_dtype': storage_dtype, 'physical_diagnostic_compute_dtype': 'float64',
            'native_float32_inference_verified': False, 'stored_budget_enforced': False,
        }
        if any(isinstance(value, float) and not math.isfinite(value) for value in diagnostics.values()):
            raise ValueError('physical update exceeds the finite numerical profile')
        for value in (anew, wnew, b0):
            if not np.isfinite(value).all():
                raise ValueError('stored parameters must be finite')
            value.flags.writeable = False
        return GeluPhysicalUpdate(anew, wnew, b0, _array(actual_a, 'delta A', 2),
            _array(actual_h, 'delta head', 1), _array(actual_w, 'delta W4', 2), diagnostics)


def build_gelu_scorer(h1, z4, h3, b, a, head, *, bias=0., consistency_atol=1e-12, consistency_rtol=1e-12):
    """Build a fixed-B prototype; z4 includes the full baseline B@A contribution.

    The editable channels are the first B.shape[0] channels of H3. B must have
    numerically full column rank. A and head are baseline physical parameters.
    Defaults target a self-consistent float64 reference, not captured float32
    activations. Accepting a nonzero consistency residual creates an anchored
    surrogate and is recorded. No encoder or upstream training is performed.
    """
    h1, z4, h3, b, a = [_array(value, name, 2) for value, name in
                         [(h1, 'H1'), (z4, 'z4'), (h3, 'H3'), (b, 'B'), (a, 'A')]]
    head = _array(head, 'head', 1)
    n, din = h1.shape
    m, rank = b.shape
    if (len(h3) != n or z4.shape != (n, m) or a.shape != (rank, din)
            or head.shape != (h3.shape[1],) or m > h3.shape[1] or rank > m):
        raise ValueError('GELU scorer dimensions disagree')
    bias = float(bias)
    atol, rtol = float(consistency_atol), float(consistency_rtol)
    if not math.isfinite(bias) or not all(math.isfinite(x) and x >= 0 for x in [atol, rtol]):
        raise ValueError('bias and consistency tolerances must be finite and tolerances nonnegative')
    expected = gelu_exact(z4)
    error = float(np.max(np.abs(h3[:, :m] - expected)))
    if not np.allclose(h3[:, :m], expected, atol=atol, rtol=rtol):
        raise ValueError('H3 editable channels are inconsistent with exact GELU(z4)')
    singular = np.linalg.svd(b, compute_uv=False)
    if singular[-1] <= singular[0] * (max(b.shape) * np.finfo(np.float64).eps):
        raise ValueError('fixed B must have numerically full column rank')
    qb, rb = np.linalg.qr(b, mode='reduced')
    v = np.linalg.qr(h1.T, mode='reduced')[0]
    vh = np.linalg.qr(np.column_stack((h3.T, np.eye(h3.shape[1], m))), mode='reduced')[0]
    diagnostics = {'observations': n, 'input_features': din, 'head_features': h3.shape[1],
        'editable_channels': m, 'fixed_b_columns': rank, 'body_basis_columns': v.shape[1],
        'head_basis_columns': vh.shape[1], 'basis_is_minimal_rank_basis': False,
        'spectral_directions_deliberately_truncated': False, 'b_condition': float(singular[0] / singular[-1]),
        'baseline_gelu_max_abs_error': error,
        'baseline_gelu_bitwise_equal': bool(np.array_equal(h3[:, :m].view(np.uint64), expected.view(np.uint64))),
        'anchored_surrogate_if_nonzero_consistency_error': error != 0.,
        'consistency_atol': atol, 'consistency_rtol': rtol, 'raw_outputs_require_external_group_centering': True,
        'convexity_or_global_optimality_claimed': False, 'native_float32_inference_verified': False,
        'population_quality_evaluated': False}
    return GeluScorer(h1, z4, h3, b, a, head, bias,
        _array(qb, 'Qb', 2), _array(rb, 'Rb', 2), _array(v, 'V', 2), _array(vh, 'Vh', 2),
        _array(h1 @ v, 'projected H1', 2), diagnostics)
