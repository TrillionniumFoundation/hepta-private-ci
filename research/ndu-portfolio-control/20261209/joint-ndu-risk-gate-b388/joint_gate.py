"""Sequential conjunction: population harmonic improvement AND proper-risk cap.

Only immutable research model choices are returned. This file does not change
parameters, submit a neural job, deploy a policy, or use formal TEST selection.
"""

from dataclasses import dataclass, asdict
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import secrets

from positive_rr import Profile, validate_shape
from proper_kernel import Interval, rational
from risk import four_particle_risk


PROFILE = Profile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), 4)
ROOT_LOWER, ROOT_UPPER = F(8, 19), F(16, 19)
DIFFERENCE_WIDTH = ROOT_UPPER - ROOT_LOWER
CAP_BIAS = F(PROFILE.bounds()["root_bias_bound"])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


@dataclass(frozen=True)
class Bindings:
    incumbent_model_sha256: str
    candidate_model_sha256: str
    population_sha256: str
    kernel_sha256: str
    target_law_sha256: str
    ndu_objective_sha256: str
    risk_objective_sha256: str
    generation_contract_sha256: str
    rr_profile_sha256: str

    def __post_init__(self):
        require(all(sha(value) for value in asdict(self).values()), "Malformed frozen scientific identity")
        require(self.incumbent_model_sha256 != self.candidate_model_sha256, "Identical models are not a new candidate")
        require(self.rr_profile_sha256 == digest(PROFILE.specification()), "Unregistered RR cap/preference profile")


@dataclass(frozen=True)
class Proposal:
    candidate_index: int
    bindings: Bindings
    proposer_history_sha256: str

    def __post_init__(self):
        require(type(self.candidate_index) is int and self.candidate_index >= 1
                and isinstance(self.bindings, Bindings) and sha(self.proposer_history_sha256),
                "Freeze the entire candidate and its proposing history before qualification draws")


@dataclass(frozen=True)
class JointPlan:
    family_alpha: F
    ndu_alpha_fraction: F
    minimum_ndu_improvement: F
    risk_cap: F
    uniform_QQ_upper: F
    maximum_blocks: int
    maximum_candidates: object = None
    bet_fractions: tuple = tuple(F(1, 2**j) for j in range(13))
    mixture_weights: tuple = (F(1, 13),) * 13
    capital_bits: int = 64
    role: str = "fit_qualification"

    def __post_init__(self):
        for name in ("family_alpha", "ndu_alpha_fraction", "minimum_ndu_improvement", "risk_cap", "uniform_QQ_upper"):
            object.__setattr__(self, name, rational(getattr(self, name)))
        for name in ("bet_fractions", "mixture_weights"):
            object.__setattr__(self, name, tuple(rational(x) for x in getattr(self, name)))
        require(0 < self.family_alpha < 1 and 0 < self.ndu_alpha_fraction < 1, "Invalid family/test alpha allocation")
        require(0 <= self.minimum_ndu_improvement < DIFFERENCE_WIDTH - CAP_BIAS,
                "The registered strict improvement is outside the bounded profile")
        require(0 <= self.uniform_QQ_upper <= 1 and 0 < self.risk_cap < 1 + self.uniform_QQ_upper,
                "Choose a nontrivial positive risk cap and a uniform full-Q norm bound")
        require(type(self.maximum_blocks) is int and self.maximum_blocks >= 1, "A hard block budget is required")
        require(self.maximum_candidates is None or (type(self.maximum_candidates) is int and self.maximum_candidates >= 1),
                "Candidate ceiling must be positive or None")
        require(self.bet_fractions and len(self.bet_fractions) == len(self.mixture_weights)
                and min(self.bet_fractions) >= 0 and max(self.bet_fractions) <= 1 and max(self.bet_fractions) > 0
                and min(self.mixture_weights) > 0 and sum(self.mixture_weights) == 1, "Freeze a positive weighted bet mixture")
        require(type(self.capital_bits) is int and 1 <= self.capital_bits <= 256, "Invalid dyadic capital precision")
        require(self.role == "fit_qualification", "DEV/TEST observations cannot select an update")

    def alpha(self, index):
        require(type(index) is int and index >= 1, "Candidate indices are one based and one use")
        if self.maximum_candidates is None:
            candidate = self.family_alpha / (index * (index + 1))
        else:
            require(index <= self.maximum_candidates, "Candidate spending ceiling exhausted")
            candidate = self.family_alpha / self.maximum_candidates
        return candidate, candidate * self.ndu_alpha_fraction, candidate * (1 - self.ndu_alpha_fraction)

    def json(self):
        result = {k: str(v) if isinstance(v, F) else list(map(str, v)) if isinstance(v, tuple) else v
                  for k, v in asdict(self).items()}
        result.update(schema="hepta.joint-ndu-risk-gate.plan.v1", rr_profile=PROFILE.specification(),
                      rr_cap_bias=str(CAP_BIAS), root_sample_bounds=[str(ROOT_LOWER), str(ROOT_UPPER)],
                      difference_bounds=[str(-DIFFERENCE_WIDTH), str(DIFFERENCE_WIDTH)],
                      ndu_null="E[D]+B_new+tau>=0", risk_null="R_candidate>=rho",
                      global_inverse_objective="E_X W_candidate(X) with one frozen input law; alternatively one fixed X",
                      does_not_estimate_mean_of_conditional_utilities=True,
                      look_alpha_spending="none; Ville crossing with fixed candidate spending",
                      maximum_outputs_per_completed_block=1000, maximum_core_per_completed_block=1240)
        return result


