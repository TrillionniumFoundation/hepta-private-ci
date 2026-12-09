"""Fresh-draw sequential admission for an actual proper-kernel risk update.

This research evaluator computes confidence evidence. It never edits the live
model, optimizer, production authority, or existing final-holdout machinery.
"""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import secrets
import traceback

from proper_kernel import Interval, evaluate_paired_block, rational


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def ceil_log2(value):
    """Exact integer upper bound on ln(value), for value >= 1.

    ceil(log2(value)) >= ln(value), because ln(2) < 1. This deliberately
    conservative bound avoids treating an ordinary libm result as outward.
    """
    x = rational(value)
    if x < 1:
        raise ValueError("Log upper bound requires value >= 1")
    exponent = max(0, x.numerator.bit_length() - x.denominator.bit_length())
    if Fraction(1 << exponent) < x:
        exponent += 1
    return exponent


def sqrt_upper(value, bits=64):
    x = rational(value)
    if x < 0 or bits < 1:
        raise ValueError("Invalid square root domain")
    denominator = 1 << bits
    scaled = (x.numerator * denominator**2 + x.denominator - 1) // x.denominator
    root = math.isqrt(scaled)
    root += root * root < scaled
    answer = Fraction(root, denominator)
    if answer * answer < x:
        raise ArithmeticError("Outward square-root invariant failed")
    return answer


@dataclass(frozen=True)
class GatePlan:
    family_alpha: Fraction
    minimum_improvement: Fraction
    method: str
    looks: tuple
    maximum_candidates: object = None
    look_spending: str = "finite"
    role: str = "fit_qualification"

    def __post_init__(self):
        object.__setattr__(self, "family_alpha", rational(self.family_alpha))
        object.__setattr__(self, "minimum_improvement", rational(self.minimum_improvement))
        object.__setattr__(self, "looks", tuple(self.looks))
        if not 0 < self.family_alpha < 1 or self.minimum_improvement < 0:
            raise ValueError("Invalid family probability or improvement margin")
        if self.method not in ("hoeffding", "empirical_bernstein"):
            raise ValueError("Choose one bound before observing qualification draws")
        if not self.looks or self.looks != tuple(sorted(set(self.looks))) or min(self.looks) < 2:
            raise ValueError("Preregister strictly increasing integer looks >= 2")
        if any(type(n) is not int for n in self.looks):
            raise TypeError("Look sample sizes must be integers")
        if self.maximum_candidates is not None and (
            type(self.maximum_candidates) is not int or self.maximum_candidates < 1
        ):
            raise ValueError("Candidate ceiling must be positive or None")
        if self.look_spending not in ("finite", "all_sample_sizes") or self.role != "fit_qualification":
            raise ValueError("Invalid spending rule or forbidden data role")

    def alpha_at(self, candidate_index, sample_count):
        if type(candidate_index) is not int or candidate_index < 1 or sample_count not in self.looks:
            raise ValueError("Unregistered candidate index or look")
        if self.maximum_candidates is None:
            candidate_alpha = self.family_alpha / (candidate_index * (candidate_index + 1))
        else:
            if candidate_index > self.maximum_candidates:
                raise ValueError("Preregistered candidate budget exhausted")
            candidate_alpha = self.family_alpha / self.maximum_candidates
        if self.look_spending == "finite":
            return candidate_alpha / len(self.looks)
        return candidate_alpha / (sample_count * (sample_count - 1))

    def json(self):
        return {"family_alpha": str(self.family_alpha),
                "minimum_improvement": str(self.minimum_improvement), "method": self.method,
                "looks": list(self.looks), "maximum_candidates": self.maximum_candidates,
                "look_spending": self.look_spending, "role": self.role,
                "paired_difference_envelope": ["-3", "3"]}


