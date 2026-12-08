"""Compile a finite birth-death generator from two discounted hitting fields.

This is a BP-free inverse of a declared finite operator, not an algorithm that
obtains risk targets from raw modalities. Positive rates, conditioning and a
new forward solve are checked before returning an immutable candidate.
"""

from dataclasses import dataclass
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np


class CompileRefused(ValueError):
    """The supplied fields are invalid, unresolved, or inadmissible."""


def _vector(value, name):
    array = np.array(value, dtype=np.float64, copy=True)
    if array.ndim != 1 or not len(array) or not np.isfinite(array).all():
        raise ValueError(f"{name} must be a nonempty finite vector")
    return array


@dataclass(frozen=True)
class BirthDeath:
    """Finite chain with a lower exit and an absorbing or reflecting upper end.

    A reflecting model retains an unreachable upper sentinel for array layout;
    its last active site is the reflecting cap, with right[-1] exactly zero.
    Rates use continuous physical time, not an implicit-Euler event clock.
    """

    left: np.ndarray
    right: np.ndarray
    topology: str = "absorbing_both"

    def __post_init__(self):
        left, right = _vector(self.left, "left"), _vector(self.right, "right")
        if self.topology not in ("absorbing_both", "reflecting_upper"):
            raise ValueError("unsupported boundary topology")
        if left.shape != right.shape or np.any(left <= 0):
            raise ValueError("matching rates and strictly positive left rates required")
        if self.topology == "reflecting_upper":
            if right[-1] != 0 or np.any(right[:-1] <= 0):
                raise ValueError("reflecting cap requires exactly zero final right rate only")
        elif np.any(right <= 0):
            raise ValueError("absorbing topology requires strictly positive right rates")
        with np.errstate(over="raise", invalid="raise"):
            try:
                if not np.isfinite(left + right).all():
                    raise ValueError("exit rate is not representable")
            except FloatingPointError as error:
                raise ValueError("exit rate is not representable") from error
        left.setflags(write=False)
        right.setflags(write=False)
        object.__setattr__(self, "left", left)
        object.__setattr__(self, "right", right)

    @property
    def size(self):
        return len(self.left)

    def generator(self):
        n = self.size
        q = np.zeros((n + 2, n + 2))
        i = np.arange(1, n + 1)
        q[i, i - 1] = self.left
        q[i, i + 1] = self.right
        q[i, i] = -(self.left + self.right)
        return q

    def centered_coefficients(self, spacing):
        """Exact coefficients of this centered finite-difference stencil only."""
        if self.topology == "reflecting_upper":
            raise CompileRefused("clipped reflecting-cap rates do not identify centered coefficients")
        if not np.isfinite(spacing) or spacing <= 0:
            raise ValueError("positive finite spacing required")
        drift = spacing * (self.right - self.left)
        diffusion = 0.5 * spacing * spacing * (self.left + self.right)
        if not np.isfinite(drift).all() or not np.isfinite(diffusion).all():
            raise CompileRefused("unrepresentable centered coefficients")
        return drift, diffusion


@dataclass(frozen=True)
class SGCoordinates:
    """SG stencil coordinates; membership is narrower than full HCSN identity."""

    drift: np.ndarray
    diffusion: np.ndarray
    shared_diffusion_compatible: bool
    maximum_relative_diffusion_spread: float
    lowering_scope: str


def _bernoulli(x):
    """Stable B(x)=x/(exp(x)-1), including its continuous value at zero."""
    x = np.asarray(x, dtype=np.float64)
    if not np.isfinite(x).all():
        raise CompileRefused("finite Peclet numbers required")
    output = np.empty_like(x)
    small = np.abs(x) < 1e-5
    positive = (~small) & (x > 0)
    negative = (~small) & (~positive)
    z = x[small]
    output[small] = 1-z/2+z*z/12-z**4/720+z**6/30240
    output[positive] = x[positive]*np.exp(-x[positive])/(-np.expm1(-x[positive]))
    output[negative] = x[negative]/np.expm1(x[negative])
    return output


