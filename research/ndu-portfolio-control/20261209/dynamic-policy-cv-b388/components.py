"""Exact finite stopped-policy and conditional Gaussian-polynomial witnesses.

No Torch, neural model, random draw, file delivery or optimizer is used here.
The two Gaussian points integrate the relevant degree-three polynomials exactly;
they are not a claim about the full model's nonpolynomial Gaussian integral.
"""

from fractions import Fraction as F
import itertools
import json
from pathlib import Path

from fixed_family import select_complete_fit, words


class Dual:
    def __init__(self,value,derivative=(0,0,0)):
        self.value=F(value)
        self.derivative=tuple(F(x) for x in derivative)

    def __add__(self,other):
        other=other if isinstance(other,Dual) else Dual(other)
        return Dual(self.value+other.value,[a+b for a,b in zip(self.derivative,other.derivative,strict=True)])

    __radd__=__add__

    def __neg__(self):
        return Dual(-self.value,[-x for x in self.derivative])

    def __sub__(self,other):
        return self+-other if isinstance(other,Dual) else self+Dual(-other)

    def __rsub__(self,other):
        return -self+other

    def __mul__(self,other):
        other=other if isinstance(other,Dual) else Dual(other)
        return Dual(self.value*other.value,[a*other.value+self.value*b for a,b in zip(self.derivative,other.derivative,strict=True)])

    __rmul__=__mul__

    def __truediv__(self,other):
        other=other if isinstance(other,Dual) else Dual(other)
        return Dual(self.value/other.value,[(a*other.value-self.value*b)/(other.value**2)
                                          for a,b in zip(self.derivative,other.derivative,strict=True)])


def score(p):
    return tuple(x/p.value for x in p.derivative)


def plus(*values):
    return tuple(sum(v[i] for v in values) for i in range(3))


def scale(value,vector):
    return tuple(value*x for x in vector)


def law(point):
    alpha,beta,eta=[Dual(x,[int(j==i) for j in range(3)]) for i,x in enumerate(point)]
    first=F(1,4)+alpha/8
    event=F(2,5)+beta/10
    result=[{"probability":1-first,"actor_score":score(1-first),"core_score":(F(0),)*3,
             "stopping_score":score(1-first),"actor_without_state_score":score(1-first),
             "terminal":4,"service":65,"mean":alpha+eta,"mean_scale":1+eta/8}]
    for hit in (0,1):
        core=event if hit else 1-event
        # beta enters the realized continuation state and therefore the actor.
        state=beta*(1+F(hit,2))+eta/10
        refine=F(1,4)+alpha/12+state/8
        detached_refine=Dual(refine.value,(F(1,12),F(0),F(0)))
        for action in (0,1):
            chosen=refine if action else 1-refine
            detached_chosen=detached_refine if action else 1-detached_refine
            result.append({"probability":first*core*chosen,
                           "actor_score":plus(score(first),score(chosen)),"core_score":score(core),
                           "stopping_score":score(chosen) if action==0 else (F(0),)*3,
                           "actor_without_state_score":plus(score(first),score(detached_chosen)),
                           "terminal":hit+2*action,"service":105+25*action,
                           "mean":alpha+state+eta*action,"mean_scale":1+eta/8})
    assert sum(r["probability"].value for r in result)==1
    assert sum((r["probability"] for r in result),Dual(0)).derivative==(0,0,0)
    assert all(0<r["probability"].value<1 for r in result)
    for r in result:
        assert plus(r["actor_score"],r["core_score"])==score(r["probability"])
    return result


def kernel(a,b):
    return F(1) if a==b else F(1,4)


def proxy_kernel(a,b):
    return F(1,1+(a-b)**2)


def target_mean(y,fun=kernel):
    return F(2,5)*fun(y,0)+F(3,5)*fun(y,3)


