"""Independent exhaustive-policy LP check for the cash-constrained oracle."""
from fractions import Fraction as F
from itertools import product,combinations
from pathlib import Path
import json,random
from pwlin import FiniteLaw,nested,rat
from verify import atom
from cash_constraint import solve_constraint,counterexample


def enumerate_policies(raw):
    m=FiniteLaw(raw);assert m.T==2 and m.initial=={0:F(1)}
    result=set()
    for first_action in(0,1,-1):
        first=m.levels[0][0]
        def key(z):return z['next'],None if first_action==0 else m.payment(z,first_action)
        keys=list(dict.fromkeys(key(z)for z in first))
        for chosen in product((0,1,-1),repeat=len(keys)):
            last=dict(zip(keys,chosen,strict=True));utility=cash=F(0)
            for z in first:
                first_instant=m.payment(z,first_action)if first_action else F(0)
                first_cash=first_action*z['gross']-z['cost']-m.fee if first_action else F(0)
                second_action=last[key(z)]
                for end in m.levels[1][z['next']]:
                    second_instant=m.payment(end,second_action)if second_action else F(0)
                    second_cash=second_action*end['gross']-end['cost']-m.fee if second_action else F(0)
                    weight=z['p']*end['p']
                    utility+=weight*nested([first_instant,second_instant],m.gamma,m.K)
                    cash+=weight*(first_cash+second_cash)
            result.add((utility,cash))
    return result


def exhaustive_lp(policies,floor):
    values=[u for u,c in policies if c>=floor]
    for (u,c),(v,d)in combinations(policies,2):
        if c==d:continue
        p=(floor-d)/(c-d)
        if 0<=p<=1:values.append(p*u+(1-p)*v)
    return max(values)if values else None


def main():
    rng=random.Random(181216);examples=[counterexample()]
    examples.append(dict(objective='preclipped_cash_instant',K='4',gamma='15/16',fee='0',initial={'0':'1'},unavailable=[],levels=[
        {'0':[atom('1/3',a,0,0)for a in(2,3,4)]},
        {'0':[atom('3/5','39/10','1/10',0),atom('2/5','-39/10','1/10',0)]}]))
    for i in range(36):
        p=F(rng.randint(1,3),4);q=F(rng.randint(1,3),4)
        level0={'0':[atom('1/3',F(rng.randint(-16,16),4),F(rng.randint(0,4),10),0),atom('2/3',F(rng.randint(-16,16),4),F(rng.randint(0,4),10),1)]}
        level1={str(c):[atom(v,F(rng.randint(-16,16),4),F(rng.randint(0,4),10),0)for v in(pr,1-pr)]for c,pr in enumerate((p,q))}
        examples.append(dict(objective='preclipped_cash_instant',K='4',gamma='15/16',fee='1/10',initial={'0':'1'},unavailable=[],levels=[level0,level1]))
    rows=[];count=0;most=0;mixtures=0;infeasible=0;oraclecalls=0
    for i,raw in enumerate(examples):
        policies=enumerate_policies(raw);cash=[c for u,c in policies]
        best_u=max(u for u,c in policies);best_c=max(c for u,c in policies if u==best_u)
        floors=sorted({F(0),(min(cash)+max(cash))/2,max(cash)/2,max(cash)+F(1,10)}|{best_c+p*(max(cash)-best_c)for p in(F(1,10),F(1,2),F(9,10))})
        for floor in floors:
            truth=exhaustive_lp(policies,floor);got=solve_constraint(raw,floor)
            if truth is None:assert got['status']=='infeasible';infeasible+=1
            else:
                assert got['status']=='exact_optimum'
                assert rat(got['constrained_utility'])==rat(got['dual_upper_bound'])==truth
                assert rat(got['constrained_cash'])>=floor
                mixtures+=len(got['mixture'])==2
            most=max(most,len(policies));oraclecalls=max(oraclecalls,got['oracle_calls']);count+=1
        rows.append(dict(example=i,distinct_performance_pairs=len(policies)))
    out=dict(models=len(examples),constraint_checks=count,max_distinct_performance_pairs=most,two_policy_mixtures=mixtures,
        infeasible_constraints=infeasible,max_bellman_oracle_calls=oraclecalls,all_exact_matches=True,examples=rows)
    Path(__file__).with_suffix('.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items()if k!='examples'},indent=2))


if __name__=='__main__':main()
