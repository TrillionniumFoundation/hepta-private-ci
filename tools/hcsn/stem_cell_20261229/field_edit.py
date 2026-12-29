"""CPU shared-base/role fields under cumulative hard constraints.

Minimize ||L.T @ (T-T0)||_F^2 subject to C @ T = D, with H = L @ L.T.
A whitened SVD constructs the minimum-energy update without gradients.
Materialized F64 parameters must pass residual and preservation tolerances.
The fixed ancestor prior makes batch/sequential construction equivalent in
real arithmetic. Supplied fixed features/targets are required; parameter
nullity does not establish task capacity. Transactions are in-process only.
Existing parameter_field.mergeable_readout is a centered-score least-squares
summary; it cannot directly impose this module's hard accumulated constraints.
"""
from dataclasses import dataclass
import hashlib
import math
import threading
import numpy as np
from scipy.linalg import solve_triangular


class ConstraintError(ValueError):
    """Constraints cannot be accepted under the declared numerical contract."""


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or not np.issubdtype(raw.dtype, np.number) or np.iscomplexobj(raw):
        raise ValueError(name + " must be a real matrix")
    result = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(name + " must be finite")
    return result


def _freeze(value):
    value = np.asarray(value, dtype=np.float64, order="C")
    return np.frombuffer(value.tobytes(), dtype=np.float64).reshape(value.shape)


