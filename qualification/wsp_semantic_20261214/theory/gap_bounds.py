"""Coupled missing-price completions and rigorous finite-model NDU bounds.

A completion assigns one gross and nonnegative cost to each missing source
event; Call and Put remain opposite signs of that same gross. Probabilities and
next-cell identities are never changed. These are model-identification bounds,
not deployable market-profit claims. Cash at missing events stays unidentified.
"""
from fractions import Fraction as F
from pathlib import Path
from copy import deepcopy
import argparse,hashlib,json
from pwlin import PWL,FiniteLaw,compile_model,rat,clip,constant,weighted,maximum,shifted_clip,cells,mid
from verify import legal_credit_fixture,atom


def complete(raw,gross,cost):
    out=deepcopy(raw)
    for level in out['levels']:
        for row in level.values():
            for z in row:
                if z['gap']:
                    z.update(gross=str(gross),cost=str(cost),gap=False)
    return out


def uncertainty_budget(model,radius):
    """Maximum expected root-weighted perturbation with at most two trades."""
    m=model;v={}
    for t in range(m.T,-1,-1):
        states=m.levels[min(t,m.T-1)]
        for c in states:
            for left in range(3):
                if t==m.T or left==0:v[t,c,left]=F(0);continue
                row=m.levels[t][c]
                nxt=lambda z,r:F(0)if t+1==m.T else v[t+1,z['next'],r]
                wait=sum(z['p']*nxt(z,left)for z in row)
                trade=sum(z['p']*((m.gamma**t*radius if z['gap']else F(0))+nxt(z,left-1))for z in row)
                v[t,c,left]=wait if c in m.unavailable else max(wait,trade)
    return sum(p*v[0,c,2]for c,p in m.initial.items())


def optimistic_relaxation(model):
    """Both directions +K only as an explicitly non-coupled relaxation bound."""
    m=model if isinstance(model,FiniteLaw)else FiniteLaw(model);K,G,T=m.K,m.gamma,m.T
    W={};V={};terminal=shifted_clip(0,K)
    for s in range(T-1,-1,-1):
        for t in range(T-1,s,-1):
            for c,row in m.levels[t].items():
                q=[weighted([(z['p'],terminal if t+1==T else W[s,t+1,z['next']])for z in row])]
                for a in(1,-1):
                    q.append(weighted([(z['p'],shifted_clip(G**(t-s)*(K if z['gap']else clip(m.payment(z,a),-K,K)),K))for z in row]))
                W[s,t,c]=q[0]if c in m.unavailable else maximum(q)
    for t in range(T-1,-1,-1):
        for c,row in m.levels[t].items():
            q=[G*sum(z['p']*(F(0)if t+1==T else V[t+1,z['next']])for z in row)]
            for a in(1,-1):
                q.append(sum(z['p']*(K if z['gap']else(terminal if t+1==T else W[t,t+1,z['next']])(m.payment(z,a)))for z in row))
            V[t,c]=q[0]if c in m.unavailable else max(q)
    return sum(p*V[0,c]for c,p in m.initial.items())


def coupled_bound(raw):
    m=FiniteLaw(raw);K,G=m.K,m.gamma
    assert m.objective in('preclipped_cash_instant','raw_cash_before_outer_clip')
    D=K if m.objective=='preclipped_cash_instant'else K*(1+G)
    extent=D+m.fee;radius=min(2*K,extent)
    center=compile_model(complete(raw,F(0),F(0))).value
    # Cost >= D makes both directions maximally bad for every remaining use.
    minimum=compile_model(complete(raw,F(0),D)).value
    old=compile_model(m).value
    plus=compile_model(complete(raw,extent,F(0))).value
    minus=compile_model(complete(raw,-extent,F(0))).value
    exposure=uncertainty_budget(m,radius)
    rectangular=optimistic_relaxation(m)
    upper=min(K,center+exposure,rectangular)
    feasible_max=max(center,plus,minus)
    assert old<=minimum<=feasible_max<=upper
    return dict(objective=m.objective,legacy_terminate_gap_lower=str(old),
        minimum_over_gross_and_nonnegative_unknown_cost=str(minimum),minimum_decimal=float(minimum),
        feasible_completion_maximum_lower_bound=str(feasible_max),feasible_completion_maximum_lower_bound_decimal=float(feasible_max),
        coupled_sensitivity_upper=str(center+exposure),coupled_sensitivity_upper_decimal=float(center+exposure),
        uncoupled_rectangular_upper=str(rectangular),uncoupled_rectangular_upper_decimal=float(rectangular),
        best_proved_supremum_upper=str(upper),best_proved_supremum_upper_decimal=float(upper),
        consistent_completions=dict(zero_gross_cost0=str(center),all_positive_gross_cost0=str(plus),all_negative_gross_cost0=str(minus)),
        gross_compact_halfwidth=str(extent),two_trade_sensitivity_budget=str(exposure),
        assumptions=['fixed probabilities and joint next cells','one common gross per source event for both directions',
            'unknown spread cost nonnegative with no finite upper bound','completion reveals settlement before the next decision',
            'unknown cash not bounded or imputed'],
        scope='bounds on optima of finite law completions; rectangular upper is a relaxation, not a single realizable law')


