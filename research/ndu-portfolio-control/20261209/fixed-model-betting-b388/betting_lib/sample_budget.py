"""Exact downward-capital planning on constant observed paired differences."""

from fractions import Fraction as F
import json
from pathlib import Path

from betting import BettingPlan,BettingCapital
from proper_kernel import Interval


def required_blocks(improvement,tau,bets,weights):
    configuration=BettingPlan(F(1,100),tau,bets,weights,1000000,maximum_candidates=32)
    alpha=configuration.candidate_alpha(1)
    capital=BettingCapital(configuration)
    observation=Interval.point(-improvement)
    for n in range(1,configuration.maximum_blocks+1):
        capital.advance(observation)
        if capital.crossed(alpha):
            return n,capital.value()
    raise ArithmeticError("Declared mathematical planning ceiling exceeded")


def report():
    rows=[]
    for improvement,tau in ((F(1,10),F(0)),(F(1,20),F(0)),(F(1,100),F(0)),
                            (F(1,1000),F(0)),(F(1,50),F(1,100))):
        for name,bets,weights in (("single_max",(F(1),),(F(1),)),
                ("uniform_five",(F(1),F(1,2),F(1,4),F(1,8),F(1,16)),(F(1,5),)*5)):
            n,capital=required_blocks(improvement,tau,bets,weights)
            rows.append({"method":name,"observed_constant_D":str(-improvement),
                         "registered_minimum_improvement":str(tau),
                         "blocks_to_cross":n,"downward_capital_at_crossing":str(capital),
                         "complete_student_paths":8*n,"core_transitions":24*n,
                         "logical_service_credits":1480*n})
    target=next(r for r in rows if r["method"]=="single_max" and r["observed_constant_D"]=="-1/100"
                and r["registered_minimum_improvement"]=="0")
    assert target["blocks_to_cross"]==2426
    # Independent exact ideal arithmetic checks the boundary in the main example.
    assert F(301,300)**2425 < 3200 <= F(301,300)**2426
    return {"family_alpha":"1/100","maximum_candidates":32,"candidate_alpha":"1/3200",
            "ville_threshold":"3200","repeated_look_penalty":0,"rows":rows,
            "earlier_EB_same_constant_gap_example_blocks":23802,
            "planning_ratio_EB_over_single_bet":str(F(23802,2426)),
            "neural_calls":0,"optimizer_updates":0,"scientific_random_draws":0,
            "scope":"Constant observed-path scenarios, not a power or future variance guarantee"}


if __name__=="__main__":
    import sys
    result=report()
    with Path(sys.argv[1]).open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True);handle.write("\n")
    print(json.dumps(result,indent=2))
