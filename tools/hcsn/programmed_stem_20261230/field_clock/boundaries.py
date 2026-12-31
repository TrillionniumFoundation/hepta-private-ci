"""Post hoc sensitivity witnesses, never counted as predeclared grid points."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
from kernel import Mode,uniform,generator,norm,weights,need,ORDER,NU
from gate import BASE,FEE,solve,Span,conservative,C
from experiment import exact_alternative,wrong_reset,wrong_factor,choose

def posthoc():
    existing=json.loads((Path(__file__).resolve().parent/'RESULTS.json').read_bytes())
    found={}
    for error in ('omit_variance','omit_mark_cost','instant_repair','split_channels'):
        # Traverse fixed grid order, selecting only the first case with separable break-even intervals.
        for i,row in enumerate(existing['grid']):
            k=row['mode']
            mode=Mode(F(k['w']),k['k'],F(k['f']),F(k['r']))
            true=sum(map(F,row['gap']))/2
            surrogate=sum(map(F,row['ablation'][error]['gap']))/2
            fee=F(round((FEE+(true+surrogate)/(2*C))*10**6),10**6)
            if not (0<fee<F(1,8)):continue
            a,b=uniform(BASE),uniform(mode)
            correct=solve(a,b,root_cost=fee)['gap']
            opts={}
            if error=='omit_variance':opts['backup_beta']=F(0)
            elif error=='omit_mark_cost':opts['fees']=False
            else:
                fun=wrong_reset if error=='instant_repair' else wrong_factor
                a,b=exact_alternative(a,fun),exact_alternative(b,fun)
            wrong=solve(a,b,root_cost=fee,**opts)['gap']
            if {correct.gate(),wrong.gate()}=={'gain','loss'}:
                found[error]=dict(index=i,root_fee=str(fee),true=correct.decimal(),surrogate=wrong.decimal())
                break
    need(len(found)==4)
    return found

def reject():
    bad=[lambda:uniform(Mode(),J=25),lambda:uniform(Mode(),J=True),
         lambda:uniform(Mode(),F(5,4)),lambda:uniform(Mode(),-.125),
         lambda:uniform(Mode(),direction='time'),lambda:Mode(F(1,3)),
         lambda:Mode(f=F(-1,16)),lambda:Mode(k=True),lambda:Mode(k=3),lambda:Mode(r=2),
         lambda:Mode(f=F(1,2**22)),lambda:uniform(Mode(f=F(1,999983),w=F(1,999979))),
         lambda:conservative(Span(F(0),F(1)),0,False),
         lambda:conservative(Span(F(0),F(1)),0.,F(1)),
         lambda:solve(uniform(BASE),uniform(BASE),root_cost=.5),
         lambda:solve(uniform(BASE),uniform(BASE),force_policy=('keep',)*16),
         lambda:solve(uniform(BASE),uniform(BASE),force_policy=('stop',)*16),
         lambda:conservative(Span(F(0),F(1)),F(-1),0),
         lambda:conservative(Span(F(0),F(1)),F(0),F(-1))]
    value=choose(Mode(w=F(1,8)))
    bad.extend([lambda:value.second(16),lambda:value.second(-1),lambda:value.second(True)])
    for fn in bad:
        try:fn()
        except ValueError:continue
        raise AssertionError('unexpected admission')
    return len(bad)

def derivative():
    # Q(s)=[[-s,s],[0,0]], s>=0. At 0, R=I and dP=tD. The derivative tail is exactly
    # t times P(N>=J) times D. Its single n=J contribution beats even the J+1 factorial bound.
    lo,eps,derivative_factor,tail,chi,width=weights(F(1),24)
    need(lo[-1]>eps>=tail)
    truncated=sum(k*w for k,w in enumerate(lo))/NU
    need(0<1-truncated<=derivative_factor)
    return dict(rate=0,true_derivative_offdiag=1,relative_tail_min=str(lo[-1]),
         erroneous_cap=str(eps),actual_relative_error=str(1-truncated),
         correct_cap=str(derivative_factor),exceeds_by=float((1-truncated)/eps))

if __name__=='__main__':
    print(json.dumps(dict(root_fee_witnesses=posthoc(),refused=reject(),zero_rate=derivative()),
                     sort_keys=True,separators=(',',':')))
