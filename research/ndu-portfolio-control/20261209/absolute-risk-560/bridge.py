"""Certify all ten absolute-risk bounds against the per-group decoded native intervals."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from pathlib import Path
import json,sys
def read(p):return json.loads(p.read_bytes())
def dec(q):return D(q.numerator)/D(q.denominator)
def go(study,result,save):
    primary=read(result);witnesses=primary['witnesses']
    width=D('2.5000000002');terms=[];seen=set();total=0;nmedia=0
    for i in range(4):
        proof=read(study/'independent-native-intervals'/f'RESULT-{i}.json')
        for ix,n,frac in proof['group_errors']:
            row=read(study/f'shard-{i}'/f'group-{ix:03d}.json')
            assert ix not in seen and row['n']==n
            seen.add(ix);alpha=F(*map(int,row['prior']))/n
            terms.append((n,dec(alpha),dec(F(frac))));total+=n
        nmedia+=proof['decoded_media']
    assert seen==set(range(560)) and total==primary['clusters'] and nmedia==8*total
    raw=sum(n*a*e for n,a,e in terms)
    infl=[]
    for wager in witnesses:
        lam=D(wager['lambda']);v=D(0)
        for n,a,e in terms:
            u=lam*a*width;assert 0<u<1
            v+=n*(-(1-u).ln()-u)*2*e/width
        infl.append(raw+v/lam+D('1e-25'))
    guard=D(primary['rounding_guard']);extra=max(D(0),max(infl)-guard)
    l,h=map(D,primary['joint_95_absolute_risk']);l-=extra;h+=extra
    caps={}
    for cap in (D('.65'),D('.70')):
        caps[str(cap)]='feasible' if h<=cap else 'infeasible' if l>cap else 'inconclusive'
    report={'verified_public_inputs':len(seen),'independently_decoded_media':nmedia,'clusters':total,
            'raw_weighted_mean_error_upper':str(raw),'max_single_record_error_upper':str(max(e for _,_,e in terms)),
            'external_numerical_bound_inflation_upper':str(max(infl)),'additional_guard':str(extra),
            'joint_95_absolute_risk':[str(l),str(h)],'decisions_at_caps':caps,'basis':'Fixed frozen encoder policy, all 560 input priors and stipulated independent fresh physical seed clusters'}
    with save.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(report))
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=85
        go(*(Path(v) for v in sys.argv[1:]))
