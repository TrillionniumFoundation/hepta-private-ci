"""Exact cash-constrained NDU control on a declared finite two-right law.

Bellman optimization is a linear-objective oracle over deterministic causal
policies. A finite supporting-line search then solves the one-constraint policy
LP, including an explicit episode-level mixture when needed. No gradient or
parameter training is involved. Unknown cash at a quote gap is not imputed.
"""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import argparse,hashlib,json
from pwlin import FiniteLaw,rat,clip,compile_model
from verify import atom


@dataclass
class Policy:
    utility:F
    cash:F
    states:int
    digest:str
    utility_weight:F
    cash_weight:F
    tie:str
    decisions:tuple

    def record(self):
        return dict(utility=str(self.utility),utility_decimal=float(self.utility),cash=str(self.cash),cash_decimal=float(self.cash),
            states=self.states,policy_sha256=self.digest,utility_weight=str(self.utility_weight),cash_weight=str(self.cash_weight),tie=self.tie)


def oracle(model,utility_weight=F(1),cash_weight=F(0),tie='cash_high'):
    m=model if isinstance(model,FiniteLaw)else FiniteLaw(model)
    U,L=rat(utility_weight),rat(cash_weight)
    assert U>=0 and L>=0 and(U or L)
    assert tie in ('cash_high','cash_low','utility_high')
    actions={};G,K,T=m.gamma,m.K,m.T
    for level in m.levels:
        for c,row in level.items():
            if c not in m.unavailable:
                assert not any(z['p']and z['gap']for z in row), 'cash constraint needs cash support for quote-gap atoms'

    def preference(value):
        utility,cash=value
        second=utility if tie=='utility_high'else cash if tie=='cash_high'else-cash
        return U*utility+L*cash,second

    @lru_cache(None)
    def solve(t,c,first):
        if t==T:return(F(0)if first is None else G**first[0]*clip(first[1],-K,K)),F(0)
        values=[]
        for action in((0,)if c in m.unavailable else(0,1,-1)):
            utility=cash=F(0)
            for z in m.levels[t][c]:
                if not z['p']:continue
                if action==0:next_u,next_c=solve(t+1,z['next'],first)
                else:
                    paid=m.payment(z,action)
                    raw=action*z['gross']-z['cost']-m.fee
                    if first is None:
                        next_u,next_c=solve(t+1,z['next'],(t,paid));next_c+=raw
                    else:
                        s,a=first
                        next_u=G**s*clip(a+G**(t-s)*clip(paid,-K,K),-K,K);next_c=raw
                utility+=z['p']*next_u;cash+=z['p']*next_c
            values.append((action,(utility,cash)))
        action,value=max(values,key=lambda pair:preference(pair[1]))
        actions[t,c,first]=action
        return value

    total_u=total_c=F(0)
    for c,p in m.initial.items():
        u,cash=solve(0,c,None);total_u+=p*u;total_c+=p*cash
    rows=[dict(t=t,cell=c,first=None if first is None else[first[0],str(first[1])],action=action)for(t,c,first),action in actions.items()]
    blob=json.dumps(sorted(rows,key=lambda r:(r['t'],r['cell'],str(r['first']))),sort_keys=True,separators=(',',':')).encode()
    return Policy(total_u,total_c,solve.cache_info().currsize,hashlib.sha256(blob).hexdigest(),U,L,tie,tuple(rows))


