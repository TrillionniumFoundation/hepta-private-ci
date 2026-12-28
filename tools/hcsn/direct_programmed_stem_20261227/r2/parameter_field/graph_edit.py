"""CPU construction of a bounded, shared-residual parameter-field edit.

This is a block-metric quadratic inverse problem with explicitly supplied
coefficients. It uses neither model gradients nor an inferred semantic target.
"""
from dataclasses import dataclass
import hashlib
import json
import numpy as np


def identity(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def matrix(value, name):
    raw = np.asarray(value)
    if raw.dtype.kind not in "fiu" or raw.ndim != 2 or not 0 < raw.size <= 16384:
        raise ValueError(name + " requires a bounded nonempty numeric matrix")
    if not isinstance(value, np.ndarray) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError(name + " contains booleans")
    a = np.asarray(value, dtype=np.float64)
    if not np.isfinite(a).all() or np.max(np.abs(a)) > 1e8:
        raise ValueError(name + " has invalid coefficients")
    return np.frombuffer(a.tobytes(), dtype=np.float64).reshape(a.shape)


@dataclass(frozen=True)
class Shard:
    owner: str
    coordinates: tuple
    prior: np.ndarray
    boundary: np.ndarray
    metric: np.ndarray
    coordinate_contract: str

    def __post_init__(self):
        if type(self.owner) is not str or not 0 < len(self.owner) <= 128:
            raise ValueError("bounded owner name required")
        if (type(self.coordinate_contract) is not str or len(self.coordinate_contract) != 64
                or any(c not in "0123456789abcdef" for c in self.coordinate_contract)):
            raise ValueError("explicit normalized-coordinate contract identity required")
        if type(self.coordinates) is not tuple or not 0 < len(self.coordinates) <= 128:
            raise ValueError("bounded tuple of coordinate indices required")
        if any(type(i) is not int or not 0 <= i < 256 for i in self.coordinates):
            raise ValueError("invalid coordinate index")
        if len(set(self.coordinates)) != len(self.coordinates):
            raise ValueError("repeated coordinate inside shard")
        for name in ("prior", "boundary", "metric"):
            object.__setattr__(self, name, matrix(getattr(self, name), name))
        d = len(self.coordinates)
        if self.prior.shape != (d, 1) or self.metric.shape != (d, d) or self.boundary.shape[1] != d:
            raise ValueError("inconsistent field shapes")
        if not 0 < self.boundary.shape[0] <= 64 or not np.array_equal(self.metric, self.metric.T):
            raise ValueError("bounded constraints and exactly symmetric metric required")
        np.linalg.cholesky(self.metric)
        if np.linalg.cond(self.metric) > 1e10:
            raise ValueError("metric is too ill-conditioned for this FP64 profile")

    def payload(self):
        return dict(owner=self.owner, coordinates=list(self.coordinates),
                    prior=self.prior.tolist(), boundary=self.boundary.tolist(),
                    metric=self.metric.tolist(), coordinate_contract=self.coordinate_contract)


def graph_metric(diagonal, edges):
    """Positive diagonal plus a within-owner weighted graph Laplacian."""
    d = matrix([diagonal], "diagonal").reshape(-1)
    if d.size > 128 or np.any(d <= 0) or not isinstance(edges, (list, tuple)) or len(edges) > 8192:
        raise ValueError("positive bounded diagonal and edge list required")
    metric = np.diag(d)
    seen = set()
    for edge in edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 3:
            raise ValueError("edge must be (left, right, weight)")
        i, j, weight = edge
        if type(i) is not int or type(j) is not int or not 0 <= i < j < d.size:
            raise ValueError("edge coordinates must be ordered and distinct")
        if (i, j) in seen or type(weight) not in (int, float) or not np.isfinite(weight) or not 0 < weight <= 1e6:
            raise ValueError("edge weight or duplicate edge invalid")
        seen.add((i, j))
        metric[i, i] += weight
        metric[j, j] += weight
        metric[i, j] -= weight
        metric[j, i] -= weight
    return metric


def solve(shards, target, *, trust_radius):
    """Minimize 1/2 sum(delta_c.T M_c delta_c), subject to sum(A_c theta_c)=b.

    The shared dual uses sum(A_c M_c^-1 A_c.T). Independent full-residual
    corrections would generally double-count the requested endpoint change.
    """
    if not isinstance(shards, (tuple, list)) or not 1 <= len(shards) <= 16 or any(not isinstance(s, Shard) for s in shards):
        raise ValueError("one to sixteen explicit shards required")
    if type(trust_radius) not in (int, float) or not np.isfinite(trust_radius) or not 0 < trust_radius <= 1e6:
        raise ValueError("positive bounded trust radius required")
    ordered = sorted(shards, key=lambda s: s.owner)
    owners = [s.owner for s in ordered]
    if len(set(owners)) != len(owners):
        raise ValueError("each owner must occur exactly once")
    coordinates = [i for s in ordered for i in s.coordinates]
    if sorted(coordinates) != list(range(len(coordinates))) or len(coordinates) > 256:
        raise ValueError("coordinates must be covered exactly once without gaps")
    if len({s.coordinate_contract for s in ordered}) != 1:
        raise ValueError("coordinate contracts differ")
    b = matrix(target, "target")
    n = ordered[0].boundary.shape[0]
    if b.shape != (n, 1) or any(s.boundary.shape[0] != n for s in ordered):
        raise ValueError("shared boundary dimensions differ")
    prior_output = sum((s.boundary @ s.prior for s in ordered), start=np.zeros((n, 1)))
    residual = b - prior_output
    responses = [np.linalg.solve(s.metric, s.boundary.T) for s in ordered]
    gram = sum((s.boundary @ response for s, response in zip(ordered, responses)), start=np.zeros((n, n)))
    gram = (gram + gram.T) / 2
    if not np.isfinite(gram).all():
        raise ValueError("nonfinite Schur operator")
    values, vectors = np.linalg.eigh(gram)
    cutoff = np.finfo(float).eps * max(n, len(coordinates)) * max(float(np.max(values)), 1.0)
    if np.min(values) < -cutoff:
        raise ValueError("Schur operator is not positive semidefinite at declared precision")
    keep = values > cutoff
    dual = vectors[:, keep] @ ((vectors[:, keep].T @ residual) / values[keep, None])
    incompatible = float(np.max(np.abs(gram @ dual - residual)))
    limit = 2e-11 + 2e-12 * float(np.max(np.abs(b)))
    report = dict(schema="hepta.hcsn.parameter-field-graph-edit.v1", accepted=False,
                  owners=owners, total_parameters=len(coordinates), boundary_rows=n,
                  boundary_rank=int(keep.sum()), rank_cutoff=cutoff, residual_limit=limit,
                  endpoint_incompatibility=incompatible, construction="explicit CPU quadratic constraints",
                  optimizer_steps=0, model_gradient_evaluations=0,
                  input_identity=identity(dict(shards=[s.payload() for s in ordered], target=b.tolist(),
                                              trust_radius=trust_radius)))
    if incompatible > limit:
        report["reason"] = "incompatible_boundary_constraints"
        return None, report
    deltas = [response @ dual for response in responses]
    metric_norm = float(np.sqrt(max(0.0, sum(float((d.T @ s.metric @ d).item()) for s, d in zip(ordered, deltas)))))
    stationarity = max(float(np.max(np.abs(s.metric @ d - s.boundary.T @ dual))) for s, d in zip(ordered, deltas))
    output = sum((s.boundary @ (s.prior + d) for s, d in zip(ordered, deltas)), start=np.zeros((n, 1)))
    endpoint_error = float(np.max(np.abs(output - b)))
    report.update(metric_norm=metric_norm, stationarity_max_error=stationarity,
                  endpoint_max_error=endpoint_error, dual=dual.reshape(-1).tolist())
    if metric_norm > trust_radius or max(stationarity, endpoint_error) > limit:
        report["reason"] = "trust_radius_or_residual_gate"
        return None, report
    result = np.empty((len(coordinates), 1))
    for s, d in zip(ordered, deltas):
        result[list(s.coordinates)] = s.prior + d
    if not np.isfinite(result).all() or np.max(np.abs(result)) > 1e8:
        report["reason"] = "invalid_result"
        return None, report
    report.update(accepted=True, reason="accepted_with_declared_fp64_tolerance",
                  weight_sha256=hashlib.sha256(result.astype("<f8").tobytes()).hexdigest(),
                  inferred_unseen_semantics=False, network_protocol_implemented=False)
    return np.frombuffer(result.tobytes(), dtype=np.float64).reshape(result.shape), report
