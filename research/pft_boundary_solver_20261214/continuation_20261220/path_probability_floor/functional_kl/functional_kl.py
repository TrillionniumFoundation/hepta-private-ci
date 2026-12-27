"""Exact frozen-vocabulary forward KL for a fixed-feature writable head.

This is a numerical building block, not a model trainer or a release gate.
Values are ordinary F64; no nonnegativity clipping or probability relaxation.
"""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_triangular
from scipy.special import logsumexp


def matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "fiu":
        raise ValueError(name + ": real matrix required")
    out = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(out).all():
        raise ValueError(name + ": finite values required")
    return out


@dataclass(frozen=True)
class CalibrationKL:
    features: np.ndarray
    writable: np.ndarray
    active_baseline: np.ndarray
    frozen_logmass: np.ndarray
    parent_active_probabilities: np.ndarray
    parent_log_partition: np.ndarray

    def evaluate(self, update, direction=None):
        u = matrix(update, "update")
        shape = (self.features.shape[1], len(self.writable))
        if u.shape != shape:
            raise ValueError("update dimensions differ")
        v = None if direction is None else matrix(direction, "direction")
        if v is not None and v.shape != shape:
            raise ValueError("direction dimensions differ")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            delta = self.features @ u
            active = self.active_baseline + delta
            log_partition = logsumexp(np.column_stack((active, self.frozen_logmass)), axis=1)
            probabilities = np.exp(active - log_partition[:, None])
            per_row = (log_partition - self.parent_log_partition
                       - np.sum(self.parent_active_probabilities * delta, axis=1))
            mean = float(np.mean(per_row))
            gradient = self.features.T @ (probabilities-self.parent_active_probabilities) / len(active)
            hvp = None
            if v is not None:
                tangent = self.features @ v
                covariance_product = probabilities * tangent
                covariance_product -= probabilities * np.sum(covariance_product, axis=1)[:, None]
                hvp = self.features.T @ covariance_product / len(active)
        if (not np.isfinite(mean) or not np.isfinite(gradient).all()
                or not np.isfinite(per_row).all() or (hvp is not None and not np.isfinite(hvp).all())):
            raise FloatingPointError("nonfinite functional KL evaluation")
        return {"mean_kl":mean,"per_row_kl":per_row,"gradient":gradient,"hessian_vector":hvp,
                "active_probabilities":probabilities,
                "minimum_unclipped_row_kl":float(np.min(per_row))}


def prepare_calibration(features, parent_logits, writable):
    r, z = matrix(features, "features"), matrix(parent_logits, "parent_logits")
    if not all(r.shape) or len(r)!=len(z) or z.shape[1]<2:
        raise ValueError("nonempty compatible rows and vocabulary required")
    raw = np.asarray(writable)
    if raw.ndim!=1 or raw.dtype.kind not in "iu":
        raise ValueError("integer writable vector required")
    s = raw.astype(np.int64)
    if (not 0<len(s)<z.shape[1] or len(np.unique(s))!=len(s)
            or np.any(s<0) or np.any(s>=z.shape[1])):
        raise ValueError("proper unique writable subset required")
    mask = np.ones(z.shape[1], dtype=bool)
    mask[s] = False
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        shifted = z-np.max(z,axis=1)[:,None]
        active = shifted[:,s]
        frozen = logsumexp(shifted[:,mask],axis=1)
        parent_partition = logsumexp(np.column_stack((active,frozen)),axis=1)
        parent_active = np.exp(active-parent_partition[:,None])
    for a in (r,s,active,frozen,parent_partition,parent_active):
        if not np.isfinite(a).all():
            raise ValueError("parent logit differences unrepresentable in F64")
        a.flags.writeable = False
    return CalibrationKL(r,s,active,frozen,parent_active,parent_partition)


def rank(singular, shape, rtol, name):
    scale = float(singular[0]) if len(singular) else 0.
    zero = 64*np.finfo(float).eps*max(shape)*scale
    cutoff = max(rtol*scale,4*zero)
    if np.any((singular>zero)&(singular<=cutoff)):
        raise ValueError(name+": ambiguous numerical rank")
    return int(np.count_nonzero(singular>cutoff))


def joint_feature_lift(target_features, calibration_features, protection=None, metric=None, *, rank_rtol=1e-12):
    """Q-orthonormal lift for the JOINT target and calibration row space."""
    h, r = matrix(target_features,"target_features"),matrix(calibration_features,"calibration_features")
    if not all(h.shape) or not all(r.shape) or h.shape[1]!=r.shape[1]:
        raise ValueError("nonempty target/calibration matrices with shared width required")
    if not np.isfinite(rank_rtol) or not 0<rank_rtol<1:
        raise ValueError("rank tolerance must lie strictly between zero and one")
    d = h.shape[1]
    p = np.empty((0,d)) if protection is None else matrix(protection,"protection")
    q = np.eye(d) if metric is None else matrix(metric,"metric")
    if p.shape[1]!=d or q.shape!=(d,d):
        raise ValueError("protection or metric dimensions differ")
    if np.max(np.abs(q-q.T))>1e-12*max(1.,float(np.max(np.abs(q)))):
        raise ValueError("symmetric metric required")
    q = .5*q+.5*q.T
    chol = np.linalg.cholesky(q)
    stacked = np.vstack((h,r))
    white = solve_triangular(chol,stacked.T,lower=True).T
    white_p = solve_triangular(chol,p.T,lower=True).T
    if len(p):
        _, sp, vp = np.linalg.svd(white_p,full_matrices=True)
        pr = rank(sp,white_p.shape,rank_rtol,"protection")
        null = vp[pr:].T
    else:
        pr, null = 0,np.eye(d)
    protected = white@null
    if protected.shape[1]:
        _, sj, vj = np.linalg.svd(protected,full_matrices=False)
        jr = rank(sj,protected.shape,rank_rtol,"joint rowspace")
        row = vj[:jr].T
    else:
        jr,row = 0,np.empty((0,0))
    lift = solve_triangular(chol.T,null@row,lower=False)
    errors = {"metric_orthonormality":float(np.linalg.norm(lift.T@q@lift-np.eye(jr))),
              "protection_lift":float(np.linalg.norm(p@lift)),
              "whitened_protection_null":float(np.linalg.norm(white_p@null)),
              "joint_rowspace_residual":float(np.linalg.norm(protected-(protected@row)@row.T))}
    if (not all(np.isfinite(x) for x in errors.values()) or errors["metric_orthonormality"]>1e-9
            or errors["protection_lift"]>1e-10*max(1.,np.linalg.norm(p))
            or errors["whitened_protection_null"]>1e-10*max(1.,np.linalg.norm(white_p))
            or errors["joint_rowspace_residual"]>1e-10*max(1.,np.linalg.norm(protected))):
        raise ValueError("joint reduction consistency gate failed")
    return lift,{"protection_rank":pr,"joint_rank":jr,"protected_width":null.shape[1],
                 "target_rows":len(h),"calibration_rows":len(r),"errors":errors,
                 "jitter_added":False,"rank_scope":"ordinary F64 numerical rank diagnostics"}
