#!/usr/bin/env python3
"""Small exact rational witnesses; the general theorems are proved in the document."""
import argparse,hashlib,itertools,json,platform,time
from decimal import Decimal,localcontext
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

def utility(q): return F(11,20)*q+F(9,20)*q**4

def quality(satisfied,clauses): return F(1,10)+F(9,10)*F(satisfied,clauses)

def satisfied_count(formula,assignment):
    return sum(any(bool(assignment[abs(literal)-1])==(literal>0) for literal in clause) for clause in formula)

def solve(n,formula):
    if n<1 or len(formula)<2 or any(abs(v)<1 or abs(v)>n for clause in formula for v in clause):
        raise ValueError("n>=1, m>=2 and in-range literals required")
    m=len(formula); fee=F(1,10*n); stop=utility(F(1,10)); policy={}
    @lru_cache(None)
    def bellman(prefix):
        if len(prefix)==n: return utility(quality(satisfied_count(formula,prefix),m))
        options=(stop,bellman(prefix+(0,))-fee,bellman(prefix+(1,))-fee)
        best=max(options); policy[str(prefix)]=options.index(best)-1
        return best
    value=bellman(())
    paths=[]
    for assignment in itertools.product((0,1),repeat=n):
        count=satisfied_count(formula,assignment)
        paths.append((assignment,count,utility(quality(count,m))-F(1,10)))
    exhaustive=max([stop-F(k,10*n) for k in range(n)]+[r[2] for r in paths])
    assert value==exhaustive
    cap=utility(F(1)-F(9,10*m)); delta=F(1)-cap
    requested_bound=F(99,200*m); stronger_bound=F(9,10*m)
    assert delta>=stronger_bound>=requested_bound
    assert cap-F(1,10)>=utility(F(11,20))-F(1,10)>stop
    sat=any(count==m for _,count,_ in paths)
    if sat: assert value==F(9,10)
    else: assert value<=F(9,10)-delta
    epsilon=F(99,800*m); threshold=F(9,10)-F(99,400*m)
    if sat: assert value-epsilon>threshold
    else: assert value+epsilon<threshold
    return dict(n=n,m=m,formula=formula,satisfiable=sat,value=value,
        maximum_satisfied=max(r[1] for r in paths),all_assignments=paths,
        root_stop=stop,full_fee=F(1,10),unsat_cap=cap-F(1,10),delta=delta,
        weak_gap_bound=requested_bound,strong_gap_bound=stronger_bound,
        value_error_budget=epsilon,classification_threshold=threshold,
        explicit_tree_states=bellman.cache_info().currsize)

def ce_decimal(values,eta,probabilities):
    eta=Decimal(eta); vv=list(map(Decimal,values)); p=list(map(Decimal,probabilities))
    assert sum(p)==1 and min(p)>=0
    if eta==0: return sum(q*v for q,v in zip(p,vv))
    return -sum(q*(-eta*v).exp() for q,v in zip(p,vv)).ln()/eta

def rational_hessian(weights,gradients,hessians,eta):
    d=len(gradients[0]); mean=[sum(w*g[k] for w,g in zip(weights,gradients)) for k in range(d)]
    return [[sum(w*h[i][j] for w,h in zip(weights,hessians))
             -eta*(sum(w*g[i]*g[j] for w,g in zip(weights,gradients))-mean[i]*mean[j])
             for j in range(d)] for i in range(d)]

def serial(value):
    if isinstance(value,F): return {"numerator":value.numerator,"denominator":value.denominator,"decimal":float(value)}
    if isinstance(value,Decimal): return str(value)
    if isinstance(value,dict): return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [serial(v) for v in value]
    return value

def main(output):
    started=time.perf_counter()
    formulas=[("sat_two_units",2,[(1,),(2,)]),
              ("unsat_two_units",1,[(1,),(-1,)]),
              ("unsat_with_dummy",3,[(1,),(-1,)]),
              ("unsat_four_units",2,[(1,),(-1,),(2,),(-2,)]),
              ("unsat_all_eight_assignments",3,[tuple(-(i+1) if bit else i+1 for i,bit in enumerate(bits))
                                             for bits in itertools.product((0,1),repeat=3)])]
    cases=[dict(name=name,**solve(n,formula)) for name,n,formula in formulas]
    gap=[]
    for m in (2,3,7,10,100,1000):
        q=F(1)-F(9,10*m); delta=F(1)-utility(q)
        factor=(F(1)-q)*(F(11,20)+F(9,20)*(1+q+q*q+q**3))
        assert delta==factor and delta>=F(9,10*m)>=F(99,200*m)
        gap.append(dict(m=m,q=q,delta=delta,factorization=factor))
    p=[F(1,2)]*2; gs=[[F(1),F(0)],[F(-1),F(0)]]; hs=[[[-F(1),F(0)],[F(0),-F(1)]]]*2
    h0=rational_hessian(p,gs,hs,F(0)); h4=rational_hessian(p,gs,hs,F(4))
    assert h0==[[-F(1),F(0)],[F(0),-F(1)]]
    # Independent closed expression: F(x,y)=-(x^2+y^2)/2-log(cosh(4x))/4.
    assert h4==[[-F(5),F(0)],[F(0),-F(1)]]
    quality_jensen=(utility(F(1,4))+utility(F(3,4)))/2-utility(F(1,2))
    assert quality_jensen>0
    with localcontext() as ctx:
        ctx.prec=90
        belief_mid=ce_decimal(["0","1"],"4",[".5",".5"])
        belief_jensen_gap=Decimal(".5")-belief_mid
        eta_values=[ce_decimal(["0","1"],e,[".5",".5"]) for e in ("2","4","6")]
        eta_jensen_gap=(eta_values[0]+eta_values[2])/2-eta_values[1]
        assert belief_jensen_gap>0 and eta_jensen_gap>0
    # m=1 invalidates the advertised early-STOP gap if an empty clause is permitted.
    m1_bound=utility(F(1,10))-F(1,10); root_stop=utility(F(1,10))
    assert root_stop>m1_bound
    witness=dict(schema="control-landscape-exact-witness-v1",complete=True,python=platform.python_version(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        rational_sat_cases=cases,exact_gap_factorizations=gap,
        hessian_at_zero=dict(weights=p,gradients=gs,hessians=hs,eta0=h0,eta4=h4,
            independent_expression="-(x*x+y*y)/2 - log(cosh(4*x))/4"),
        failed_concavity=dict(deterministic_four_quality_jensen_gap=quality_jensen,
            discrete_actions_abs_x_midpoint_gap=F(1),belief_eta4_midpoint=belief_mid,
            belief_jensen_gap=belief_jensen_gap,affine_eta_values_2_4_6=eta_values,
            affine_eta_jensen_gap=eta_jensen_gap,decimal_precision=90),
        excluded_m1_example=dict(empty_clause_full_assignment_bound=m1_bound,root_stop=root_stop),
        elapsed_seconds=time.perf_counter()-started,
        scope="Five small SAT-control instances and exact algebraic witnesses; not empirical proof of NP-hardness or P!=NP.")
    Path(output).write_text(json.dumps(serial(witness),indent=2,allow_nan=False)+"\n")
    print(json.dumps({"complete":True,"sat_cases":len(cases),"elapsed_seconds":witness["elapsed_seconds"]}))

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--output",required=True)
    main(p.parse_args().output)