class BoundedDifferences:
    """Exact rational sufficient statistics, including numerical enclosures."""
    def __init__(self):
        self.count = 0
        self.sum_midpoint = Fraction(0)
        self.sum_midpoint_squared = Fraction(0)
        self.sum_radius = Fraction(0)
        self.sum_radius_squared = Fraction(0)

    def add(self, interval):
        if not isinstance(interval, Interval) or interval.lower < -3 or interval.upper > 3:
            raise ValueError("A paired difference enclosure must lie in [-3,3]")
        midpoint = (interval.lower + interval.upper) / 2
        radius = (interval.upper - interval.lower) / 2
        self.count += 1
        self.sum_midpoint += midpoint
        self.sum_midpoint_squared += midpoint**2
        self.sum_radius += radius
        self.sum_radius_squared += radius**2

    def mean_interval(self):
        if not self.count:
            raise ValueError("No observations")
        return Interval((self.sum_midpoint-self.sum_radius)/self.count,
                        (self.sum_midpoint+self.sum_radius)/self.count)

    def sample_variance_upper(self):
        if self.count < 2:
            raise ValueError("Sample variance needs at least two blocks")
        centered = self.sum_midpoint_squared - self.sum_midpoint**2 / self.count
        if centered < 0:
            raise ArithmeticError("Exact centered second moment became negative")
        variance = centered / (self.count - 1)
        # ||C(d-m)|| <= ||d-m|| <= sqrt(sum interval_radius_i^2).
        error = self.sum_radius_squared / (self.count - 1)
        return (sqrt_upper(variance) + sqrt_upper(error))**2

    def interval(self, method, alpha):
        n, alpha = self.count, rational(alpha)
        if n < 2 or not 0 < alpha < 1:
            raise ValueError("Invalid fixed-look confidence request")
        width = Fraction(6)
        if method == "hoeffding":
            log_upper = ceil_log2(2 / alpha)
            radius = width * sqrt_upper(Fraction(log_upper, 2*n))
            variance_upper = None
        elif method == "empirical_bernstein":
            log_upper = ceil_log2(4 / alpha)
            variance_upper = self.sample_variance_upper()
            radius = sqrt_upper(2 * variance_upper * log_upper / n)
            radius += 7 * width * log_upper / (3 * (n-1))
        else:
            raise ValueError("Unknown confidence method")
        mean = self.mean_interval()
        confidence = Interval(mean.lower-radius, mean.upper+radius).intersect(-3, 3)
        return confidence, {"blocks": n, "look_alpha": str(alpha), "method": method,
               "sample_mean_enclosure": mean.json(), "confidence_interval": confidence.json(),
               "radius_upper": str(radius), "log_upper": log_upper,
               "sample_variance_upper": None if variance_upper is None else str(variance_upper),
               "arithmetic": "exact Fraction plus outward dyadic square roots and integer log upper bounds"}


@dataclass(frozen=True)
class Proposal:
    candidate_index: int
    incumbent_model_sha256: str
    candidate_model_sha256: str
    population_sha256: str
    objective_sha256: str
    proposer_history_sha256: str

    def __post_init__(self):
        if type(self.candidate_index) is not int or self.candidate_index < 1:
            raise ValueError("Candidate index is one based and cannot be recycled")
        for name, value in self.__dict__.items():
            if name == "candidate_index":
                continue
            if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError("Invalid digest: " + name)
        if self.candidate_model_sha256 == self.incumbent_model_sha256:
            raise ValueError("Identical candidates need no improvement experiment")


def fresh_case(proposal_sha256, index):
    """Called only AFTER research FREEZE.json creation by run_gate.

    Each primitive seed is a new OS-random draw. Both arms receive the same
    complete seed vectors; four particles have separate fresh draws. A rare
    seed collision is retained, never replaced by a favorable new seed.
    Independence remains an explicit random-source assumption, not a digest
    theorem. This helper does not turn deterministic public hash seeds into IID.
    """
    return {"proposal_sha256": proposal_sha256, "block_index": index,
            "input_seed": secrets.randbits(63),
            "particles": [{"index": i, "core_seeds": [secrets.randbits(63) for _ in range(3)],
                           "emission_seed": secrets.randbits(63)} for i in range(4)]}


def reserve_alpha(family_directory, plan, proposal):
    """One-use research alpha slots; not a replacement for the host ledger.

    Every candidate in the declared family must use this same retained folder.
    Exclusive file creation prevents silently reusing a candidate index. The
    host owns durability, backup and cross-host serialization as in the existing
    evaluation contracts; hashes do not authenticate those external facts.
    """
    root = Path(family_directory)
    root.mkdir(parents=True, exist_ok=True)
    family = root / "FAMILY.json"
    try:
        write(family, plan.json())
    except FileExistsError:
        if json.loads(family.read_text()) != plan.json():
            raise ValueError("Family spending plan changed")
    plan.alpha_at(proposal.candidate_index, plan.looks[0])
    claim = root / f"candidate-{proposal.candidate_index:09d}.json"
    write(claim, {"proposal": dict(proposal.__dict__), "plan_sha256": digest(plan.json()),
                  "consumed_even_if_inconclusive_or_failed": True})
    return str(claim)


