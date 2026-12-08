"""Conditional statistical evidence; never an authorization or oracle verifier."""

from dataclasses import dataclass
from fractions import Fraction
from math import comb
import hashlib
import json
import re


MAX_EPISODES = 4096
HASH = re.compile(r"[0-9a-f]{64}\Z")
OUTCOMES = ("success", "failure", "unobserved")


def natural(value, name, minimum=1):
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise ValueError(name)
    return value


def tail(wins, losses):
    """Fixed positive direction: P[Binomial(wins + losses, 1/2) >= wins]."""
    natural(wins, "wins", 0)
    natural(losses, "losses", 0)
    n = wins + losses
    if n > MAX_EPISODES:
        raise ValueError("episode cap")
    return Fraction(sum(comb(n, k) for k in range(wins, n + 1)), 2**n)


def budget(alpha, update, comparisons):
    if not isinstance(alpha, Fraction) or not 0 < alpha < 1:
        raise ValueError("alpha must be an exact rational in (0, 1)")
    natural(update, "global update")
    natural(comparisons, "predeclared comparisons")
    return alpha / (update * (update + 1) * comparisons)


def conservative_pair(candidate, parent):
    if candidate not in OUTCOMES or parent not in OUTCOMES:
        raise ValueError("outcome")
    # Any observed operational refusal/timeout is failure, not unobserved.
    c = int(candidate == "success")
    p = int(parent != "failure")
    return c, p


def fraction_json(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


@dataclass(frozen=True)
class Plan:
    alpha: Fraction
    global_update: int
    comparisons: int
    comparison_slot: int
    candidate_sha256: str
    parent_sha256: str
    sampling_contract_sha256: str
    grader_sha256: str
    episode_ids: tuple
    sampling_design: str = "conditional-iid-whole-episodes-v1"

    def validate(self):
        budget(self.alpha, self.global_update, self.comparisons)
        natural(self.comparison_slot, "comparison slot", 0)
        if self.comparison_slot >= self.comparisons:
            raise ValueError("comparison slot out of range")
        if self.sampling_design != "conditional-iid-whole-episodes-v1":
            raise ValueError("this conditional test does not accept another sampling design")
        for value in (self.candidate_sha256, self.parent_sha256,
                      self.sampling_contract_sha256, self.grader_sha256):
            if not isinstance(value, str) or not HASH.fullmatch(value):
                raise ValueError("artifact hash")
        if self.candidate_sha256 == self.parent_sha256:
            raise ValueError("same artifact")
        if type(self.episode_ids) is not tuple or not 1 <= len(self.episode_ids) <= MAX_EPISODES:
            raise ValueError("fixed episode panel")
        if any(type(x) is not str or not x or len(x) > 256 for x in self.episode_ids):
            raise ValueError("episode instance id")
        if len(set(self.episode_ids)) != len(self.episode_ids):
            raise ValueError("duplicate episode instance id")

    def commitment(self):
        self.validate()
        body = dict(self.__dict__)
        body["alpha"] = fraction_json(self.alpha)
        raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(raw).hexdigest()


def evaluate(plan, records):
    """Consumes all planned slots. Input strings do not prove honest execution."""
    plan.validate()
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    expected = set(plan.episode_ids)
    seen = {}
    for row in records:
        if not isinstance(row, dict) or set(row) != {"episode_id", "candidate", "parent"}:
            raise ValueError("record shape")
        key = row["episode_id"]
        if type(key) is not str or key not in expected or key in seen:
            raise ValueError("unregistered or duplicate episode")
        conservative_pair(row["candidate"], row["parent"])
        seen[key] = row
    wins = losses = unknown_slots = both_success = both_failure = 0
    for key in plan.episode_ids:
        row = seen.get(key, {"candidate": "unobserved", "parent": "unobserved"})
        c, p = conservative_pair(row["candidate"], row["parent"])
        unknown_slots += int("unobserved" in (row["candidate"], row["parent"]))
        wins += int(c > p)
        losses += int(c < p)
        both_success += int(c == p == 1)
        both_failure += int(c == p == 0)
    p_value = tail(wins, losses)
    allocated = budget(plan.alpha, plan.global_update, plan.comparisons)
    return {
        "schema": "hepta.conditional-paired-promotion-math.v1",
        "plan_commitment_sha256": plan.commitment(),
        "planned_episodes": len(plan.episode_ids), "unknown_slots": unknown_slots,
        "conservative_counts": {"wins": wins, "losses": losses,
                                "both_success": both_success, "both_failure": both_failure},
        "p_value": fraction_json(p_value), "allocated_alpha": fraction_json(allocated),
        "statistical_condition_passed": p_value <= allocated,
        "sample_mean_difference_lower_bound": fraction_json(Fraction(wins - losses, len(plan.episode_ids))),
        "authorized_promotion": False,
        "external_premises_verified_by_this_code": False,
        "external_premises": ["freeze-before-fresh-sampling", "honest-complete-grading",
                              "conditional-iid-episodes", "fixed-target-distribution",
                              "nonresettable-global-budget-ledger", "valid-owner-authority"],
    }