def solve_constraint(model,cash_floor=F(0),max_oracles=128):
    m=model if isinstance(model,FiniteLaw)else FiniteLaw(model);floor=rat(cash_floor)
    compiled=compile_model(m)
    if compiled.value==0 and floor<=0:
        return dict(objective=m.objective,initial={str(c):str(p)for c,p in m.initial.items()},cash_floor=str(floor),
            scope='declared fitted NDU objective, including its pessimistic -K quote-gap rule; not a claim about unobserved market returns',
            status='exact_optimum',ndu_only=dict(utility='0',cash='0',policy='always_wait'),constrained_utility='0',constrained_cash='0',
            dual_lambda='0',dual_upper_bound='0',oracle_calls=0,mixture=[dict(probability='1',policy='always_wait')],
            proof='unconstrained declared NDU upper bound is zero; always_wait has utility and cash zero, hence attains the constrained bound',
            missing_cash_support=any(z['gap']and z['p']for level in m.levels for c,row in level.items()if c not in m.unavailable for z in row))
    if any(z['gap']and z['p']for level in m.levels for c,row in level.items()if c not in m.unavailable for z in row):
        return dict(status='not_identified_missing_cash_support',objective=m.objective,cash_floor=str(floor),
            reason='cash constraint needs cash support for quote-gap atoms; NDU clipping does not bound raw cash',
            declared_ndu_upper_bound=str(compiled.value))
    best=oracle(m);assert best.utility==compiled.value
    report=dict(objective=m.objective,initial={str(c):str(p)for c,p in m.initial.items()},cash_floor=str(floor),
        scope='declared finite fitted law only; this is not an out-of-sample profitability claim',ndu_only=best.record(),oracle_calls=1)
    if best.cash>=floor:
        report.update(status='exact_optimum',constrained_utility=str(best.utility),constrained_cash=str(best.cash),dual_lambda='0',
            dual_upper_bound=str(best.utility),mixture=[dict(probability='1',policy=best.record())])
        return report
    maximum_cash=oracle(m,F(0),F(1),'utility_high');report['oracle_calls']+=1
    report['maximum_cash']=maximum_cash.record()
    if maximum_cash.cash<floor:
        report.update(status='infeasible',maximum_achievable_cash=str(maximum_cash.cash));return report
    low,high=best,maximum_cash;steps=[];seen=set()
    while report['oracle_calls']+2<=max_oracles:
        assert low.cash<floor<=high.cash
        lam=(low.utility-high.utility)/(high.cash-low.cash);assert lam>=0
        left=oracle(m,F(1),lam,'cash_low');right=oracle(m,F(1),lam,'cash_high');report['oracle_calls']+=2
        assert left.utility+lam*left.cash==right.utility+lam*right.cash
        assert left.cash<=right.cash
        upper=left.utility+lam*(left.cash-floor)
        steps.append(dict(lambda_exact=str(lam),dual_upper_bound=str(upper),cash_low=str(left.cash),cash_high=str(right.cash)))
        if left.cash<=floor<=right.cash:
            if left.cash==right.cash:
                prob=F(1);utility=left.utility;cash=left.cash
                mix=[dict(probability='1',policy=left.record())]
            else:
                prob=(right.cash-floor)/(right.cash-left.cash)
                utility=prob*left.utility+(1-prob)*right.utility;cash=prob*left.cash+(1-prob)*right.cash
                mix=[dict(probability=str(p),policy=policy.record())for p,policy in[(prob,left),(1-prob,right)]if p]
            assert utility==upper and cash>=floor
            report.update(status='exact_optimum',constrained_utility=str(utility),constrained_cash=str(cash),dual_lambda=str(lam),
                dual_upper_bound=str(upper),mixture=mix,search=steps)
            return report
        update=right if right.cash<floor else left
        signature=(update.utility,update.cash)
        assert signature not in seen,'supporting-line search failed to progress'
        seen.add(signature)
        if right.cash<floor:low=right
        else:high=left
    report.update(status='incomplete_budget',feasible_lower_bound=str(high.utility),dual_upper_bound=steps[-1]['dual_upper_bound']if steps else None,search=steps)
    return report


def counterexample(cost=F(1,10)):
    cost=rat(cost);assert 0<cost<F(4)
    row=[atom('1/2',4-cost,cost,0),atom('1/2',-(4-cost),cost,0)]
    return dict(objective='bounded_instant',K='4',gamma='15/16',fee='0',initial={'0':'1'},unavailable=[],levels=[{'0':row},{'0':row}])


def mean_cash_upper(model):
    m=model if isinstance(model,FiniteLaw)else FiniteLaw(model)
    values=[]
    for t,level in enumerate(m.levels):
        for c,row in level.items():
            if c in m.unavailable:continue
            if any(z['gap']and z['p']for z in row):return None
            for action in (1,-1):
                value=sum(z['p']*(action*z['gross']-z['cost']-m.fee)for z in row)
                values.append((value,t,c,action))
    if not values:return dict(max_conditional_trade_mean='0',positive_cost_margin=None)
    v,t,c,a=max(values)
    return dict(max_conditional_trade_mean=str(v),witness=dict(t=t,cell=c,action=a),positive_cost_margin=str(-v)if v<0 else None)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--audit',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();out={}
    if args.audit:
        obj=json.loads(args.audit.read_bytes());out['source_sha256']=hashlib.sha256(args.audit.read_bytes()).hexdigest()
        items=[(name,obj[name+'_model'])for name in('selected','original','drift')]
    else:items=[('legal_symmetric_negative_cash',counterexample())]
    rows=[]
    for name,raw in items:
        try:
            report=solve_constraint(raw);report.update(name=name,conditional_cash=mean_cash_upper(raw))
            if not args.audit:
                assert rat(report['ndu_only']['utility'])==F(253,320)
                assert rat(report['ndu_only']['cash'])==F(-3,20)
                assert report['constrained_utility']==report['constrained_cash']=='0'
                assert rat(report['dual_lambda'])==F(253,48)
                midpoint=solve_constraint(raw,F(-3,40));assert rat(midpoint['constrained_utility'])==F(253,640)
                report['midpoint_constraint']=midpoint
        except AssertionError as exc:
            if str(exc)!='cash constraint needs cash support for quote-gap atoms':raise
            report=dict(name=name,status='not_identified_missing_cash_support',reason=str(exc))
        rows.append(report)
        print(json.dumps(report,ensure_ascii=False),flush=True)
    out['models']=rows
    target=args.output or Path(__file__).with_suffix('.json')
    target.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':main()
