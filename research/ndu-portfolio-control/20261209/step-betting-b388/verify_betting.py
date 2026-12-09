"""Exact finite checks of the betting proof, rounding and one-use protocol."""

from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import tempfile

from base_admission import Proposal
from betting import BettingPlan,BettingCapital,reserve_candidate
from proper_kernel import Interval


def plan(bets=(F(1),),weights=(F(1),),tau=F(0),bits=64):
    return BettingPlan(F(1,20),tau,bets,weights,64,maximum_candidates=1,capital_bits=bits)


def one_step_supermartingales():
    cases=[]
    for tau in (F(0),F(1,2),F(2)):
        p=(3-tau)/6
        for fraction in (F(0),F(1,16),F(1,2),F(1)):
            bet=fraction/(3+tau)
            factors=(1-bet*(-3+tau),1-bet*(3+tau))
            expectation=(1-p)*factors[0]+p*factors[1]
            assert min(factors)>=0 and expectation==1
            for q in (1,2**32+1,2**64):
                rounded=[q*f.numerator//f.denominator for f in factors]
                assert (1-p)*rounded[0]+p*rounded[1] <= q
            cases.append({"tau":str(tau),"fraction":str(fraction),"fair_null_factor_mean":str(expectation)})
    return {"exact_cases":len(cases),"all_factor_means_one":True,"downward_capital_means_at_most_initial":True}


def pathwise_rounding():
    configuration=plan((F(1),F(1,2),F(1,4)),(F(1,3),)*3,tau=F(1,5),bits=8)
    tested=0
    for world in itertools.product((F(-5,2),F(1,3)),repeat=8):
        capital=BettingCapital(configuration)
        ideal=[F(1)]*3
        for d in world:
            enclosure=Interval(d-F(1,1000),d+F(1,1000))
            capital.advance(enclosure)
            for j,bet in enumerate(configuration.lambdas):
                ideal[j]*=1-bet*(d+configuration.minimum_improvement)
                assert F(capital.capitals[j],capital.scale) <= ideal[j]
            assert capital.value() <= sum(ideal)/3
            tested+=1
    return {"worlds":256,"prefixes":tested,"capital_bits":8,
            "nonzero_interval_width":"1/500","pathwise_lower_capital_verified":True}


def exact_ville_crossing():
    alpha=F(1,20)
    rows=[]
    for bets,weights in (((F(1),),(F(1),)),
                         ((F(1),F(1,2),F(1,4),F(1,8),F(1,16)),(F(1,5),)*5)):
        configuration=plan(bets,weights)
        live={0:F(1)}
        crossing=F()
        for n in range(1,65):
            following={}
            for k,p in live.items():
                for j in (k,k+1):
                    following[j]=following.get(j,F())+p/2
            live={}
            for positives,probability in following.items():
                # Ideal fixed-bet products commute; the downward implementation
                # is already checked to be dominated pathwise.
                value=sum((weight*(1-3*bet)**positives*(1+3*bet)**(n-positives)
                           for weight,bet in zip(weights,configuration.lambdas,strict=True)),F())
                if value>=1/alpha:
                    crossing+=probability
                else:
                    live[positives]=probability
        assert crossing<=alpha
        rows.append({"components":len(bets),"every_prefix_through":64,
                     "true_mean_difference":"0","exact_crossing_probability":str(crossing),
                     "upper_alpha":str(alpha)})
    return rows


def predictable_and_mixture_counterexamples():
    # Fair D in {-3,+3}. A second-step bet based on the PREVIOUS outcome is valid.
    expected=F()
    for first,second in itertools.product((F(-3),F(3)),repeat=2):
        first_bet=F(1,6)
        second_bet=F(1,3) if first<0 else F(0)
        expected+=(1-first_bet*first)*(1-second_bet*second)/4
    assert expected==1
    # Seeing the CURRENT outcome before choosing the stake is invalid.
    cheating_mean=sum((1-(F(1,3) if d<0 else 0)*d for d in (F(-3),F(3))),F())/2
    assert cheating_mean==F(3,2)>1
    # Two fair one-step e-values on complementary events: max is not an e-value.
    e_values=((F(2),F(0)),(F(0),F(2)))
    max_mean=sum(max(v) for v in e_values)/2
    mixture_mean=sum(sum(v)/2 for v in e_values)/2
    assert max_mean==2 and mixture_mean==1
    return {"predictable_two_step_mean":str(expected),"current_outcome_adaptive_mean_invalid":str(cheating_mean),
            "posthoc_component_max_mean_invalid":str(max_mean),"predeclared_average_mean":str(mixture_mean)}


def protocol_checks():
    configuration=BettingPlan(F(1,100),F(0),(F(1),),(F(1),),100,maximum_candidates=32)
    assert configuration.candidate_alpha(1)==F(1,3200)
    assert sum(configuration.candidate_alpha(i) for i in range(1,33))==F(1,100)
    anytime=BettingPlan(F(1,100),F(0),(F(1),),(F(1),),100)
    assert sum(anytime.candidate_alpha(i) for i in range(1,101))==F(1,101)
    proposal=Proposal(1,"a"*64,"b"*64,"c"*64,"d"*64,"e"*64)
    with tempfile.TemporaryDirectory() as directory:
        reserve_candidate(directory,configuration,proposal)
        try:
            reserve_candidate(directory,configuration,proposal)
        except FileExistsError:
            duplicate=True
        else:
            raise AssertionError("Reused alpha slot")
    ruined=BettingCapital(configuration)
    ruined.advance(Interval.point(3))
    ruined.advance(Interval.point(-3))
    assert ruined.value()==0
    return {"candidate_alpha":"1/3200","finite_family_alpha":"1/100",
            "anytime_100_candidate_prefix_alpha":"1/101","duplicate_slot_rejected":duplicate,
            "lambda_max_can_be_ruined_by_one_upper_endpoint":True}


def verify():
    return {"status":"passed_exact_components","neural_calls":0,"optimizer_updates":0,
            "scientific_random_draws":0,"new_candidate_accepted":False,
            "one_step":one_step_supermartingales(),"rounding":pathwise_rounding(),
            "ville":exact_ville_crossing(),"counterexamples":predictable_and_mixture_counterexamples(),
            "protocol":protocol_checks(),
            "scope":"Finite exact proof checks and boundary counterexamples, not measured neural improvement"}


if __name__=="__main__":
    import sys
    result=verify()
    with Path(sys.argv[1]).open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True);handle.write("\n")
    print(json.dumps(result,indent=2))
