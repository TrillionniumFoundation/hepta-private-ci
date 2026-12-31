"""Additional stress replay. Keep the certified action map fixed when the candidate rate changes."""
from fractions import Fraction as F
from itertools import product
from collections import Counter
from pathlib import Path
from dataclasses import replace
from kernel import Mode,uniform,generator,norm,need,S
from gate import BASE,solve,transmission,transfer_error,conservative,Span
from experiment import DRIFT
import json

def magnitude(z):
    return max(abs(z.lo),abs(z.hi))

def check():
    grid=json.loads((Path(__file__).resolve().parent/'RESULTS.json').read_bytes())['grid']
    rows=[]
    a=uniform(BASE)
    for step in DRIFT[1:]:
        modes=[]
        for i,data in enumerate(grid):
            m=data['mode']
            nominal=Mode(F(m['w']),m['k'],F(m['f']),F(m['r']))
            actual=replace(nominal,f=nominal.f+step)
            b,c=uniform(nominal),uniform(actual)
            old=solve(a,b)
            locked=tuple(old['actions'])
            need(old['gap'].decimal()==data['gap'])
            new=solve(a,c,force_policy=locked)
            best=solve(a,c)
            guarantee=data['residual_tv'][str(step)]
            need(guarantee==conservative(old['gap'],step,F(0)))
            # Generator variation bound with fixed observations, states, costs, fallback and time.
            need(norm(generator(nominal)[0]-generator(actual)[0])/2==step)
            row_bound=transmission(b,c)
            need(row_bound<=step)
            change=new['gap']-old['gap']
            need(magnitude(change)<=transfer_error(row_bound)<=transfer_error(step))
            if guarantee!='unresolved':
                need(guarantee==new['gap'].gate())
            need(new['gap'].gate()!='unresolved')
            regret=best['policy']-new['policy']
            need(regret.hi>=0)
            modes.append(dict(case=i,new_gap=new['gap'].decimal(),cert=guarantee,
              flip=new['gap'].gate()!=data['decision'],row_cap=float(row_bound),
              change=change.decimal(),regret=regret.decimal(),positive_regret=regret.lo>0,
              action_changes=[j for j,(x,y) in enumerate(zip(locked,best['actions'])) if x!=y]))
        rows.append(dict(extra_f=str(step),bound=float(transfer_error(step)),
            guarantees=Counter(x['cert'] for x in modes),
            sign_flips=[x['case'] for x in modes if x['flip']],
            better_on_recompute=sum(x['positive_regret'] for x in modes),
            maximum_regret=max(float(x['regret'][1]) for x in modes),
            max_abs_change=max(abs(float(k)) for x in modes for k in x['change']),
            modes=modes))
    return rows

def masks():
    # Same full-state objective, restrict only what the second-stage action can depend on.
    # Evaluate each mask as a precommitted policy under that objective.
    a=uniform(BASE)
    data=json.loads((Path(__file__).resolve().parent/'RESULTS.json').read_bytes())['grid']
    gaps=[]
    for i,d in enumerate(data):
        m=d['mode']
        b=uniform(Mode(F(m['w']),m['k'],F(m['f']),F(m['r'])))
        full=solve(a,b)
        actions=[]
        for mask in range(16):
            locked=tuple('stop' if z==3 else ('revert' if (mask>>(2*x+y))&1 else 'keep')
                         for z,x,y in S)
            actions.append(solve(a,b,force_policy=locked)['gap'])
        bound=Span(max(v.lo for v in actions),max(v.hi for v in actions))
        penalty=full['gap']-bound
        need(penalty.hi>=0)
        gaps.append(dict(case=i,gap=bound.decimal(),penalty=penalty.decimal(),strict=penalty.lo>0,
                         flip=d['decision']!=bound.gate()))
    return dict(restricted='second choice by A,B only',count=len(gaps)*16,records=gaps,
              strict=sum(x['strict'] for x in gaps),flips=[x['case'] for x in gaps if x['flip']],
              max_penalty=max(float(x['penalty'][1]) for x in gaps))

if __name__=='__main__':
    print(json.dumps(dict(stress=check(),hidden_status=masks()),sort_keys=True,separators=(',',':')))