def _inverse_bernoulli(target):
    """Unique real inverse of decreasing B, by bounded scalar bisection.

    This avoids the extraneous zero root introduced by the Lambert-W form
    away from target=1. It is a root solve, not a closed-form training claim.
    """
    if not np.isfinite(target) or target <= 0:
        raise CompileRefused("positive finite scaled cap rate required")
    if target == 1:
        return 0.
    lo, hi = (-target, 0.) if target > 1 else (0., max(1., -float(np.log(target))))
    if target < 1:
        while float(_bernoulli(hi)) > target:
            hi *= 2
    for _ in range(96):
        mid = lo/2+hi/2
        if mid == lo or mid == hi:
            break
        if float(_bernoulli(mid)) > target:
            lo = mid
        else:
            hi = mid
    return lo/2+hi/2


def recover_sg(model, spacing, *, shared_diffusion=None, rtol=1e-8, atol=1e-12):
    """Invert positive Scharfetter-Gummel rates and optionally enforce fixed D.

    Passing an explicit shared_diffusion enforces that particular parameter
    family. Without it, the output remains an extended generator candidate.
    The configured spatial drift family and reset law need separate checks.
    """
    if (not np.isfinite(spacing) or spacing <= 0 or not np.isfinite(rtol)
            or not np.isfinite(atol) or rtol < 0 or atol < 0
            or (shared_diffusion is not None
                and (not np.isfinite(shared_diffusion) or shared_diffusion <= 0))):
        raise ValueError("invalid SG spacing, tolerance or shared diffusion")
    reflecting = model.topology == "reflecting_upper"
    if reflecting and shared_diffusion is None:
        raise CompileRefused("reflecting cap needs declared shared diffusion to identify its drift")
    # The zero clipped rate at a reflecting cap is not an SG rate pair.
    paired = slice(None, -1) if reflecting else slice(None)
    up, down = model.right[paired], model.left[paired]
    difference = up-down
    logarithm = np.empty_like(up)
    equal = up == down
    close = (~equal) & (np.abs(difference) <= .5*np.minimum(up, down))
    logarithm[close] = np.log1p(difference[close]/down[close])
    logarithm[~close] = np.log(up[~close])-np.log(down[~close])
    diffusion, drift = np.empty(model.size), np.empty(model.size)
    paired_diffusion = np.empty_like(up)
    paired_diffusion[equal] = spacing*(spacing*up[equal])
    paired_diffusion[~equal] = spacing*(spacing*(difference[~equal]/logarithm[~equal]))
    diffusion[paired], drift[paired] = paired_diffusion, spacing*difference
    if reflecting:
        diffusion[-1] = shared_diffusion
        scaled_rate = (model.left[-1]*spacing)*(spacing/shared_diffusion)
        peclet = _inverse_bernoulli(scaled_rate)
        drift[-1] = peclet*(shared_diffusion/spacing)
    if (not np.isfinite(diffusion).all() or np.any(diffusion <= 0)
            or not np.isfinite(drift).all()):
        raise CompileRefused("SG coordinates are not representable")
    # A direct mean can overflow although every D_i is finite; inf<=inf would
    # then falsely admit a nonshared diffusion family.
    scale = float(np.max(diffusion))
    representative = scale*float(np.mean(diffusion/scale))
    if not np.isfinite(representative) or representative <= 0:
        raise CompileRefused("SG representative diffusion is not representable")
    spread = float(np.max(np.abs(diffusion/representative-1)))
    compatible = bool(np.all(np.abs(diffusion-representative) <= atol+rtol*representative))
    scope = "extended_generator; spatial diffusion permitted"
    if shared_diffusion is not None:
        if np.any(np.abs(diffusion-shared_diffusion) > atol+rtol*shared_diffusion):
            raise CompileRefused("generator lies outside the declared shared-diffusion SG family")
        scope = "declared fixed-diffusion SG stencil only; drift family and reset not verified"
    drift.setflags(write=False)
    diffusion.setflags(write=False)
    return SGCoordinates(drift, diffusion, compatible, spread, scope)


def sg_generator(drift, diffusion, spacing, *, topology="absorbing_both"):
    """Forward SG stencil for roundtrip validation, with stable Bernoulli B."""
    drift, diffusion = np.broadcast_arrays(np.asarray(drift, dtype=np.float64),
                                          np.asarray(diffusion, dtype=np.float64))
    if (drift.ndim != 1 or not len(drift) or not np.isfinite(drift).all()
            or not np.isfinite(diffusion).all() or np.any(diffusion <= 0)
            or not np.isfinite(spacing) or spacing <= 0):
        raise ValueError("finite drift, positive diffusion and spacing required")
    peclet = drift*spacing/diffusion
    down = diffusion/spacing**2*_bernoulli(peclet)
    up = diffusion/spacing**2*_bernoulli(-peclet)
    if topology == "reflecting_upper":
        up[-1] = 0.
    return BirthDeath(down, up, topology)


