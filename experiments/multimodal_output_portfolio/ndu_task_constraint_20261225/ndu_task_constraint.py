"""Frozen NDU ordering subject to external net-return risk and hard-work bounds.

Terminal returns estimate external risk ONLY; NDU scores are supplied frozen.
The baseline is always a fallback. Calibration reuses the exact frozen file.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import importlib.util
import math
from pathlib import Path
import sys

PROFILE = "hepta.recursive-ndu.external-net-risk-constrained-selection.v1"
CALIBRATION_SHA256 = "22123a0b1931f7c3a3e05ab33396dd0ab74215b72e515bd07afd229f7b728938"
HERE = Path(__file__).resolve().parent


def _load_calibration():
    path = HERE/"frozen_policy_moment_calibration.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != CALIBRATION_SHA256:
        raise RuntimeError("the frozen finite-policy calibration dependency differs")
    name = "hepta_ndu_constraint_frozen_calibration_22123a0b"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


calibration = _load_calibration()


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise ValueError(name + " must be a finite scalar")
    try:
        value = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(name + " is not representable") from exc
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value


@dataclass(frozen=True)
class FrozenCandidate:
    candidate_id: str
    ranking_value: float
    max_work: int
    policy_identity: str
    work_bound_identity: str

    def __post_init__(self):
        if any(not isinstance(x, str) or not x for x in
               (self.candidate_id, self.policy_identity, self.work_bound_identity)):
            raise ValueError("candidate, immutable policy and whole-path bound identities required")
        object.__setattr__(self, "ranking_value", _finite(self.ranking_value, "frozen ranking value"))
        if type(self.max_work) is not int or self.max_work < 0:
            raise ValueError("max_work must be a nonnegative integer whole-path upper bound")


@dataclass(frozen=True)
class FrozenSelectionProtocol:
    risk: object
    candidates: tuple
    hard_work_cap: int
    ranking_semantics: str
    ranking_identity: str

    def __post_init__(self):
        candidates = tuple(self.candidates)
        if not isinstance(self.risk, calibration.FrozenProtocol):
            raise ValueError("the exact frozen finite-policy calibration protocol is required")
        if self.risk.score_kind != "joint_net_return":
            raise ValueError("external risk requires actual joint net return, not recursive NDU samples")
        if (not candidates or not all(isinstance(c, FrozenCandidate) for c in candidates)
                or tuple(c.candidate_id for c in candidates) != self.risk.candidate_ids):
            raise ValueError("frozen candidates must match calibration identity and order")
        if type(self.hard_work_cap) is not int or self.hard_work_cap < 1:
            raise ValueError("a positive integer hard-work cap is required")
        if candidates[self.risk.baseline_index].max_work > self.hard_work_cap:
            raise ValueError("the baseline must already satisfy the declared hard-work cap")
        if (self.ranking_semantics not in ("fixed_ranking_scores", "deterministic_recursive_values")
                or not isinstance(self.ranking_identity, str) or not self.ranking_identity):
            raise ValueError("frozen ranking semantics and source identity are required")
        object.__setattr__(self, "candidates", candidates)


def _choose(protocol, risk_supported, witnesses, *, known_population):
    baseline = protocol.risk.baseline_index
    eligible = [i for i, candidate in enumerate(protocol.candidates)
                if candidate.max_work <= protocol.hard_work_cap and (i == baseline or risk_supported[i])]
    selected = max(eligible, key=lambda i: (protocol.candidates[i].ranking_value, -i))
    rows = []
    for i, candidate in enumerate(protocol.candidates):
        rows.append({"candidate_id": candidate.candidate_id,
                     "frozen_ranking_value": candidate.ranking_value,
                     "whole_path_work_upper": candidate.max_work,
                     "hard_budget_admissible": candidate.max_work <= protocol.hard_work_cap,
                     "external_noninferiority_supported": i == baseline or risk_supported[i],
                     "eligible": i in eligible, "risk_witness": witnesses[i],
                     "policy_identity": candidate.policy_identity,
                     "work_bound_identity": candidate.work_bound_identity})
    return {"profile": PROFILE, "selected_id": protocol.candidates[selected].candidate_id,
            "baseline_id": protocol.risk.baseline_id,
            "eligible_ids": [protocol.candidates[i].candidate_id for i in eligible],
            "ranking_semantics": protocol.ranking_semantics,
            "ranking_identity": protocol.ranking_identity,
            "selection_reason": ("baseline_has_highest_frozen_rank_or_is_only_certified_choice" if selected == baseline else
                                  "highest_frozen_rank_among_external_risk_and_budget_admissible_candidates"),
            "external_constraint": "CE_eta(complete_joint_net_return) >= CE_eta(baseline)",
            "external_eta": protocol.risk.eta, "hard_work_cap": protocol.hard_work_cap,
            "selection_set": "known_population_feasible_finite_set" if known_population else "confidence_certified_finite_subset",
            "score_optimality_in_selection_set": True,
            "ndu_optimality_requires_scores_equal_true_recursive_values": True,
            "ndu_ranking_correctness_checked_by_selector": False,
            "global_neural_training_optimality_claimed": False,
            "external_absolute_ce_floor_claimed": False,
            "whole_path_work_bound_authenticity_checked_by_api": False,
            "baseline_fallback_always_available": True, "candidates": rows}


def _statistical_selection(protocol, calibrated):
    rows = calibrated["candidates"]
    baseline = protocol.risk.baseline_index
    supported = [i == baseline or row["paired_difference_upper"] <= 0 for i, row in enumerate(rows)]
    witnesses = [{"paired_moment_difference_upper": row["paired_difference_upper"],
                  "moment_interval": row["moment_interval"], "external_ce_interval": row["ce_interval"]}
                 for row in rows]
    result = _choose(protocol, supported, witnesses, known_population=False)
    result.update({"sample_count": calibrated["sample_count"],
                   "planned_sample_sizes": list(protocol.risk.sample_sizes),
                   "method": protocol.risk.method,
                   "declared_family_failure_probability": protocol.risk.alpha,
                   "inherited_paired_family_failure_probability": protocol.risk.alpha/2 if len(rows) > 1 else 0.,
                   "calibration_dependency_sha256": CALIBRATION_SHA256,
                   "sampling_and_freezing_assumptions_checked_by_api": False,
                   "arithmetic_scope": "real_formula_evaluated_in_binary64_not_outward_rounded",
                   "general_recursive_ndu_estimated_from_terminal_returns": False})
    return result


def evaluate_moment_rows(protocol, paired_moment_rows):
    """One planned inspection; use ConstrainedSession to track prefixes.

    Each column is a bounded observation with expectation equal to that fixed
    policy's external net-return moment. Paired columns may depend on each
    other; request rows must meet the frozen iid assumptions. Exact conditional
    external moments are allowed; averaged rewards before exp are not.
    """
    if not isinstance(protocol, FrozenSelectionProtocol):
        raise ValueError("a frozen constrained-selection protocol is required")
    return _statistical_selection(protocol, calibration.evaluate_moments(protocol.risk, paired_moment_rows))


def select_known_population_moments(protocol, population_moments):
    """Select using supplied TRUE population moments, without sampling.

    Fractions are compared exactly. A float means its actual binary64 value.
    The caller must establish these inputs are population moments; estimates
    cannot be relabelled as this API. No authentication is inferred.
    """
    if not isinstance(protocol, FrozenSelectionProtocol):
        raise ValueError("a frozen constrained-selection protocol is required")
    values = tuple(population_moments)
    if len(values) != len(protocol.candidates):
        raise ValueError("one true population moment per frozen candidate required")
    fractions = []
    for value in values:
        _finite(value, "population moment")
        exact = Fraction(value)
        if not Fraction(protocol.risk.floor) <= exact <= 1:
            raise ValueError("population moment outside the declared support")
        fractions.append(exact)
    baseline = fractions[protocol.risk.baseline_index]
    supported = [value <= baseline for value in fractions]
    witnesses = [{"provided_population_moment": str(value),
                  "difference_from_baseline": str(value-baseline)} for value in fractions]
    result = _choose(protocol, supported, witnesses, known_population=True)
    result.update({"population_moment_authenticity_checked_by_api": False,
                   "population_moments_treated_as_given_exact_numbers": True,
                   "statistical_claim_made": False})
    return result


class ConstrainedSession:
    """Append-only calibration plus a frozen objective ranking.

    Observed work is only an additional violation check, never proof of a
    whole-path bound. A data/bound violation invalidates this session so a
    failed row cannot be discarded and subsequent rows certified.
    """
    def __init__(self, protocol):
        if not isinstance(protocol, FrozenSelectionProtocol):
            raise ValueError("a frozen constrained-selection protocol is required")
        self._protocol = protocol
        self._calibration = calibration.EvaluationSession(protocol.risk)
        self._invalid = False

    @property
    def protocol(self):
        return self._protocol

    def add_net_returns(self, sample_ids, complete_net_returns, realized_work):
        if self._invalid:
            raise RuntimeError("the evaluation session was invalidated by a contract violation")
        try:
            ids = tuple(sample_ids)
            returns = tuple(tuple(row) for row in complete_net_returns)
            work = tuple(tuple(row) for row in realized_work)
            count = len(self.protocol.candidates)
            if (len(returns) != len(work) or len(ids) != len(returns)
                    or any(len(row) != count for row in returns+work)
                    or any(type(value) is not int or value < 0
                           or value > self.protocol.candidates[i].max_work
                           for row in work for i, value in enumerate(row))):
                raise ValueError("complete paired returns and valid realized-work rows required")
            moments = tuple(tuple(calibration.normalized_moment(self.protocol.risk, value) for value in row)
                            for row in returns)
            self._calibration.add(ids, moments)
        except (ValueError, ArithmeticError, TypeError):
            self._invalid = True
            raise

    def inspect(self):
        if self._invalid:
            raise RuntimeError("the evaluation session was invalidated by a contract violation")
        return _statistical_selection(self.protocol, self._calibration.inspect())
