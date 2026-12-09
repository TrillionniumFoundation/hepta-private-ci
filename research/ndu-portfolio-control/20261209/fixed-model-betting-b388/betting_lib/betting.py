"""Anytime paired-risk admission using a fixed mixture of betting processes.

Only the one-sided frozen null E[D+tau] >= 0 is tested. This is not a general
confidence interval. Native risk evaluation is copied unchanged from v1.
"""

from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import traceback

from base_admission import Proposal, digest, fresh_case, write, verify_current_incumbent
from proper_kernel import Interval, evaluate_paired_block, rational


@dataclass(frozen=True)
class BettingPlan:
    family_alpha: Fraction
    minimum_improvement: Fraction
    bet_fractions: tuple
    mixture_weights: tuple
    maximum_blocks: int
    maximum_candidates: object = None
    capital_bits: int = 64
    role: str = "fit_qualification"

    def __post_init__(self):
        for name in ("family_alpha", "minimum_improvement"):
            object.__setattr__(self, name, rational(getattr(self,name)))
        for name in ("bet_fractions", "mixture_weights"):
            object.__setattr__(self, name, tuple(rational(v) for v in getattr(self,name)))
        if not 0 < self.family_alpha < 1 or not 0 <= self.minimum_improvement < 3:
            raise ValueError("Invalid alpha or improvement margin")
        if (not self.bet_fractions or len(self.bet_fractions) != len(self.mixture_weights)
                or min(self.bet_fractions) < 0 or max(self.bet_fractions) > 1
                or max(self.bet_fractions) == 0):
            raise ValueError("Preregister fractions of lambda_max in [0,1], at least one positive")
        if min(self.mixture_weights) <= 0 or sum(self.mixture_weights) != 1:
            raise ValueError("Mixture weights must be fixed positive exact probabilities")
        if type(self.maximum_blocks) is not int or self.maximum_blocks < 1:
            raise ValueError("A physical block budget is required")
        if self.maximum_candidates is not None and (
                type(self.maximum_candidates) is not int or self.maximum_candidates < 1):
            raise ValueError("Candidate ceiling must be positive or None")
        if type(self.capital_bits) is not int or not 1 <= self.capital_bits <= 256:
            raise ValueError("Choose dyadic precision before data")
        if self.role != "fit_qualification":
            raise ValueError("Formal TEST/DEV data cannot select an update")

    @property
    def lambdas(self):
        return tuple(v/(3+self.minimum_improvement) for v in self.bet_fractions)

    def candidate_alpha(self, index):
        if type(index) is not int or index < 1:
            raise ValueError("Candidate indices are one based and one use")
        if self.maximum_candidates is None:
            return self.family_alpha/(index*(index+1))
        if index > self.maximum_candidates:
            raise ValueError("Candidate alpha budget exhausted")
        return self.family_alpha/self.maximum_candidates

    def json(self):
        return {"schema":"hepta.proper-risk.betting-plan.v1", "family_alpha":str(self.family_alpha),
                "minimum_improvement":str(self.minimum_improvement),
                "bet_fractions":[str(v) for v in self.bet_fractions],
                "lambdas":[str(v) for v in self.lambdas],
                "mixture_weights":[str(v) for v in self.mixture_weights],
                "maximum_blocks":self.maximum_blocks,"maximum_candidates":self.maximum_candidates,
                "capital_bits":self.capital_bits,"role":self.role,
                "paired_difference_envelope":["-3","3"],"look_alpha_spending":"none: Ville threshold",
                "null":"E[D + minimum_improvement] >= 0"}


class BettingCapital:
    """Downward dyadic capitals dominated pathwise by the ideal mixture."""
    def __init__(self, plan):
        self.plan=plan
        self.scale=1 << plan.capital_bits
        self.capitals=[self.scale for _ in plan.lambdas]
        self.count=0

    def advance(self, difference):
        if (not isinstance(difference,Interval)
                or difference.lower < -3 or difference.upper > 3):
            raise ValueError("A qualified paired-difference enclosure in [-3,3] is required")
        shifted_upper=difference.upper+self.plan.minimum_improvement
        following=[]
        for capital,bet in zip(self.capitals,self.plan.lambdas,strict=True):
            factor=1-bet*shifted_upper
            if factor < 0:
                raise ArithmeticError("Nonnegative betting-factor contract violated")
            # Exact product then floor on the same fixed dyadic capital grid.
            following.append(capital*factor.numerator//factor.denominator)
        self.capitals=following
        self.count+=1
        return self.value()

    def value(self):
        return sum((w*capital for w,capital in zip(
            self.plan.mixture_weights,self.capitals,strict=True)),Fraction())/self.scale

    def crossed(self, alpha):
        return self.value() >= 1/rational(alpha)

    def snapshot(self):
        return {"blocks":self.count,"component_capital_lower":[str(Fraction(v,self.scale)) for v in self.capitals],
                "mixture_capital_lower":str(self.value()),"all_components_zero":all(v==0 for v in self.capitals),
                "rounding":"upper D interval, downward dyadic multiplication, exact weighted average"}


def reserve_candidate(directory,plan,proposal):
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=True)
    family=root/"FAMILY.json"
    try:
        write(family,plan.json())
    except FileExistsError:
        if json.loads(family.read_text()) != plan.json():
            raise ValueError("The retained family plan changed")
    alpha=plan.candidate_alpha(proposal.candidate_index)
    claim=root/f"candidate-{proposal.candidate_index:09d}.json"
    write(claim,{"proposal":dict(proposal.__dict__),"plan_sha256":digest(plan.json()),
                 "candidate_alpha":str(alpha),"not_refunded_after_failure_or_inconclusive":True})
    return alpha,str(claim)