@dataclass(frozen=True)
class ConditionalControl:
    """A fixed-context candidate in a declared immutable force/control family."""

    control: float
    controls_per_state: np.ndarray
    maximum_control_spread: float
    maximum_drift_residual: float
    geometry_sha256: str
    lowering_scope: str


def lower_to_shared_control(model, spacing, *, diffusion, force, reference, top,
                            control_bounds=(-30., 30.), drift_tolerance=1e-9):
    """Check an existing force field and a single conditional scalar control.

    The caller supplies the original force; this function never fits or changes
    that force to accommodate the rates. Passing checks certifies this declared
    conditional family only, not the provenance of its geometry, a cross-input
    weight realization, the actual stored checkpoint, or recurrent retention.
    """
    force = _vector(force, "fixed force")
    bounds = np.asarray(control_bounds, dtype=np.float64)
    if (len(force) != model.size or not np.isfinite(reference)
            or not np.isfinite(top) or top <= 0 or bounds.shape != (2,)
            or not np.isfinite(bounds).all() or bounds[0] >= bounds[1]
            or not np.isfinite(drift_tolerance) or drift_tolerance < 0):
        raise ValueError("invalid declared geometry, control bounds or drift tolerance")
    if model.topology != "reflecting_upper":
        raise CompileRefused("declared physical-control family requires a reflecting upper cap")
    coordinates = recover_sg(model, spacing, shared_diffusion=diffusion)
    implied = (reference-force-coordinates.drift)*(top/diffusion)
    if not np.isfinite(implied).all():
        raise CompileRefused("conditional controls are not representable")
    # This minimax center is an auditable conditional scalar, not a fitted
    # modification of the source force or a free per-state drive.
    control = float(np.min(implied)/2+np.max(implied)/2)
    if not bounds[0] <= control <= bounds[1]:
        raise CompileRefused("conditional control lies outside the declared bounded family")
    residual = float(np.max(np.abs(reference-force-(diffusion/top)*control-coordinates.drift)))
    if not np.isfinite(residual) or residual > drift_tolerance:
        raise CompileRefused("compiled drifts cannot share the declared force and scalar control")
    identity = hashlib.sha256()
    identity.update(json.dumps(dict(spacing=float(spacing), diffusion=float(diffusion),
        reference=float(reference), top=float(top), topology=model.topology,
        control_bounds=[float(v) for v in bounds]), sort_keys=True).encode())
    identity.update(force.shape.__repr__().encode()+force.dtype.str.encode()+force.tobytes())
    implied.setflags(write=False)
    return ConditionalControl(control, implied, float(np.max(np.abs(implied-control))),
        residual, identity.hexdigest(),
        "declared force and scalar drive at one fixed context only; cross-input weights, storage and recurrent retention unverified")


@dataclass(frozen=True)
class RiskProbe:
    """f_i = E_i[exp(-discount*tau) * boundary_payoff(X_tau)]."""

    discount: float
    boundary: tuple
    values: np.ndarray
    topology: str = "absorbing_both"

    def __post_init__(self):
        field = _vector(self.values, "risk field")
        boundary = np.array(self.boundary, dtype=np.float64)
        if (not np.isfinite(self.discount) or self.discount < 0
                or boundary.shape != (2,) or not np.isfinite(boundary).all()
                or np.any(boundary < 0) or np.any(boundary > 1)
                or len(field) < 3 or np.any(field < 0) or np.any(field > 1)):
            raise ValueError("nonnegative discount and probability-valued field required")
        if not np.array_equal(field[[0, -1]], boundary):
            raise ValueError("field endpoints must equal the declared boundary values")
        if self.topology not in ("absorbing_both", "reflecting_upper"):
            raise ValueError("unsupported boundary topology")
        if self.topology == "reflecting_upper" and boundary[1] != 0:
            raise ValueError("unreachable upper sentinel has canonical payoff zero")
        field.setflags(write=False)
        object.__setattr__(self, "boundary", tuple(float(x) for x in boundary))
        object.__setattr__(self, "values", field)


