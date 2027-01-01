"""Exact finite-sample calibration over complete finite *worlds*.

No random sampling, checkpoint loading, model training, or deployment occurs here.
The graph and probability callbacks must be frozen before untouched calibration.
The numerical artifact does not establish exchangeability or oracle truth.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Callable, Iterable, Protocol


def exact(value: Any) -> F:
    if type(value) is F:
        return value
    if type(value) is int or type(value) is str:
        return F(value)
    raise TypeError("exact quantities require Fraction, integer, or rational text")


def text(value: F) -> str:
    return str(value.numerator) + "/" + str(value.denominator)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class ProbabilityInterval:
    lower: F
    upper: F

    def __post_init__(self):
        if type(self.lower) is not F or type(self.upper) is not F:
            raise TypeError("probability interval endpoints must be exact")
        if not 0 <= self.lower <= self.upper <= 1:
            raise ValueError("probability interval outside [0,1]")

    @classmethod
    def machine_point(cls, value: float) -> "ProbabilityInterval":
        """The exact binary64 value; not an enclosure of latent PDE error."""
        if type(value) is not float or not math.isfinite(value) or not 0 <= value <= 1:
            raise LocalScoreUnavailable("nonfinite or out-of-range probability")
        return cls(F(value), F(value))


class LocalScoreUnavailable(Exception):
    """A declared, bounded local inability to compute a valid score."""


class CompleteFiniteWorld(Protocol):
    """Contract for a deterministic, policy-independent finite-state adapter.

    successors() must enumerate the union of all positive-probability branches
    under the named target and model laws, for every legal continuation action.
    An incomplete or undefined local computation must raise LocalScoreUnavailable.
    Unknown programming, file, or resource errors must propagate instead.
    """
    root: Any

    def key(self, state: Any) -> str: ...
    def tick(self, state: Any) -> int: ...
    def legal(self, state: Any) -> tuple[bool, ...]: ...
    def successors(self, state: Any, action: int) -> Iterable[Any]: ...
    def probabilities(self, state: Any) -> tuple[ProbabilityInterval, ProbabilityInterval]: ...


def absolute_error_upper(model: ProbabilityInterval,
                         target: ProbabilityInterval) -> F:
    return max(abs(model.lower - target.upper), abs(model.upper - target.lower))


def enumerate_world_score(domain: CompleteFiniteWorld, *, max_states: int = 5461,
                          max_branches: int = 65536) -> dict:
    """BFS over every legal action, never a fitted policy's observed trajectory.

    The cap applies separately to each world. A cap/local score failure keeps
    that world with score 1; it never drops a sample or uses a partial maximum.
    The returned closure receipt certifies this traversal relative to the
    callbacks, not the scientific correctness/completeness of those callbacks.
    """
    if type(max_states) is not int or type(max_branches) is not int:
        raise TypeError("integer per-world caps required")
    if max_states < 1 or max_branches < 1:
        raise ValueError("positive per-world caps required")
    queue = deque([domain.root])
    scheduled = {domain.key(domain.root)}
    rows, graph_rows, completed, branches = [], [], set(), 0
    maximum = F()
    failure = None
    try:
        while queue:
            state = queue.popleft()
            state_key = domain.key(state)
            if state_key in completed:
                raise RuntimeError("duplicate scheduled state")
            tick = domain.tick(state)
            if type(tick) is not int or not 0 <= tick <= 6:
                raise ValueError("finite original tick contract violated")
            legal = domain.legal(state)
            if (type(legal) is not tuple or len(legal) != 6 or
                    not all(type(v) is bool for v in legal) or not any(legal)):
                raise ValueError("six-action legal mask contract violated")
            model, target = domain.probabilities(state)
            if type(model) is not ProbabilityInterval or type(target) is not ProbabilityInterval:
                raise TypeError("interval callback must return exact intervals")
            score = absolute_error_upper(model, target)
            maximum = max(maximum, score)
            rows.append({"state_key": state_key, "tick": tick,
                         "model": [text(model.lower), text(model.upper)],
                         "target": [text(target.lower), text(target.upper)],
                         "error_upper": text(score)})
            edge_row = {"state_key": state_key, "legal": list(legal), "continuation": []}
            for action in (1, 2, 3):
                if not legal[action]:
                    continue
                if tick >= 6:
                    raise ValueError("continuation beyond frozen deadline")
                children = list(domain.successors(state, action))
                if not children:
                    raise LocalScoreUnavailable("empty legal continuation support")
                child_keys = []
                for child in children:
                    branches += 1
                    if branches > max_branches:
                        raise LocalScoreUnavailable("per-world branch cap")
                    child_key = domain.key(child)
                    if domain.tick(child) != tick + 1:
                        raise ValueError("noncausal successor tick")
                    child_keys.append(child_key)
                    if child_key not in scheduled:
                        if len(scheduled) >= max_states:
                            raise LocalScoreUnavailable("per-world state cap")
                        scheduled.add(child_key)
                        queue.append(child)
                edge_row["continuation"].append({"action": action,
                                                  "children": sorted(set(child_keys))})
            if domain.key(state) != state_key:
                raise RuntimeError("callback mutated public state")
            graph_rows.append(edge_row)
            completed.add(state_key)
    except LocalScoreUnavailable as exc:
        failure = str(exc)
    complete = failure is None and not queue and completed == scheduled
    if not complete and failure is None:
        raise RuntimeError("unexplained incomplete finite traversal")
    return {
        "score_upper": text(maximum if complete else F(1)),
        "partial_maximum_diagnostic_only": text(maximum),
        "complete_relative_to_frozen_callbacks": complete,
        "external_callback_completeness_proven": False,
        "incomplete_world_retained": not complete,
        "local_failure": failure,
        "scheduled_states": len(scheduled), "completed_states": len(completed),
        "score_evaluations": len(rows), "positive_union_branches": branches,
        "per_world_state_cap": max_states, "per_world_branch_cap": max_branches,
        "score_rows_sha256": digest(rows), "closure_rows_sha256": digest(graph_rows),
        "score_rows": rows, "closure_rows": graph_rows,
    }


def quantile_rank(m: int, delta: F) -> int:
    delta = exact(delta)
    if type(m) is not int or m < 1 or not 0 < delta < 1:
        raise ValueError("m >= 1 and 0 < delta < 1 required")
    numerator = (m + 1) * (delta.denominator - delta.numerator)
    return (numerator + delta.denominator - 1) // delta.denominator


def threshold(score_uppers: Iterable[F], delta: F) -> dict:
    scores = [exact(v) for v in score_uppers]
    if any(not 0 <= v <= 1 for v in scores):
        raise ValueError("whole-world score upper outside [0,1]")
    delta = exact(delta)
    k = quantile_rank(len(scores), delta)
    # The (m+1)-st augmented score is the known global upper bound 1.
    # Clamping k to m is anti-conservative and is deliberately forbidden.
    q = sorted(scores)[k-1] if k <= len(scores) else F(1)
    return {"worlds": len(scores), "delta": text(delta), "rank": k,
            "threshold": text(q), "vacuous_probability_interval": q == 1,
            "rank_exceeds_calibration_size": k > len(scores),
            "nominal_world_marginal_coverage": text(1-delta),
            "coverage_conditional_on_exchangeability_and_frozen_score": True,
            "external_sampling_independence_verified": False,
            "oracle_is_real_market_truth": False}


def tolerance_rank(m: int, delta: F, gamma: F) -> int:
    """Smallest k with P[Binomial(m,1-delta) >= k] <= gamma.

    Requires IID calibration worlds, not merely finite exchangeability.
    The returned m+1 means use the known score upper 1. Unlike ordinary marginal
    calibration, gamma is an additional confidence error for a saved artifact.
    """
    delta, gamma = exact(delta), exact(gamma)
    if type(m) is not int or m < 1 or not 0 < delta < 1 or not 0 < gamma < 1:
        raise ValueError("positive size and interior error probabilities required")
    term = (1-delta)**m
    if term > gamma:
        return m+1
    tail, k = term, m
    while k > 1:
        previous = term * F(k, m-k+1) * delta / (1-delta)
        if tail + previous > gamma:
            break
        tail, term, k = tail+previous, previous, k-1
    return k


def tolerance_threshold(score_uppers: Iterable[F], delta: F, gamma: F) -> dict:
    scores = [exact(v) for v in score_uppers]
    if any(not 0 <= v <= 1 for v in scores):
        raise ValueError("whole-world score upper outside [0,1]")
    delta, gamma = exact(delta), exact(gamma)
    k = tolerance_rank(len(scores), delta, gamma)
    q = sorted(scores)[k-1] if k <= len(scores) else F(1)
    return {"worlds": len(scores), "delta": text(delta), "gamma": text(gamma),
            "rank": k, "threshold": text(q),
            "vacuous_probability_interval": q == 1,
            "statement": "P_calibration(P_new_world(covered | calibration) >= 1-delta) >= 1-gamma",
            "requires_IID_calibration_and_same_population_test": True,
            "gamma_is_additional_confidence_error_budget": True,
            "external_sampling_independence_verified": False}


def guarded_submit(parent_action: int, model_probability: ProbabilityInterval,
                   q: F) -> dict:
    """Preserve STOP/continuation and ambiguous parent submissions exactly.

    Only accepted strict-majority decisions are certified on the world-coverage
    event. Ambiguous fallback does not certify the parent's retained side.
    """
    if type(parent_action) is not int or not 0 <= parent_action <= 5:
        raise ValueError("invalid original action")
    q = exact(q)
    if not 0 <= q <= 1 or type(model_probability) is not ProbabilityInterval:
        raise ValueError("invalid frozen threshold or probability interval")
    lower = max(F(), model_probability.lower - q)
    upper = min(F(1), model_probability.upper + q)
    selected, certified = parent_action, False
    if parent_action not in (4, 5):
        reason = "parent_stop_or_continuation_preserved"
    elif lower > F(1, 2):
        selected, certified, reason = 5, True, "strict_positive_majority"
    elif upper < F(1, 2):
        selected, certified, reason = 4, True, "strict_negative_majority"
    else:
        reason = "ambiguous_parent_fallback_uncertified"
    return {"action": selected, "changed": selected != parent_action,
            "certified_on_world_coverage_event": certified, "reason": reason,
            "interval": [text(lower), text(upper)]}


def conservative_population_loss(delta: F, tail: F = F(1, 20),
                                 risk_weight: F = F(1, 4)) -> dict:
    """Conditional corollary for +/-1 SUBMIT payoffs with fixed stopping/fees.

    These are possible downside bounds, not non-regression or positive J gates.
    They average over calibration and a same-domain new world. Auxiliary compute
    is unpriced, exactly as in the task-decision-only experimental objective.
    """
    delta, tail, risk_weight = exact(delta), exact(tail), exact(risk_weight)
    if not 0 <= delta <= 1 or not 0 < tail <= 1 or risk_weight < 0:
        raise ValueError("invalid risk parameters")
    mean_down = 2*delta
    risk_up = 2*min(delta/tail, F(1))
    return {"mean_difference_lower": text(-mean_down),
            "loss_CVaR_increase_upper": text(risk_up),
            "task_decision_difference": "0/1",
            "J_difference_lower": text(-mean_down-risk_weight*risk_up),
            "positive_J_guarantee": False, "auxiliary_compute_priced": False}


def build_calibration_artifact(contract: dict, records: list[dict]) -> dict:
    """Bind supplied observations; chronology checks are not a provenance proof."""
    required = {"schema", "cohort", "delta", "expected_worlds", "data_role",
                "score_contract_sha256", "frozen_before_calibration_unix_ns",
                "calibration_started_unix_ns", "exposure_ledger_sha256",
                "model_identity", "target_law_identity", "enumerator_identity",
                "sampler_identity", "target_event"}
    if not required <= set(contract):
        raise ValueError("missing frozen calibration contract fields")
    if contract["schema"] != "whole-world-calibration-v1":
        raise ValueError("unsupported calibration schema")
    if contract["data_role"] != "untouched-calibration":
        raise ValueError("development/selection observations cannot be clean calibration")
    if contract["cohort"] not in ("iid", "ood"):
        raise ValueError("calibrate named domains separately")
    first, started = (contract[k] for k in
                      ("frozen_before_calibration_unix_ns", "calibration_started_unix_ns"))
    if type(first) is not int or type(started) is not int or not 0 < first < started:
        raise ValueError("actual positive freeze-before-start timestamps required")
    if type(contract["expected_worlds"]) is not int or len(records) != contract["expected_worlds"]:
        raise ValueError("all planned calibration draws must be retained")
    draw_ids = [row["draw_id"] for row in records]
    if len(set(draw_ids)) != len(draw_ids):
        raise ValueError("draw identities must be unique; repeated world contents are allowed")
    for row in records:
        if row["cohort"] != contract["cohort"]:
            raise ValueError("cross-domain calibration rows")
        if row["score_contract_sha256"] != contract["score_contract_sha256"]:
            raise ValueError("score contract changed within calibration")
        if not row["complete_relative_to_frozen_callbacks"] and exact(row["score_upper"]) != 1:
            raise ValueError("incomplete worlds must retain score 1")
    result = threshold([row["score_upper"] for row in records], exact(contract["delta"]))
    result.update({"contract": contract, "contract_sha256": digest(contract),
                   "calibration_records_sha256": digest(records),
                   "data_role_is_unverified_supplied_provenance": True,
                   "scientific_model_or_oracle_correctness_proven": False,
                   "new_sampling_or_parameter_selection_performed": False})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_text())
    records = [json.loads(line) for line in args.scores.read_text().splitlines() if line.strip()]
    result = build_calibration_artifact(contract, records)
    if args.output.exists():
        raise FileExistsError("immutable calibration artifact already exists")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(canonical(result) + b"\n")
    print(json.dumps({"path": str(args.output), "bytes": args.output.stat().st_size,
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "worlds": result["worlds"], "threshold": result["threshold"],
                      "external_sampling_independence_verified": False}))


if __name__ == "__main__":
    main()