def _positive_int(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 1:
        raise ValueError(name + " must be a positive integer")
    return int(value)


def _nonnegative(value, name):
    if isinstance(value, (bool, np.bool_)) or not np.isscalar(value):
        raise ValueError(name + " must be a finite nonnegative scalar")
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(name + " must be a finite nonnegative scalar") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError(name + " must be a finite nonnegative scalar")
    return value


def _digest(*arrays):
    digest = hashlib.sha256()
    for array in arrays:
        array = np.asarray(array, dtype="<f8", order="C")
        digest.update(str(array.shape).encode("ascii"))
        digest.update(array.tobytes())
    return digest.hexdigest()


def shared_role_design(features, role_ids, role_count):
    """Rows for role weights = base + delta; blocks [base, role_0, ...]."""
    features = _matrix(features, "features")
    roles = np.asarray(role_ids)
    count = _positive_int(role_count, "role_count")
    if min(features.shape) < 1:
        raise ValueError("nonempty features required")
    if roles.ndim != 1 or len(roles) != len(features) or not np.issubdtype(roles.dtype, np.integer):
        raise ValueError("one integer role identity required per row")
    if np.any(roles < 0) or np.any(roles >= count):
        raise ValueError("role identity out of range")
    width = features.shape[1]
    design = np.zeros((len(features), (count + 1) * width), dtype=np.float64)
    design[:, :width] = features
    for row, role in enumerate(roles):
        offset = (int(role) + 1) * width
        design[row, offset:offset + width] = features[row]
    return _freeze(design)


def graph_metric(block_count, feature_dim, edges=(), coupling=1.0):
    """I + coupling * (Laplacian tensor I); edges are (left,right,weight).

    Block zero may represent the base. Repeated edges add. The metric
    penalizes disagreement of parameter increments, not outcome differences.
    """
    blocks = _positive_int(block_count, "block_count")
    width = _positive_int(feature_dim, "feature_dim")
    coupling = _nonnegative(coupling, "coupling")
    laplacian = np.zeros((blocks, blocks), dtype=np.float64)
    for left, right, weight in edges:
        for node in (left, right):
            if isinstance(node, (bool, np.bool_)) or not isinstance(node, (int, np.integer)):
                raise ValueError("graph endpoints must be integers")
            if not 0 <= node < blocks:
                raise ValueError("graph endpoint out of range")
        if left == right:
            raise ValueError("self edges are not accepted")
        weight = _nonnegative(weight, "edge weight")
        with np.errstate(over="ignore", invalid="ignore"):
            laplacian[left, left] += weight
            laplacian[right, right] += weight
            laplacian[left, right] -= weight
            laplacian[right, left] -= weight
    with np.errstate(over="ignore", invalid="ignore"):
        metric = np.eye(blocks * width) + coupling * np.kron(laplacian, np.eye(width))
    if not np.isfinite(metric).all():
        raise ValueError("graph metric is not representable")
    return _freeze(metric)


@dataclass(frozen=True)
class FieldProposal:
    generation: int
    source_digest: str
    weights: np.ndarray
    constraints: np.ndarray
    targets: np.ndarray
    diagnostics: dict
    _owner: object
    _content_digest: str


class HardConstraintField:
    """Versioned fixed-prior field; accepted target rows remain protected."""

    def __init__(self, initial, metric=None, *, atol=1e-10, rtol=1e-10,
                 rcond=1e-12, max_step_energy=None):
        initial = _matrix(initial, "initial")
        if min(initial.shape) < 1:
            raise ValueError("initial must have positive dimensions")
        size = initial.shape[0]
        metric = np.eye(size) if metric is None else _matrix(metric, "metric")
        if metric.shape != (size, size) or not np.array_equal(metric, metric.T):
            raise ValueError("metric must be symmetric with matching dimensions")
        try:
            factor = np.linalg.cholesky(metric)
        except np.linalg.LinAlgError as exc:
            raise ValueError("metric must be positive definite") from exc
        self._atol = _nonnegative(atol, "atol")
        self._rtol = _nonnegative(rtol, "rtol")
        self._rcond = _nonnegative(rcond, "rcond")
        if self.rcond >= 1:
            raise ValueError("rcond must be less than one")
        self._max_step_energy = None if max_step_energy is None else _nonnegative(max_step_energy, "max_step_energy")
        self._prior, self._metric, self._factor = map(_freeze, (initial, metric, factor))
        self._weights = self._prior
        self._constraints = _freeze(np.empty((0, size)))
        self._targets = _freeze(np.empty((0, initial.shape[1])))
        self._generation, self._rank = 0, 0
        self._owner, self._lock = object(), threading.RLock()

    @property
    def atol(self):
        return self._atol

    @property
    def rtol(self):
        return self._rtol

    @property
    def rcond(self):
        return self._rcond

    @property
    def max_step_energy(self):
        return self._max_step_energy

    @property
    def weights(self):
        return self._weights

    @property
    def generation(self):
        return self._generation

    @property
    def constraints(self):
        return self._constraints

    @property
    def targets(self):
        return self._targets

    def _actual_checks(self, weights, design, targets, previous, old_design):
        with np.errstate(over="ignore", invalid="ignore"):
            residual = design @ weights - targets
            budget = self.atol + self.rtol * np.abs(targets)
            old_output = old_design @ previous
            drift = old_design @ weights - old_output
            drift_budget = self.atol + self.rtol * np.abs(old_output)
            step = self._factor.T @ (weights - previous)
            energy = float(np.sum(step * step))
        if not np.isfinite(weights).all() or not np.isfinite(residual).all() or not np.isfinite(budget).all():
            raise ConstraintError("nonfinite candidate or constraint arithmetic")
        if np.any(np.abs(residual) > budget):
            raise ConstraintError("infeasible or numerically unresolved cumulative constraints")
        if not np.isfinite(drift).all() or not np.isfinite(drift_budget).all() or np.any(np.abs(drift) > drift_budget):
            raise ConstraintError("materialized candidate changes protected outputs")
        if not math.isfinite(energy) or (self.max_step_energy is not None and energy > self.max_step_energy):
            raise ConstraintError("materialized update exceeds its metric-energy budget")
        return float(np.max(np.abs(residual))), float(np.max(np.abs(drift), initial=0)), energy

    def propose(self, constraints, targets):
        new_c, new_d = _matrix(constraints, "constraints"), _matrix(targets, "targets")
        if new_c.shape[0] < 1 or new_c.shape[1] != self._prior.shape[0] or new_d.shape != (len(new_c), self._prior.shape[1]):
            raise ValueError("new constraint dimensions do not match the field")
        with self._lock:
            previous, old_c, old_d = self._weights, self._constraints, self._targets
            generation, old_rank = self._generation, self._rank
            source = _digest(previous, old_c, old_d)
        design = np.vstack((old_c, new_c))
        desired = np.vstack((old_d, new_d))
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            whitened = solve_triangular(self._factor, design.T, lower=True).T
            residual = desired - design @ self._prior
        if not np.isfinite(whitened).all() or not np.isfinite(residual).all():
            raise ConstraintError("nonfinite whitened problem")
        u, singular, vh = np.linalg.svd(whitened, full_matrices=False)
        if not np.isfinite(singular).all():
            raise ConstraintError("nonfinite singular spectrum")
        threshold = self.rcond * singular[0] if singular.size else 0.0
        keep = singular > threshold
        rank = int(np.count_nonzero(keep))
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            white_update = vh[keep].T @ ((u[:, keep].T @ residual) / singular[keep, None])
            update = solve_triangular(self._factor.T, white_update, lower=False, check_finite=False)
            candidate = self._prior + update
        error, drift, step_energy = self._actual_checks(candidate, design, desired, previous, old_c)
        with np.errstate(over="ignore", invalid="ignore"):
            actual_white = self._factor.T @ (candidate - self._prior)
            prior_energy = float(np.sum(actual_white * actual_white))
        if not math.isfinite(prior_energy):
            raise ConstraintError("nonfinite actual prior-distance energy")
        diagnostics = dict(constraint_rows=len(design), constraint_rank=rank,
                           added_rank=rank - old_rank, parameter_dimension=design.shape[1],
                           unconstrained_dimensions_per_output=design.shape[1] - rank,
                           largest_singular_value=float(singular[0]),
                           smallest_retained_singular_value=float(singular[keep][-1]) if rank else None,
                           singular_threshold=float(threshold), actual_max_residual=error,
                           actual_protected_drift=drift, step_energy=step_energy,
                           prior_energy=prior_energy, knowledge_source="caller_supplied_constraints",
                           gradients=False, gpu_construction=False)
        frozen = tuple(map(_freeze, (candidate, design, desired)))
        return FieldProposal(generation, source, *frozen, diagnostics, self._owner, _digest(*frozen))

    def accept(self, proposal):
        if not isinstance(proposal, FieldProposal) or proposal._owner is not self._owner:
            raise ConstraintError("proposal belongs to a different field")
        with self._lock:
            if proposal.generation != self._generation or proposal.source_digest != _digest(self._weights, self._constraints, self._targets):
                raise ConstraintError("stale proposal")
            arrays = tuple(_freeze(_matrix(x, name)) for x, name in zip(
                (proposal.weights, proposal.constraints, proposal.targets),
                ("candidate", "constraints", "targets")))
            if proposal._content_digest != _digest(*arrays):
                raise ConstraintError("proposal content changed")
            old_rows = len(self._constraints)
            weights, constraints, targets = arrays
            if not np.array_equal(constraints[:old_rows], self._constraints) or not np.array_equal(targets[:old_rows], self._targets):
                raise ConstraintError("proposal omits existing constraints")
            self._actual_checks(weights, constraints, targets, self._weights, self._constraints)
            # Diagnostics are not trusted for the next solver's retained rank.
            whitened = solve_triangular(self._factor, constraints.T, lower=True).T
            singular = np.linalg.svd(whitened, compute_uv=False)
            rank = int(np.count_nonzero(singular > self.rcond * singular[0]))
            self._weights, self._constraints, self._targets = arrays
            self._rank = rank
            self._generation += 1
            return self._weights

    def edit(self, constraints, targets):
        proposal = self.propose(constraints, targets)
        self.accept(proposal)
        return proposal