def hitting_field(model, discount, boundary=(1.0, 0.0)):
    """Solve the complete discounted Dirichlet problem on the fixed mesh."""
    boundary = np.asarray(boundary, dtype=np.float64)
    if (not np.isfinite(discount) or discount < 0 or boundary.shape != (2,)
            or not np.isfinite(boundary).all() or np.any(boundary < 0)
            or np.any(boundary > 1)):
        raise ValueError("invalid discount or boundary payoff")
    n = model.size
    matrix = -model.generator()[1:-1, 1:-1]
    matrix[np.diag_indices(n)] += discount
    source = np.zeros(n)
    source[0] += model.left[0] * boundary[0]
    source[-1] += model.right[-1] * boundary[1]
    try:
        interior = np.linalg.solve(matrix, source)
    except np.linalg.LinAlgError as error:
        raise CompileRefused("forward Dirichlet solve failed") from error
    if (not np.isfinite(interior).all() or np.min(interior) < -1e-12
            or np.max(interior) > 1 + 1e-12):
        raise CompileRefused("forward field is outside its probability domain")
    # This tiny forward-solve clip is disclosed and never applied to input targets.
    values = np.concatenate(([boundary[0]], np.clip(interior, 0, 1), [boundary[1]]))
    return RiskProbe(float(discount), tuple(boundary), values, model.topology)


@dataclass(frozen=True)
class CompiledGenerator:
    model: BirthDeath
    row_condition_numbers: tuple
    row_smallest_singular_values: tuple
    row_inverse_infinity_norms: tuple
    equation_max_abs: float
    forward_field_max_abs: float


def compile_fields(first, second, *, max_condition=1e10,
                   singular_floor=1e-13, minimum_rate=0.0,
                   maximum_rate=None, field_tolerance=1e-9):
    """Recover rates from two declared fields, then independently re-solve.

    The two discounts may be equal (left/right risks) or different (two
    time-sensitive probes). Rejecting a numerical direction does not establish
    mathematical infeasibility. Both zero discounts cannot identify time scale.
    """
    controls = (max_condition, singular_floor, minimum_rate, field_tolerance)
    if (not all(np.isfinite(v) for v in controls) or max_condition < 1
            or singular_floor < 0 or minimum_rate < 0 or field_tolerance < 0
            or (maximum_rate is not None
                and (not np.isfinite(maximum_rate) or maximum_rate <= minimum_rate))):
        raise ValueError("invalid compiler conditioning or rate bounds")
    if first.values.shape != second.values.shape:
        raise ValueError("risk fields must use the same states and boundaries")
    if first.topology != second.topology:
        raise ValueError("risk fields must declare the same boundary topology")
    if first.discount == 0 and second.discount == 0:
        raise CompileRefused("zero-discount fields do not identify the generator time scale")
    n = len(first.values) - 2
    matrices = np.empty((n, 2, 2))
    rhs = np.empty((n, 2))
    for column, probe in enumerate((first, second)):
        matrices[:, column, 0] = probe.values[:-2] - probe.values[1:-1]
        matrices[:, column, 1] = probe.values[2:] - probe.values[1:-1]
        rhs[:, column] = probe.discount * probe.values[1:-1]
    rates = np.empty((n, 2))
    conditions, smallest, inverse_norms = [], [], []
    for i, (matrix, target) in enumerate(zip(matrices, rhs)):
        if first.topology == "reflecting_upper" and i == n-1:
            # One unknown at the known reflecting cap. Use the more resolved
            # probe, and test both cap equations in probability-field units.
            selected = int(np.argmax(np.abs(matrix[:, 0])))
            contrast = abs(float(matrix[selected, 0]))
            if contrast <= singular_floor:
                raise CompileRefused(f"row {i} reflecting cap is unresolved")
            rates[i] = [target[selected]/matrix[selected, 0], 0.]
            if (not np.isfinite(rates[i, 0]) or rates[i, 0] <= minimum_rate
                    or (maximum_rate is not None and rates[i, 0] > maximum_rate)):
                raise CompileRefused(f"row {i} gives inadmissible cap rate")
            for probe in (first, second):
                implied = rates[i, 0]/(rates[i, 0]+probe.discount)*probe.values[-3]
                if abs(implied-probe.values[-2]) > field_tolerance:
                    raise CompileRefused("two probes disagree with the same reflecting-cap rate")
            conditions.append(1.)
            smallest.append(contrast)
            inverse_norms.append(1./contrast)
            continue
        spectrum = np.linalg.svd(matrix, compute_uv=False)
        condition = float(spectrum[0] / spectrum[-1]) if spectrum[-1] else float("inf")
        # Probability fields share an absolute [0,1] reference scale. Do not
        # rescale a vanished contrast by its own tiny floating-point remnant.
        if spectrum[-1] <= singular_floor or condition > max_condition:
            raise CompileRefused(f"row {i} is unresolved at the declared conditioning thresholds")
        try:
            rates[i] = np.linalg.solve(matrix, target)
            inverse = np.linalg.solve(matrix, np.eye(2))
        except np.linalg.LinAlgError as error:
            raise CompileRefused(f"row {i} cannot be solved") from error
        if (not np.isfinite(rates[i]).all() or np.any(rates[i] <= minimum_rate)
                or (maximum_rate is not None and np.any(rates[i] > maximum_rate))):
            raise CompileRefused(f"row {i} gives inadmissible transition rates")
        conditions.append(condition)
        smallest.append(float(spectrum[-1]))
        inverse_norms.append(float(np.linalg.norm(inverse, ord=np.inf)))
    candidate = BirthDeath(rates[:, 0], rates[:, 1], first.topology)
    equation_error = float(np.max(np.abs(np.einsum("nij,nj->ni", matrices, rates) - rhs)))
    forward_error = max(float(np.max(np.abs(
        hitting_field(candidate, probe.discount, probe.boundary).values - probe.values)))
        for probe in (first, second))
    if not np.isfinite(equation_error) or not np.isfinite(forward_error) or forward_error > field_tolerance:
        raise CompileRefused("stored generator fails the full forward risk-field check")
    return CompiledGenerator(candidate, tuple(conditions), tuple(smallest),
                             tuple(inverse_norms), equation_error, forward_error)