def finite_stopped_check(point):
    outcomes=law(point)
    expected=Dual(0)
    for a in outcomes:
        expected-=2*a["probability"]*target_mean(a["terminal"])
        for b in outcomes:
            expected+=a["probability"]*b["probability"]*kernel(a["terminal"],b["terminal"])
    raw=cv=omit_actor=detach_state=omit_stop=own_baseline=(F(0),)*3
    total_mass=F(0)
    for indices in itertools.product(range(len(outcomes)),repeat=4):
        rows=[outcomes[i] for i in indices]
        weight=F(1)
        for row in rows:weight*=row["probability"].value
        total_mass+=weight
        for i,row in enumerate(rows):
            others=[j for j in range(4) if j!=i]
            coefficient=sum(kernel(row["terminal"],rows[j]["terminal"]) for j in others)/6-target_mean(row["terminal"])/2
            other_pairs=sum(proxy_kernel(rows[j]["terminal"],rows[k]["terminal"])
                            for j in others for k in others if j<k)/3
            other_targets=sum(target_mean(rows[j]["terminal"],proxy_kernel) for j in others)/3
            baseline=(other_pairs-other_targets)/2
            whole=plus(row["actor_score"],row["core_score"])
            raw=plus(raw,scale(weight*coefficient,whole))
            cv=plus(cv,scale(weight*(coefficient-baseline),whole))
            omit_actor=plus(omit_actor,scale(weight*coefficient,row["core_score"]))
            detach_state=plus(detach_state,scale(weight*coefficient,plus(row["actor_without_state_score"],row["core_score"])))
            omit_stop=plus(omit_stop,scale(weight*coefficient,plus(whole,scale(-1,row["stopping_score"]))))
            own_baseline=plus(own_baseline,scale(weight*(coefficient-coefficient),whole))
    assert total_mass==1 and raw==cv==expected.derivative
    assert all(v!=raw for v in (omit_actor,detach_state,omit_stop,own_baseline))
    cost=sum((r["probability"]*r["service"] for r in outcomes),Dual(0))
    cost_score=(F(0),)*3
    conditional_cv=(F(0),)*3
    omitted_fixed=(F(0),)*3
    wrongful_prefix_subtraction=(F(0),)*3
    sigma=F(1,10)
    for row in outcomes:
        cost_score=plus(cost_score,scale(row["probability"].value*row["service"],score(row["probability"])))
        mean,amplitude=row["mean"],row["mean_scale"]
        local=(F(0),)*3
        for innovation in (-sigma,sigma):
            y=mean.value+innovation
            c=amplitude.value*y*y
            transport=scale(2*amplitude.value*y,mean.derivative)
            gaussian_score=scale(innovation/(sigma*sigma),mean.derivative)
            correction=plus(transport,scale(-c,gaussian_score))
            local=plus(local,scale(F(1,2),correction))
            omitted_fixed=plus(omitted_fixed,scale(row["probability"].value/2,plus(correction,scale(y*y,amplitude.derivative))))
            wrongful_prefix_subtraction=plus(wrongful_prefix_subtraction,
                                             scale(-row["probability"].value*c/2,score(row["probability"])))
        assert local==(0,0,0)
        conditional_cv=plus(conditional_cv,scale(row["probability"].value,local))
    assert conditional_cv==(0,0,0) and cost_score==cost.derivative
    assert omitted_fixed!=(0,0,0) and wrongful_prefix_subtraction!=(0,0,0)
    return {"point":[str(x) for x in point],"stopped_paths":5,"four_particle_worlds":625,
            "exact_proper_risk_gradient":[str(x) for x in raw],
            "full_prefix_zero_mean_leave_own_out":True,
            "cost_gradient":[str(x) for x in cost_score],
            "omitted_actor_bias":[str(a-b) for a,b in zip(omit_actor,raw,strict=True)],
            "detached_generator_actor_state_bias":[str(a-b) for a,b in zip(detach_state,raw,strict=True)],
            "omitted_STOP_score_bias":[str(a-b) for a,b in zip(omit_stop,raw,strict=True)],
            "own_path_baseline_bias":[str(a-b) for a,b in zip(own_baseline,raw,strict=True)],
            "conditional_Gaussian_polynomial_CV_exact_zero":True,
            "omitted_proxy_fixed_derivative_bias":[str(x) for x in omitted_fixed],
            "wrongly_subtracted_proxy_from_prefix_bias":[str(x) for x in wrongful_prefix_subtraction]}


def run(output):
    points=[(F(1,5),F(-1,3),F(1,7)),(F(-1,4),F(2,5),F(-1,6))]
    cases=[finite_stopped_check(point) for point in points]
    populations={str(budget):words(budget,3) for budget in (65,115,190)}
    assert len(populations["65"])==1 and len(populations["190"])==247
    for budget,candidates in populations.items():
        assert len({tuple(c["actions"]) for c in candidates})==len(candidates)
        assert all(c["actions"][-1]=="stop" and c["service_credits"]<=int(budget) for c in candidates)
        rows=[{"actions":c["actions"],"case_id":case,"role":"FIT","complete_particle_paths":4,
               "complete_media_files":16,"joint_risk":float(index)}
              for index,c in enumerate(candidates) for case in ("fit-a","fit-b")]
        assert select_complete_fit(rows,int(budget),["fit-a","fit-b"])["selected_index"]==0
        for bad in (rows[:-1],[{**rows[0],"role":"TEST"},*rows[1:]]):
            try:select_complete_fit(bad,int(budget),["fit-a","fit-b"])
            except ValueError:pass
            else:raise AssertionError("Incomplete or TEST-dependent baseline accepted")
    result={"status":"passed","finite_policy_cases":cases,"fixed_family_counts":{k:len(v) for k,v in populations.items()},
            "exact_four_particle_worlds":1250,"negative_controls_per_point":6,
            "neural_calls":0,"optimizer_updates":0,"random_draws":0,
            "whole_Hepta_law_or_floating_program_unbiasedness_empirically_proved":False}
    with Path(output).open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True);handle.write("\n")
    return result


if __name__=="__main__":
    import sys
    run(sys.argv[1])