def clipped(f,K):
    knots=list(f.knots)
    for lo,hi in cells(f.knots):
        m,b=f.line(mid(lo,hi))
        if m:
            for target in(-K,K):
                x=(target-b)/m
                if(lo is None or lo<x)and(hi is None or x<hi):knots.append(x)
    knots=sorted(set(knots));lines=[]
    for lo,hi in cells(knots):
        x=mid(lo,hi);m,b=f.line(x);v=m*x+b
        lines.append((F(0),-K)if v<-K else(F(0),K)if v>K else(m,b))
    return PWL.compress(knots,lines)


def single_unknown_example():
    raw=legal_credit_fixture();raw['objective']='preclipped_cash_instant'
    raw['levels'][1]['0']=[atom('8/125','399/100','1/100',0),atom('92/125','-3/10','1/100',0),atom('1/5',0,'1/100',0,True)]
    m=FiniteLaw(raw);K,G=m.K,m.gamma;cost=F(1,100)
    def payment(z,action):
        if z['gap']:return clipped(PWL((),((F(action),-cost),)),K)
        return constant(clip(m.payment(z,action),-K,K))
    last=m.levels[1][0]
    qlast=[constant(0)]+[weighted([(z['p'],payment(z,a))for z in last])for a in(1,-1)]
    first=[weighted([(G,maximum(qlast))])]
    for a0 in(1,-1):
        continuation=[]
        for z0 in m.levels[0][0]:
            a=m.payment(z0,a0)
            q=[constant(clip(a,-K,K))]
            for a1 in(1,-1):
                q.append(weighted([(z['p'],clipped(weighted([(1,constant(a)),(G,payment(z,a1))]),K))for z in last]))
            continuation.append((z0['p'],maximum(q)))
        first.append(weighted(continuation))
    value=maximum(first);D=K+cost;points=sorted({-D,D}|{x for x in value.knots if-D<x<D})
    xbest=max(points,key=value);xworst=min(points,key=value)
    verify=points+[(a+b)/2 for a,b in zip(points,points[1:])]
    for g in verify:
        fixed=complete(raw,g,cost)
        assert compile_model(fixed).value==value(g)
    relaxed=optimistic_relaxation(m)
    assert value(xbest)<relaxed
    return dict(objective=m.objective,scope='one unknown common gross with fixed cost 0.01; exact full two-slot control',
        exact_identification_minimum=str(value(xworst)),exact_identification_maximum=str(value(xbest)),
        maximizing_gross=str(xbest),minimizing_gross=str(xworst),gross_halfwidth=str(D),
        uncoupled_both_plus_K_upper=str(relaxed),strict_relaxation_gap=str(relaxed-value(xbest)),
        exact_points_checked=len(verify),knots=len(value.knots),law=raw)


def main():
    p=argparse.ArgumentParser();p.add_argument('--audit',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args()
    if a.audit:
        blob=a.audit.read_bytes();obj=json.loads(blob);rows=[]
        for name in('selected','original','drift'):
            row=coupled_bound(obj[name+'_model']);row['name']=name;rows.append(row)
            print(json.dumps({k:v for k,v in row.items()if k not in('assumptions','consistent_completions')},ensure_ascii=False),flush=True)
        out=dict(source_sha256=hashlib.sha256(blob).hexdigest(),models=rows)
    else:
        out=single_unknown_example();print(json.dumps({k:v for k,v in out.items()if k!='law'},indent=2))
    (a.output or Path(__file__).with_suffix('.json')).write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':main()