def rate_perturbation_bound(compiled, maximum_discount, field_error):
    """Rowwise infinity-norm bound for fields perturbed by at most field_error.

    This is a real-arithmetic perturbation bound, not an interval-arithmetic
    numerical proof. Infinite output means the Neumann-series condition fails.
    """
    if (not np.isfinite(maximum_discount) or maximum_discount < 0
            or not np.isfinite(field_error) or field_error < 0):
        raise ValueError("finite nonnegative discount and error required")
    inv = np.asarray(compiled.row_inverse_infinity_norms)
    rate = np.maximum(compiled.model.left, compiled.model.right)
    eta = 4 * field_error * inv
    bound = np.full_like(inv, np.inf)
    resolved = eta < 1
    bound[resolved] = inv[resolved] * field_error * (
        maximum_discount + 4 * rate[resolved]) / (1 - eta[resolved])
    return bound


def finite_horizon_absorption(model, horizon, tolerance=1e-13):
    """Independent uniformization of the absorbing CTMC for validation only."""
    if not np.isfinite(horizon) or horizon < 0 or not 0 < tolerance < 1:
        raise ValueError("invalid horizon or series tolerance")
    q = model.generator()
    rate = float(np.max(model.left + model.right))
    poisson_mean = rate * horizon
    if poisson_mean > 200:
        raise ValueError("validation series limited to rate*horizon <= 200")
    transition = np.eye(len(q)) + q / rate
    power = np.eye(len(q))
    probability = np.exp(-poisson_mean)
    total = probability * power
    mass = probability
    for k in range(1, 4097):
        power = power @ transition
        probability *= poisson_mean / k
        total += probability * power
        mass += probability
        if k > poisson_mean and 1 - mass <= tolerance:
            return total[1:-1][:, [0, -1]], float(max(0.0, 1 - mass))
    raise CompileRefused("uniformization validation did not converge")


