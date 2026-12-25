"""Fit joint-return exponential moments on observable HCSNQ001 law states.

This is a continuation critic, not an alternative neuron or an oracle policy.
The frozen inference API accepts no target labels, images or reward values.
"""

import math
import numpy as np

from moment_profile import MomentProfile
from visible_state import Decision, FEATURE_SIZE, finite_array, integer


class VisibleMomentCritic:
    """Ridge fit on law state and readout memory; one moment head per action.

    Clipping respects the physical target interval; it does not certify error.
    Evaluate any policy on actual returns, never on its own predicted values.
    """

    def __init__(self, profile, maximum_steps, budget_cap, action_names,
                 center, scale, coefficients, target_policy_id):
        self.profile = profile
        self.maximum_steps = integer(maximum_steps, "maximum_steps", 1)
        self.budget_cap = integer(budget_cap, "budget_cap", 1)
        self.action_names = tuple(action_names)
        if not self.action_names or len(set(self.action_names)) != len(self.action_names):
            raise ValueError("action names must be nonempty and distinct")
        self.center = finite_array(center, (FEATURE_SIZE,), "feature center")
        self.scale = finite_array(scale, (FEATURE_SIZE,), "feature scale")
        self.coefficients = finite_array(coefficients,
                                          (FEATURE_SIZE + 1, len(action_names)),
                                          "coefficients")
        if np.any(self.scale <= 0) or not target_policy_id:
            raise ValueError("invalid scaling or missing frozen continuation policy identity")
        self.target_policy_id = str(target_policy_id)

    @classmethod
    def fit(cls, states, offline_targets, profile, maximum_steps, budget_cap,
            action_names, target_policy_id, ridge=1.0):
        """The training entry point alone receives reward-derived targets.

        targets[n,a] = E[exp(-eta*(FULL net return-low)) | example n, action a,
        fixed visible continuation policy]. Sampled exponential returns also
        work. Label-wise optimal future choices are not valid continuations.
        Missing actions require stage-specific fits; no target is invented.
        """
        if not states or not math.isfinite(ridge) or ridge <= 0:
            raise ValueError("need training states and positive fixed ridge")
        features = np.stack([s.features(maximum_steps, budget_cap) for s in states])
        targets = np.asarray(offline_targets, dtype=np.float64)
        if targets.shape != (len(states), len(action_names)):
            raise ValueError("target shape differs from training states/actions")
        profile.values(targets)
        center = features.mean(axis=0)
        scale = np.maximum(features.std(axis=0), 1e-6)
        design = (features - center) / scale
        # An unpenalized intercept and the smaller primal/dual ridge system.
        target_mean = targets.mean(axis=0)
        centered = targets - target_mean
        if len(states) < FEATURE_SIZE:
            gram = design @ design.T + ridge * np.eye(len(states))
            weights = design.T @ np.linalg.solve(gram, centered)
        else:
            gram = design.T @ design + ridge * np.eye(FEATURE_SIZE)
            weights = np.linalg.solve(gram, design.T @ centered)
        coefficients = np.concatenate((target_mean[None, :], weights), axis=0)
        return cls(profile, maximum_steps, budget_cap, action_names, center, scale,
                   coefficients, target_policy_id)

    def predict(self, states):
        if not states:
            raise ValueError("no visible states")
        features = np.stack([s.features(self.maximum_steps, self.budget_cap) for s in states])
        design = np.column_stack((np.ones(len(states)), (features - self.center) / self.scale))
        raw = design @ self.coefficients
        if not np.all(np.isfinite(raw)):
            raise ValueError("nonfinite critic prediction")
        moments = np.clip(raw, self.profile.floor, 1.0)
        return moments, self.profile.values(moments)

    def choose(self, state, costs, controller_units):
        """Visible state, frozen costs and frozen weights only.

        Values already include ALL path fees in offline targets; don't subtract
        the current fee twice. The ledger charges this actual invocation once.
        Exact ties use the first action in the frozen order.
        """
        controller_units = integer(controller_units, "controller_units")
        if tuple(c.name for c in costs) != self.action_names:
            raise ValueError("action order differs from trained critic")
        allowed = np.array([controller_units + c.spend + c.reserve_after
                            <= state.remaining_budget for c in costs])
        if not np.any(allowed):
            raise ValueError("no legal action after controller charge and reserve")
        moments, values = self.predict([state])
        index = int(np.argmin(np.where(allowed, moments[0], np.inf)))
        charged = controller_units + costs[index].spend
        return Decision(index, self.action_names[index], float(values[0, index]),
                        float(moments[0, index]), charged,
                        state.remaining_budget - charged)


def frozen_continuation_targets(stop_moments, child_moments, child_decisions):
    """Offline parent targets using ALREADY FROZEN visible child decisions.

    Obtain decisions from child_critic.choose(visible), not argmin of the
    child_moments: those rows can depend on unknown-at-inference targets.
    Two columns are returned: Emit, Continue-to-the-frozen-child-policy.
    """
    stop = np.asarray(stop_moments, dtype=np.float64)
    child = np.asarray(child_moments, dtype=np.float64)
    indices = np.asarray(child_decisions)
    if (stop.ndim != 1 or child.ndim != 2 or child.shape[0] != len(stop)
            or indices.shape != stop.shape or indices.dtype.kind not in "iu"
            or np.any(indices < 0) or np.any(indices >= child.shape[1])
            or not np.all(np.isfinite(stop)) or not np.all(np.isfinite(child))
            or np.any(stop <= 0) or np.any(stop > 1)
            or np.any(child <= 0) or np.any(child > 1)):
        raise ValueError("invalid fixed-policy continuation target arrays")
    return np.column_stack((stop, child[np.arange(len(stop)), indices]))