def run_gate(plan, proposal, evaluate_block, kernel, output, family_directory):
    """Evaluate a frozen candidate; return which immutable model may be retained.

    evaluate_block(case, block_directory) must return proper_kernel.PairedBlock
    from actual deliveries of both frozen models, with their complete Q_x.
    It may not modify either frozen model or open a formal TEST population.
    No live optimizer/model mutation is performed by this function.
    """
    plan.alpha_at(proposal.candidate_index, plan.looks[0])
    claim = reserve_alpha(family_directory, plan, proposal)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    frozen = {"schema": "hepta.proper-risk.step-admission.v1", "plan": plan.json(),
              "proposal": dict(proposal.__dict__), "new_draws_before_freeze": 0,
              "family_alpha_claim": claim,
              "statistical_units": "independent paired four-particle blocks"}
    write(output / "FREEZE.json", frozen)
    frozen_sha = digest(frozen)
    statistics = BoundedDifferences()
    decision = "retained_inconclusive"
    selected = proposal.incumbent_model_sha256
    last = None
    try:
        for index in range(1, plan.looks[-1]+1):
            directory = output / f"block-{index:07d}"
            directory.mkdir()
            case = fresh_case(frozen_sha, index)
            write(directory / "ISSUED.json", case)
            block = evaluate_block(case, directory)
            if (block.incumbent_model_sha256 != proposal.incumbent_model_sha256
                    or block.candidate_model_sha256 != proposal.candidate_model_sha256
                    or block.population_sha256 != proposal.population_sha256
                    or block.objective_sha256 != proposal.objective_sha256):
                raise ValueError("Returned outcomes belong to a different frozen candidate, population or objective")
            difference, arithmetic = evaluate_paired_block(block, kernel)
            write(directory / "OBSERVATION.json", {"case_sha256": digest(case),
                  "public_sha256": block.incumbent_public_sha256, "arithmetic": arithmetic,
                  "delivery_evidence": block.evidence})
            statistics.add(difference)
            if index not in plan.looks:
                continue
            interval, last = statistics.interval(plan.method, plan.alpha_at(proposal.candidate_index, index))
            write(directory / "LOOK.json", last)
            if interval.upper < -plan.minimum_improvement:
                decision, selected = "admitted_improvement", proposal.candidate_model_sha256
                break
            if interval.lower >= -plan.minimum_improvement:
                decision = "retained_insufficient_improvement"
                break
    except BaseException as error:
        # Cancellation, missing data and numerical failures all retain the live
        # incumbent. The failed prefix is not discarded or reseeded.
        write(output / "FAILURE.json", {"exception": type(error).__name__, "message": str(error),
              "traceback": traceback.format_exc(), "completed_blocks": statistics.count,
              "selected_model_sha256": proposal.incumbent_model_sha256,
              "candidate_index_consumed": proposal.candidate_index, "automatic_retry": False})
        raise
    receipt = {"decision": decision, "selected_model_sha256": selected,
               "incumbent_model_sha256": proposal.incumbent_model_sha256,
               "candidate_model_sha256": proposal.candidate_model_sha256,
               "population_sha256": proposal.population_sha256,
               "objective_sha256": proposal.objective_sha256,
               "freeze_sha256": frozen_sha, "completed_blocks": statistics.count,
               "delivery_paths_for_completed_blocks": 8*statistics.count,
               "planned_core_transitions_for_completed_blocks": 24*statistics.count,
               "parent_logical_credits_expected": 1480*statistics.count,
               "model_mutations_by_gate": 0, "last_look": last,
               "candidate_index_consumed": proposal.candidate_index,
               "formal_test_used": False,
               "scope": "confidence evidence on the declared FIT/qualification population; no production authority"}
    write(output / "DECISION.json", receipt)
    return receipt


def verify_current_incumbent(receipt, current_incumbent_sha256, current_population_sha256,
                            current_objective_sha256):
    """A previously admitted candidate cannot overwrite a newer incumbent."""
    if (receipt["incumbent_model_sha256"] != current_incumbent_sha256
            or receipt["population_sha256"] != current_population_sha256
            or receipt["objective_sha256"] != current_objective_sha256):
        raise ValueError("Stale comparison: incumbent, population and objective must all match")
    return receipt["selected_model_sha256"]