class Capital:
    """An exact fixed positive mixture, rounded DOWN on a dyadic grid."""
    def __init__(self, upper, fractions, weights, bits):
        require(type(bits) is int and 1 <= bits <= 256, "Invalid dyadic capital precision")
        self.upper, self.scale = rational(upper), 1 << bits
        require(self.upper > 0, "A positive deterministic null-increment upper bound is required")
        fractions = tuple(map(rational, fractions))
        self.weights = tuple(map(rational, weights))
        require(fractions and len(fractions) == len(self.weights) and min(fractions) >= 0
                and max(fractions) <= 1 and max(fractions) > 0 and min(self.weights) > 0
                and sum(self.weights) == 1, "Unregistered nonnegative betting mixture")
        self.lambdas = tuple(x / self.upper for x in fractions)
        self.values = [self.scale] * len(self.lambdas)
        self.count = 0

    def advance(self, increment_upper):
        increment_upper = rational(increment_upper)
        require(increment_upper <= self.upper, "A null increment exceeded the frozen bound")
        following = []
        for value, bet in zip(self.values, self.lambdas, strict=True):
            factor = 1 - bet * increment_upper
            require(factor >= 0, "Negative betting factor")
            following.append(value * factor.numerator // factor.denominator)
        self.values, self.count = following, self.count + 1

    def value(self):
        return sum(w * value for w, value in zip(self.weights, self.values, strict=True)) / self.scale

    def crossed(self, alpha):
        return self.value() >= 1 / rational(alpha)

    def json(self):
        return {"blocks": self.count, "lambdas": list(map(str, self.lambdas)),
                "component_lower": [str(F(v, self.scale)) for v in self.values],
                "mixture_lower": str(self.value()), "rounding": "upper increment, downward exact dyadic capital"}


@dataclass(frozen=True)
class RootRecord:
    root_id: str
    model_sha256: str
    public_sha256: str
    target_law_sha256: str
    ndu_objective_sha256: str
    generation_contract_sha256: str
    profile_sha256: str
    shape: dict
    inverse_interval: Interval
    designated_first_output: object
    designated_first_address: tuple
    complete_delivery_receipt_sha256: str
    complete_root_receipt_sha256: str


@dataclass(frozen=True)
class Block:
    bindings: Bindings
    issued_case_sha256: str
    public_sha256: str
    incumbent_roots: tuple
    candidate_roots: tuple
    targets: tuple
    target_weights: tuple
    role: str = "fit_qualification"


def fresh_case(freeze_sha256, index):
    """Only called after FREEZE is durably written by run_joint_gate.

Four root stream pairs use fresh independent OS seeds; corresponding old/new
roots may couple by CRN. The complete auxiliary stream is separate from model
streams. Public hash-derived deterministic seeds alone are not a proof of IID.
"""
    return {"freeze_sha256": freeze_sha256, "block_index": index, "input_seed": secrets.randbits(256),
            "root_streams": [{"index": i, "auxiliary_seed": secrets.randbits(256),
                              "core_seed": secrets.randbits(256), "emission_seed": secrets.randbits(256)}
                             for i in range(4)]}


def root_id(case, arm, index):
    return digest({"case_sha256": digest(case), "arm": arm, "root_index": index})


def evaluate_block(plan, proposal, case, block, kernel):
    require(isinstance(block, Block) and block.bindings == proposal.bindings
            and block.issued_case_sha256 == digest(case) and sha(block.public_sha256)
            and block.role == plan.role, "Block does not bind to the frozen proposal/fresh issue")
    total_outputs = total_core = 0
    means, outputs = {}, {}
    for arm, roots, model in (("incumbent", block.incumbent_roots, proposal.bindings.incumbent_model_sha256),
                              ("candidate", block.candidate_roots, proposal.bindings.candidate_model_sha256)):
        require(len(roots) == 4, "Four independent complete RR roots per model are required")
        mean, selected = Interval.point(0), []
        for index, record in enumerate(roots):
            require(isinstance(record, RootRecord) and record.root_id == root_id(case, arm, index)
                    and record.model_sha256 == model and record.public_sha256 == block.public_sha256
                    and record.target_law_sha256 == proposal.bindings.target_law_sha256
                    and record.ndu_objective_sha256 == proposal.bindings.ndu_objective_sha256
                    and record.generation_contract_sha256 == proposal.bindings.generation_contract_sha256
                    and record.profile_sha256 == proposal.bindings.rr_profile_sha256
                    and record.designated_first_address == (0, 0, 0)
                    and sha(record.complete_delivery_receipt_sha256) and sha(record.complete_root_receipt_sha256),
                    "A root, complete first path, objective or target receipt changed")
            require(isinstance(record.inverse_interval, Interval)
                    and ROOT_LOWER <= record.inverse_interval.lower <= record.inverse_interval.upper <= ROOT_UPPER,
                    "Registered RR inverse interval missing or outside its deterministic sample bounds")
            counts = validate_shape(record.shape, PROFILE)
            total_outputs += counts["leaf_callbacks"]
            total_core += counts["core_callbacks"]
            mean = mean + record.inverse_interval.scale(F(1, 4))
            selected.append(record.designated_first_output)
        means[arm], outputs[arm] = mean, selected
    difference = (means["candidate"] - means["incumbent"]).intersect(-DIFFERENCE_WIDTH, DIFFERENCE_WIDTH)
    risk, risk_receipt = four_particle_risk(outputs["candidate"], block.targets, block.target_weights, kernel)
    qq = Interval(**risk_receipt["target_target"])
    require(qq.upper <= plan.uniform_QQ_upper, "Observed QQ enclosure exceeded the frozen population-uniform bound")
    risk = risk.intersect(F(-1, 4), 1 + plan.uniform_QQ_upper)
    require(8 <= total_outputs <= 1000 and 24 <= total_core <= 1240, "Registered complete RR population/count mismatch")
    return difference, risk, {"difference": difference.json(), "candidate_proper_risk": risk.json(),
                            "risk_arithmetic": risk_receipt, "same_public_sha256": block.public_sha256,
                            "completed_rr_roots": 8, "designated_complete_risk_paths": 4,
                            "shape_declared_complete_outputs": total_outputs, "shape_declared_core": total_core,
                            "independent_input_blocks": 1, "freshness_and_kernel_totality_not_proved_by_hashes": True}


def reserve_candidate(directory, plan, proposal):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    family = root / "FAMILY.json"
    fixed_context = {name: value for name, value in asdict(proposal.bindings).items()
                     if name not in {"incumbent_model_sha256", "candidate_model_sha256"}}
    family_contents = {"plan": plan.json(), "fixed_scientific_context": fixed_context}
    try:
        write(family, family_contents)
    except FileExistsError:
        require(json.loads(family.read_text()) == family_contents, "The one-use family plan or scientific context changed")
    alpha = plan.alpha(proposal.candidate_index)
    claim = root / f"candidate-{proposal.candidate_index:09d}.json"
    write(claim, {"proposal": asdict(proposal), "plan_sha256": digest(plan.json()),
                  "alpha_candidate_ndu_risk": list(map(str, alpha)), "not_refunded_after_failure_or_exhaustion": True})
    return alpha, str(claim)


def decision_receipt(proposal, status, count, ndu, risk, alpha, freeze_sha256):
    accepted = status == "admitted_both_conditions"
    require(not accepted or (count > 0 and ndu.crossed(alpha[1]) and risk.crossed(alpha[2])),
            "Both frozen nulls must have crossed before acceptance")
    return {"schema": "hepta.joint-ndu-risk-gate.decision.v1", "status": status, "accepted": accepted,
            "bindings": asdict(proposal.bindings), "candidate_index": proposal.candidate_index,
            "selected_model_sha256": proposal.bindings.candidate_model_sha256 if accepted else proposal.bindings.incumbent_model_sha256,
            "completed_input_blocks": count, "alpha_candidate_ndu_risk": list(map(str, alpha)),
            "ndu_capital": ndu.json(), "risk_capital": risk.json(), "freeze_sha256": freeze_sha256,
            "model_mutations": 0, "TEST_used": False,
            "not_a_confidence_interval_or_global_optimality_certificate": True}


def run_joint_gate(plan, proposal, callback, kernel, output, family_directory):
    """Fresh sequential callback protocol; return a choice, never mutate a model.

This is an executable research interface. The callback must implement real
complete independent roots, actual first-path deliveries, full fixed Q and the
declared input law. Cycling through strata is not an IID input sampler.
"""
    alpha, claim = reserve_candidate(family_directory, plan, proposal)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    freeze = {"proposal": asdict(proposal), "plan": plan.json(), "alpha_candidate_ndu_risk": list(map(str, alpha)),
              "family_claim": claim, "new_draws_before_freeze": 0}
    write(output / "FREEZE.json", freeze)
    freeze_sha = digest(freeze)
    ndu = Capital(DIFFERENCE_WIDTH + CAP_BIAS + plan.minimum_ndu_improvement,
                  plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    risk = Capital(1 + plan.uniform_QQ_upper - plan.risk_cap,
                   plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    ndu_crossed = risk_crossed = False
    status, completed = "retained_budget_exhausted", 0
    try:
        for index in range(1, plan.maximum_blocks + 1):
            directory = output / f"block-{index:07d}"
            directory.mkdir()
            case = fresh_case(freeze_sha, index)
            write(directory / "ISSUED.json", case)
            block = callback(case, directory)
            difference, risk_interval, arithmetic = evaluate_block(plan, proposal, case, block, kernel)
            # Freeze a crossed process: optional stopping preserves validity and
            # prevents later numerical growth. The other null still needs data.
            if not ndu_crossed:
                ndu.advance(difference.upper + CAP_BIAS + plan.minimum_ndu_improvement)
                ndu_crossed = ndu.crossed(alpha[1])
            if not risk_crossed:
                risk.advance(risk_interval.upper - plan.risk_cap)
                risk_crossed = risk.crossed(alpha[2])
            completed += 1
            write(directory / "OBSERVATION.json", {"issued_case_sha256": digest(case), "arithmetic": arithmetic,
                  "ndu_capital": ndu.json(), "risk_capital": risk.json(),
                  "ndu_crossed": ndu_crossed, "risk_crossed": risk_crossed})
            if ndu_crossed and risk_crossed:
                status = "admitted_both_conditions"
                break
            if ((not ndu_crossed and not any(ndu.values)) or (not risk_crossed and not any(risk.values))):
                status = "retained_irrecoverable_zero_capital"
                break
    except BaseException as error:
        receipt = decision_receipt(proposal, "retained_failure", completed, ndu, risk, alpha, freeze_sha)
        receipt.update(exception=type(error).__name__, message=str(error), automatic_retry=False,
                       failed_block_is_not_a_complete_statistical_unit=True)
        write(output / "FAILURE.json", receipt)
        raise
    receipt = decision_receipt(proposal, status, completed, ndu, risk, alpha, freeze_sha)
    write(output / "DECISION.json", receipt)
    return receipt


def selected_model_if_current(receipt, current_bindings):
    """Final compare-and-swap precondition; this function performs no mutation."""
    require(isinstance(current_bindings, Bindings) and receipt["bindings"] == asdict(current_bindings),
            "Incumbent, candidate, population, kernel, target, objectives, generation contract or cap profile is stale")
    require(type(receipt["accepted"]) is bool
            and receipt["accepted"] == (receipt["status"] == "admitted_both_conditions"), "Decision status changed")
    if receipt["accepted"]:
        alpha = tuple(map(F, receipt["alpha_candidate_ndu_risk"]))
        require(F(receipt["ndu_capital"]["mixture_lower"]) >= 1 / alpha[1]
                and F(receipt["risk_capital"]["mixture_lower"]) >= 1 / alpha[2], "A required test did not cross")
    expected = current_bindings.candidate_model_sha256 if receipt["accepted"] else current_bindings.incumbent_model_sha256
    require(receipt["selected_model_sha256"] == expected, "Decision/model binding changed")
    return expected
