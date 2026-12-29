"""Projected Armijo descent of a fixed, differentiable empirical objective.

Every proposal's merit and parameter identity are retained. An exhausted search is an explicit stop,
not permission to accept the last proposal or silently change the objective.
"""
from dataclasses import dataclass
import hashlib

import numpy as np


@dataclass(frozen=True)
class SearchConfig:
    initial_step: float = 16.
    reduction: float = .5
    armijo: float = .25
    maximum_proposals: int = 24
    parameter_bound: float = 16.

    def validate(self):
        scalars = (self.initial_step, self.reduction, self.armijo, self.parameter_bound)
        if (not all(np.isfinite(x) for x in scalars) or self.initial_step <= 0
                or not 0 < self.reduction < 1 or not 0 < self.armijo < 1
                or self.parameter_bound <= 0 or type(self.maximum_proposals) is not int
                or not 1 <= self.maximum_proposals <= 64):
            raise ValueError("invalid projected-search configuration")


def parameter_digest(parameters):
    digest = hashlib.sha256()
    for name in sorted(parameters):
        value = np.asarray(parameters[name])
        digest.update(name.encode()+b"\0")
        digest.update(str(value.shape).encode()+b"\0")
        digest.update(value.astype("<f8", copy=False).tobytes(order="C"))
    return digest.hexdigest()


def projected_step(parameters, gradients, current_loss, evaluate, *, masks=None,
                   config=SearchConfig()):
    """Return a distinct accepted dictionary or the unchanged starting values.

    masks fix coordinates within the parameter box. The step and merit target
    refer to the original gradient, with no omitted feedback or gradient clip.
    The callable must evaluate the same objective/data/physical reward profile.
    """
    config.validate()
    if not parameters or set(parameters) != set(gradients) or not np.isfinite(current_loss):
        raise ValueError("invalid projected-search inputs")
    current = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parameters.items()}
    gradient = {k: np.array(gradients[k], dtype=np.float64, copy=True) for k in current}
    if any(v.shape != gradient[k].shape or not np.isfinite(v).all()
           or not np.isfinite(gradient[k]).all() or np.any(np.abs(v) > config.parameter_bound)
           for k, v in current.items()):
        raise ValueError("invalid parameter or gradient array")
    if masks is None:
        active = {k: np.ones(v.shape, dtype=bool) for k, v in current.items()}
    else:
        if set(masks) != set(current):
            raise ValueError("trainable-coordinate keys differ")
        active = {k: np.asarray(masks[k]) for k in current}
        if any(v.dtype != bool or v.shape != current[k].shape for k, v in active.items()):
            raise ValueError("invalid trainable-coordinate mask")
    proposals = []
    starting_digest = parameter_digest(current)
    for index in range(config.maximum_proposals):
        step = config.initial_step*config.reduction**index
        candidate = {k: np.where(active[k],
                                np.clip(v-step*gradient[k], -config.parameter_bound, config.parameter_bound),
                                v) for k, v in current.items()}
        if any(not np.isfinite(v).all() for v in candidate.values()):
            raise FloatingPointError("nonfinite projected proposal")
        displacement = {k: candidate[k]-v for k, v in current.items()}
        nonzero_step = any(np.any(v != 0) for v in displacement.values())
        if not nonzero_step:
            return current, {"status": "zero_projected_step", "accepted": False,
                             "before_sha256": starting_digest, "after_sha256": starting_digest,
                             "before_loss": float(current_loss), "after_loss": float(current_loss),
                             "proposals": proposals, "zero_step_size": step,
                             "scope": "zero representable projected step, not a global optimum claim"}
        squared_norm = float(sum(np.sum(v*v) for v in displacement.values()))
        inner = float(sum(np.sum(gradient[k]*v) for k, v in displacement.items()))
        if squared_norm == 0:
            raise FloatingPointError("nonzero projected displacement has underflowed squared norm")
        if not np.isfinite(squared_norm) or not np.isfinite(inner) or inner >= 0:
            raise FloatingPointError("projected direction is not a finite strict descent direction")
        armijo_limit = float(current_loss+config.armijo*inner)
        candidate_loss = float(evaluate(candidate))
        finite = bool(np.isfinite(candidate_loss))
        accepted = bool(finite and candidate_loss <= armijo_limit and candidate_loss < current_loss)
        row = {"proposal": index+1, "step": step,
               "parameter_sha256": parameter_digest(candidate), "gradient_dot_step": inner,
               "squared_step_norm": squared_norm, "projected_gradient_mapping_norm": squared_norm**.5/step,
               "projection_descent_margin": -inner-squared_norm/step,
               "armijo_limit": armijo_limit, "loss": candidate_loss if finite else None,
               "finite": finite, "accepted": accepted}
        proposals.append(row)
        if accepted:
            return candidate, {"status": "accepted", "accepted": True,
                               "before_sha256": starting_digest, "after_sha256": row["parameter_sha256"],
                               "before_loss": float(current_loss), "after_loss": candidate_loss,
                               "proposals": proposals}
    return current, {"status": "search_exhausted", "accepted": False,
                     "before_sha256": starting_digest, "after_sha256": starting_digest,
                     "before_loss": float(current_loss), "after_loss": float(current_loss),
                     "proposals": proposals}