def run_native_geometry_checks():
    """Read the parent's hash-bound native source; never modify its geometry.

    This is a conditional operator replay, not a task-data experiment. Every
    predeclared control is retained, including membership refusals.
    """
    root = Path(__file__).parent / "varpro_pilot"
    manifest = root / "UPSTREAM_SOURCE.json"
    if not manifest.exists():
        return dict(status="not_executed", reason="immutable native source bundle absent")
    identity = json.loads(manifest.read_text())
    hashes = {}
    for name in ("model.py", "geometry.npz"):
        hashes[name] = hashlib.sha256((root/"source"/name).read_bytes()).hexdigest()
        if hashes[name] != identity["source_sha256"][name]:
            raise CompileRefused("native geometry/source hash does not match its upstream manifest")
    spec = importlib.util.spec_from_file_location("immutable_hcsn_generator_source", root/"source/model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    native = module.Network("current_control")
    force, spacing = native.geo["force"].copy(), float(native.geo["dx"])
    diffusion, top, reference = float(module.DIFFUSION), float(module.DIFFUSION/module.BETA), .48
    rows = []
    for control in (-20., -5., 5., 20.):
        up, down, *_ = native.rates(np.array([control]))
        original = BirthDeath(down[0], up[0], "reflecting_upper")
        row = dict(control=control, discounts=[.2, .8])
        try:
            compiled = compile_fields(hitting_field(original, .2), hitting_field(original, .8))
            row.update(compilation_accepted=True,
                relative_rate_error=float(max(np.max(np.abs(compiled.model.left/original.left-1)),
                    np.max(np.abs(compiled.model.right[:-1]/original.right[:-1]-1)))),
                smallest_positive_rate=float(min(np.min(original.left), np.min(original.right[:-1]))),
                max_condition=max(compiled.row_condition_numbers), forward_residual=compiled.forward_field_max_abs,
                heldout_discount_max_abs=float(max(np.max(np.abs(hitting_field(compiled.model, r).values
                    - hitting_field(original, r).values)) for r in (.13, .7, 2.3))))
            # These pairs exclude the clipped cap; diagnostics do not relax the gate.
            inner = recover_sg(BirthDeath(compiled.model.left[:-1], compiled.model.right[:-1]), spacing)
            row["interior_max_relative_diffusion_error"] = float(np.max(np.abs(inner.diffusion/diffusion-1)))
            lowered = lower_to_shared_control(compiled.model, spacing, diffusion=diffusion,
                                               force=force, reference=reference, top=top)
            row.update(membership_accepted=True, recovered_control=lowered.control,
                maximum_drift_residual=lowered.maximum_drift_residual,
                geometry_sha256=lowered.geometry_sha256, lowering_scope=lowered.lowering_scope)
        except CompileRefused as error:
            row.setdefault("compilation_accepted", False)
            row.update(membership_accepted=False, refusal=str(error))
        rows.append(row)
    # A fixed-D spatial edit can satisfy the SG gate but fail the force family.
    drift = reference-force-diffusion/top*5.
    drift[2] += .03
    incompatible = sg_generator(drift, diffusion, spacing, topology="reflecting_upper")
    recover_sg(incompatible, spacing, shared_diffusion=diffusion)
    try:
        lower_to_shared_control(incompatible, spacing, diffusion=diffusion,
                                force=force, reference=reference, top=top)
        counterexample_refused = False
    except CompileRefused:
        counterexample_refused = True
    return dict(status="executed", upstream_commit=identity["upstream_commit"], source_sha256=hashes,
        states=len(force), spacing=spacing, diffusion=diffusion, top=top, reference=reference,
        boundary_topology="reflecting_upper", clock="continuous_generator, frozen conditional drive",
        target_origin="full-state fields from the actual supplied source rates; no task labels",
        rows=rows, fixed_diffusion_spatial_edit_refused_by_fixed_force_gate=counterexample_refused,
        original_force_unchanged=bool(np.array_equal(force, native.geo["force"])),
        scope="conditional source-family replay only; not an edited checkpoint, BP-free task training or recurrent retention")


def run_experiments():
    """Fixed synthetic operator tests; no hyperparameter or target selection."""
    started = time.perf_counter()
    roundtrips = []
    models = []
    for n in (7, 15, 31):
        h = 2.0 / (n + 1)
        x = np.linspace(-1, 1, n + 2)[1:-1]
        for law in ("constant", "spatial", "heterogeneous"):
            drift = np.full(n, 0.15) if law == "constant" else .25 * np.tanh(3*x) + .06*np.cos(5*x)
            sigma = np.full(n, .45) if law != "heterogeneous" else .35 + .08*np.cos(2*x)
            diffusion = .5 * sigma * sigma
            model = BirthDeath(diffusion/h**2-drift/(2*h), diffusion/h**2+drift/(2*h))
            models.append((n, law, model))
            for discount in (.05, .2, 1., 4.):
                probes = (hitting_field(model, discount), hitting_field(model, discount, (0., 1.)))
                compiled = compile_fields(*probes)
                alternate = compile_fields(hitting_field(model, discount), hitting_field(model, 1.7*discount))
                holdout_error = max(np.max(np.abs(
                    hitting_field(compiled.model, held, payoff).values-hitting_field(model, held, payoff).values))
                    for held in (.13, .7, 2.3) for payoff in ((1., 0.), (0., 1.), (.2, .8)))
                finite_error = max(np.max(np.abs(
                    finite_horizon_absorption(compiled.model, timepoint)[0]
                    - finite_horizon_absorption(model, timepoint)[0])) for timepoint in (.03, .2, .8))
                rate_error = max(np.max(np.abs(compiled.model.left/model.left-1)), np.max(np.abs(compiled.model.right/model.right-1)))
                alternate_error = max(np.max(np.abs(alternate.model.left/model.left-1)), np.max(np.abs(alternate.model.right/model.right-1)))
                roundtrips.append(dict(n=n, law=law, discount=discount,
                    relative_rate_error=float(rate_error), two_discount_relative_rate_error=float(alternate_error),
                    heldout_discount_max_abs=float(holdout_error), finite_horizon_max_abs=float(finite_error),
                    max_condition=max(compiled.row_condition_numbers), forward_residual=compiled.forward_field_max_abs))
    _, _, base = models[-1]
    first, second = hitting_field(base, .2), hitting_field(base, .2, (0., 1.))
    base_compiled = compile_fields(first, second)
    rng = np.random.default_rng(812086)
    noise_results = []
    for epsilon in (0., 1e-12, 1e-9, 1e-6, 1e-4):
        bound = rate_perturbation_bound(base_compiled, .2, epsilon)
        row = dict(field_error=epsilon, attempted=24, accepted=0, refused=0,
                   max_relative_rate_error=0., max_heldout_risk_error=0.,
                   max_bound_ratio=0., positivity_robust_rows=int(np.sum(
                       np.minimum(base.left, base.right) > bound)),
                   perturbation_bound_finite_rows=int(np.isfinite(bound).sum()))
        for _ in range(24):
            try:
                probes = []
                for probe in (first, second):
                    values = probe.values.copy()
                    values[1:-1] += rng.uniform(-epsilon, epsilon, base.size)
                    probes.append(RiskProbe(probe.discount, probe.boundary, values))
                candidate = compile_fields(*probes)
            except (CompileRefused, ValueError):
                row["refused"] += 1
                continue
            row["accepted"] += 1
            absolute = np.maximum(np.abs(candidate.model.left-base.left), np.abs(candidate.model.right-base.right))
            relative = max(np.max(np.abs(candidate.model.left/base.left-1)),
                           np.max(np.abs(candidate.model.right/base.right-1)))
            row["max_relative_rate_error"] = max(row["max_relative_rate_error"], float(relative))
            held = max(float(np.max(np.abs(hitting_field(candidate.model, d).values
                    - hitting_field(base, d).values))) for d in (.13, .7, 2.3))
            row["max_heldout_risk_error"] = max(row["max_heldout_risk_error"], held)
            if epsilon:
                finite = np.isfinite(bound)
                row["max_bound_ratio"] = max(row["max_bound_ratio"], float(np.max(absolute[finite]/bound[finite])) if finite.any() else 0.)
        noise_results.append(row)
    zero = hitting_field(base, 0.)
    scaled = BirthDeath(base.left*3, base.right*3)
    scale_invariance = float(np.max(np.abs(zero.values-hitting_field(scaled, 0.).values)))
    discounted_separation = float(np.max(np.abs(first.values-hitting_field(scaled, .2).values)))
    sg_checks = []
    reflecting_checks = []
    for n in (7, 15, 31):
        h = 2./(n+1)
        x = np.linspace(-1., 1., n+2)[1:-1]
        drift = .45*np.tanh(3*x)+.12*np.cos(5*x)
        for family in ("shared_diffusion", "spatial_diffusion"):
            diffusion = np.full(n, .08) if family == "shared_diffusion" else .08+.02*np.cos(2*x)
            sg = sg_generator(drift, diffusion, h)
            edited = compile_fields(hitting_field(sg, .2), hitting_field(sg, .2, (0., 1.)))
            recovered = recover_sg(edited.model, h)
            try:
                recover_sg(edited.model, h, shared_diffusion=.08)
                shared_admitted = True
            except CompileRefused:
                shared_admitted = False
            sg_checks.append(dict(n=n, family=family,
                drift_max_abs=float(np.max(np.abs(recovered.drift-drift))),
                diffusion_max_abs=float(np.max(np.abs(recovered.diffusion-diffusion))),
                shared_diffusion_compatible=recovered.shared_diffusion_compatible,
                declared_shared_diffusion_admitted=shared_admitted,
                lowering_scope=recovered.lowering_scope))
            reflective = sg_generator(drift, diffusion, h, topology="reflecting_upper")
            for discount in (.05, .2, 1., 4.):
                compiled = compile_fields(hitting_field(reflective, discount),
                                          hitting_field(reflective, 1.7*discount))
                rate_error = max(np.max(np.abs(compiled.model.left/reflective.left-1)),
                                 np.max(np.abs(compiled.model.right[:-1]/reflective.right[:-1]-1)))
                held_error = max(np.max(np.abs(hitting_field(compiled.model, r).values
                                    - hitting_field(reflective, r).values)) for r in (.13, .7, 2.3))
                finite_error = max(np.max(np.abs(finite_horizon_absorption(compiled.model, t)[0]
                                      - finite_horizon_absorption(reflective, t)[0])) for t in (.03, .2, .8))
                try:
                    recovered = recover_sg(compiled.model, h, shared_diffusion=.08)
                    shared_admitted = True
                    drift_error = float(np.max(np.abs(recovered.drift-drift)))
                except CompileRefused:
                    shared_admitted, drift_error = False, None
                reflecting_checks.append(dict(n=n, family=family, discount=discount,
                    topology=compiled.model.topology, right_cap_rate=float(compiled.model.right[-1]),
                    relative_rate_error=float(rate_error), heldout_discount_max_abs=float(held_error),
                    finite_horizon_max_abs=float(finite_error), max_condition=max(compiled.row_condition_numbers),
                    declared_shared_diffusion_admitted=shared_admitted,
                    declared_fixed_diffusion_drift_max_abs=drift_error,
                    forward_residual=compiled.forward_field_max_abs))
    return dict(schema="hcsn-generator-risk-compiler-v2", training="no BP; local linear inverse from supplied full-state fields; cap SG lowering uses scalar bisection",
        risk_target_source="synthetic known generators; target acquisition is not free or solved",
        clock="continuous-time generator; implicit-Euler event-clock targets require separate conversion",
        complexity="local compilation O(n); current independent dense forward validation O(n^3)",
        roundtrip_count=len(roundtrips), roundtrips=roundtrips, noise=noise_results,
        sg_membership_checks=sg_checks,
        reflecting_upper_roundtrip_count=len(reflecting_checks), reflecting_upper_roundtrips=reflecting_checks,
        native_geometry_checks=run_native_geometry_checks(),
        membership_scope="finite SG stencil only; original finite force/input family, FP32 storage and post-hit reset are not certified",
        retained_pre_execution_failure={
            "stage": "synthetic grid construction before full experiment",
            "original_spatial_drift": ".45*tanh(3*x)+.12*cos(5*x)",
            "reason": "coarse centered stencil produced a negative rate; BirthDeath refused it",
            "repair": "spatial drift coefficients fixed to .25 and .06 for all grids before rerun",
            "meaning": "a positive diffusion alone does not guarantee nonnegative centered-stencil rates"},
        zero_discount_scale_invariance_max_abs=scale_invariance,
        positive_discount_scale_separation_max_abs=discounted_separation,
        wall_seconds=time.perf_counter()-started)


if __name__ == "__main__":
    report = run_experiments()
    report["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["artifact_sha256"] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                  for name in ("generator_compiler.py", "test_generator_compiler.py", "GENERATOR_COMPILER.md")}
    target = Path(__file__).with_name("results.json")
    target.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"result": str(target), "roundtrips": report["roundtrip_count"],
                      "wall_seconds": report["wall_seconds"]}))
