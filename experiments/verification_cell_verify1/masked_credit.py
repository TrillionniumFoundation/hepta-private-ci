"""Numerical reference for observed-action outcome credit, with missing labels.

This research module accepts source bindings, not permissions. A caller must
independently authenticate the actual execution/outcome association. It never
turns an unexecuted action into a negative label, or a checksum into authority.
"""

import copy
import math
from pathlib import Path
import time

import numpy as np

from .model_protocol import canonical, digest, file_sha


def finite_vector(values, width):
    if type(values) is not list or len(values) != width or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise ValueError("finite observed input with an exact declared width required")
    return np.asarray(values, dtype=np.float64)


class ObservedActionRidge:
    """Independent Gram/RHS per observed output; parent-centered regularization.

    For each action a: min_w sum_{i: executed_i=a}(w^T phi_i-y_i)^2
    + regularization * ||w-parent_a||^2. phi appends a constant bias feature.
    It learns only from the logging policy's observed distribution. No unseen
    action coverage, propensity correction, or general policy value is implied.
    """

    def __init__(self, *, width, actions, feature_profile, parent, regularization):
        if type(width) is not int or not 1 <= width <= 64 or not 1 <= len(actions) <= 16 or len(set(actions)) != len(actions):
            raise ValueError("bounded distinct output semantics and feature width required")
        if any(type(a) is not str or not a for a in actions) or type(feature_profile) is not str or not feature_profile:
            raise ValueError("explicit source and action meanings required")
        if type(regularization) not in (int, float) or not math.isfinite(regularization) or regularization <= 0:
            raise ValueError("positive parent regularization required")
        if len(parent) != len(actions):
            raise ValueError("one parent row per output required")
        self.width, self.actions, self.feature_profile = width, list(actions), feature_profile
        self.regularization = float(regularization)
        self.parent = np.stack([finite_vector(row, width+1) for row in parent])
        self.gram = np.stack([self.regularization*np.eye(width+1) for _ in actions])
        self.rhs = self.regularization*self.parent.copy()
        self.counts, self.sources = [0]*len(actions), []
        self.source_ids = set()
        self.cost = dict(observed_rows=0, observed_output_updates=0, outer_product_scalar_multiplications=0,
            rhs_scalar_multiplications=0, solve_calls=0, solver_scalar_operations=None,
            update_wall_ns=0, update_cpu_ns=0, solve_wall_ns=0, solve_cpu_ns=0)

    def observe(self, row):
        keys = {"schema", "feature_profile", "features", "feature_sha256", "executed_action", "goal_error",
                "decision_sha256", "outcome_sha256", "source_group"}
        if type(row) is not dict or set(row) != keys or row["schema"] != "hepta.observed-action-credit.v1":
            raise ValueError("one actual selected-action outcome required; no dense fabricated targets")
        if row["feature_profile"] != self.feature_profile or row["executed_action"] not in self.actions:
            raise ValueError("source feature or executed-action semantics changed")
        if type(row["goal_error"]) is not bool or not row["source_group"]:
            raise ValueError("actual observed binary outcome required")
        if row["feature_sha256"] != digest(row["features"]):
            raise ValueError("original feature bytes changed")
        for key in ("decision_sha256", "outcome_sha256"):
            value = row[key]
            if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError("exact independently checked source binding required")
        if row["outcome_sha256"] in self.source_ids or len(self.sources) >= 4096:
            raise ValueError("duplicate observed outcome or bounded source budget exhausted")
        values = finite_vector(row["features"], self.width)
        phi = np.append(values, 1.0)
        action = self.actions.index(row["executed_action"])
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        # Missing actions receive no Gram update as well as no RHS update.
        gram = self.gram[action]+np.outer(phi, phi)
        rhs = self.rhs[action]+phi*float(row["goal_error"])
        if not np.isfinite(gram).all() or not np.isfinite(rhs).all():
            raise ValueError("finite sufficient-statistic budget exceeded")
        self.gram[action], self.rhs[action] = gram, rhs
        self.counts[action] += 1
        self.sources.append(copy.deepcopy(row))
        self.source_ids.add(row["outcome_sha256"])
        self.cost["observed_rows"] += 1
        self.cost["observed_output_updates"] += 1
        self.cost["outer_product_scalar_multiplications"] += (self.width+1)**2
        self.cost["rhs_scalar_multiplications"] += self.width+1
        self.cost["update_wall_ns"] += time.perf_counter_ns()-start
        self.cost["update_cpu_ns"] += time.process_time_ns()-cpu

    def solve(self):
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        result = self.parent.copy()
        for action, count in enumerate(self.counts):
            if count:
                result[action] = np.linalg.solve(self.gram[action], self.rhs[action])
                self.cost["solve_calls"] += 1
        self.cost["solve_wall_ns"] += time.perf_counter_ns()-start
        self.cost["solve_cpu_ns"] += time.process_time_ns()-cpu
        if not np.isfinite(result).all():
            raise ValueError("nonfinite observed-action fit")
        return result

    def checkpoint(self, path):
        state = dict(schema="hepta.observed-action-ridge-checkpoint.v1", width=self.width, actions=self.actions,
            feature_profile=self.feature_profile, regularization=self.regularization, parent=self.parent.tolist(),
            gram=self.gram.tolist(), rhs=self.rhs.tolist(), counts=self.counts, sources=self.sources,
            costs=self.cost, source_sha256=file_sha(__file__), authority="none; numerical reference only")
        state["state_sha256"] = digest(state)
        with Path(path).open("x") as stream:
            stream.write(canonical(state)+"\n")
        return file_sha(path)

    @classmethod
    def restore(cls, state):
        if state["schema"] != "hepta.observed-action-ridge-checkpoint.v1" or state["source_sha256"] != file_sha(__file__):
            raise ValueError("exact observed-credit numerical profile required")
        if state["state_sha256"] != digest({k: v for k, v in state.items() if k != "state_sha256"}):
            raise ValueError("checkpoint bytes changed")
        owner = cls(width=state["width"], actions=state["actions"], feature_profile=state["feature_profile"],
                    parent=state["parent"], regularization=state["regularization"])
        # Verify sufficient statistics against the actual ordered source rows.
        # This is replay/accounting work, not fresh feedback or a new authority.
        for row in state["sources"]:
            owner.observe(row)
        if (owner.gram.tolist() != state["gram"] or owner.rhs.tolist() != state["rhs"] or owner.counts != state["counts"]):
            raise ValueError("checkpoint statistics do not match ordered observed sources")
        replay_cost = dict(owner.cost)
        owner.cost = copy.deepcopy(state["costs"])
        return owner, replay_cost


def finite_policy_risk_interval(probabilities, known_outcomes):
    """Sharp finite-context bounds when unobserved outcomes are only in [0,1]."""
    if set(probabilities) != set(known_outcomes) or not probabilities:
        raise ValueError("same finite action roster required")
    if any(type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()):
        raise ValueError("actual target-policy probabilities required")
    if abs(sum(probabilities.values())-1) > 1e-12:
        raise ValueError("target policy is not normalized")
    if any(value is not None and type(value) is not bool for value in known_outcomes.values()):
        raise ValueError("unknown outcomes must stay None")
    lower = sum(probabilities[action]*float(value) for action, value in known_outcomes.items() if value is not None)
    missing = sum(probabilities[action] for action, value in known_outcomes.items() if value is None)
    return dict(lower=lower, upper=lower+missing, unsupported_policy_mass=missing,
                scope="exact bounds for these contexts; not a confidence interval or propensity estimate")