def run_betting_gate(plan,proposal,evaluate_block,kernel,output,family_directory):
    """Return a statistical choice of immutable model; never mutate live state.

    The callback has the v1 actual PairedBlock interface. It must verify frozen
    model/objective/population identities, deliver all eight physical outputs,
    and read only the declared fixed external FIT/qualification Q. This version
    requires fresh IID single inputs. A weighted whole-stratum block needs its
    own registered aggregator and physical accounting; looping through distinct
    strata is not an IID input sampler.
    """
    alpha,claim=reserve_candidate(family_directory,plan,proposal)
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    frozen={"schema":"hepta.proper-risk.step-betting.v1","plan":plan.json(),
            "proposal":dict(proposal.__dict__),"candidate_alpha":str(alpha),
            "family_alpha_claim":claim,"new_draws_before_freeze":0,
            "threshold":str(1/alpha),"not_a_general_confidence_interval":True}
    write(output/"FREEZE.json",frozen)
    frozen_sha=digest(frozen)
    capital=BettingCapital(plan)
    decision,selected="retained_inconclusive",proposal.incumbent_model_sha256
    try:
        for index in range(1,plan.maximum_blocks+1):
            directory=output/f"block-{index:07d}"
            directory.mkdir()
            case=fresh_case(frozen_sha,index)
            write(directory/"ISSUED.json",case)
            block=evaluate_block(case,directory)
            if (block.incumbent_model_sha256 != proposal.incumbent_model_sha256
                    or block.candidate_model_sha256 != proposal.candidate_model_sha256
                    or block.population_sha256 != proposal.population_sha256
                    or block.objective_sha256 != proposal.objective_sha256):
                raise ValueError("Frozen model, objective or population identity changed")
            difference,arithmetic=evaluate_paired_block(block,kernel)
            capital.advance(difference)
            write(directory/"OBSERVATION.json",{"case_sha256":digest(case),
                  "public_sha256":block.incumbent_public_sha256,"arithmetic":arithmetic,
                  "delivery_evidence":block.evidence,"betting":capital.snapshot()})
            if capital.crossed(alpha):
                decision,selected="admitted_by_betting_evidence",proposal.candidate_model_sha256
                break
            if all(v==0 for v in capital.capitals):
                decision="retained_zero_capital"
                break
    except BaseException as error:
        write(output/"FAILURE.json",{"exception":type(error).__name__,"message":str(error),
              "traceback":traceback.format_exc(),"completed_blocks":capital.count,
              "capital":capital.snapshot(),"selected_model_sha256":proposal.incumbent_model_sha256,
              "candidate_index_consumed":proposal.candidate_index,"automatic_retry":False})
        raise
    receipt={"decision":decision,"selected_model_sha256":selected,
             "incumbent_model_sha256":proposal.incumbent_model_sha256,
             "candidate_model_sha256":proposal.candidate_model_sha256,
             "population_sha256":proposal.population_sha256,"objective_sha256":proposal.objective_sha256,
             "freeze_sha256":frozen_sha,"completed_blocks":capital.count,
             "candidate_alpha":str(alpha),"threshold":str(1/alpha),"capital":capital.snapshot(),
             "candidate_index_consumed":proposal.candidate_index,
             "delivery_paths_for_completed_blocks":8*capital.count,
             "planned_core_transitions_for_completed_blocks":24*capital.count,
             "parent_logical_credits_expected":1480*capital.count,
             "model_mutations_by_gate":0,"formal_test_used":False,
             "not_a_general_confidence_interval":True,
             "scope":"one-sided frozen-candidate risk test on the declared population; no production authority"}
    write(output/"DECISION.json",receipt)
    return receipt
