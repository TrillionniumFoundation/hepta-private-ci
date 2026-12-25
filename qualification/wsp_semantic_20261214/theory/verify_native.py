"""Independent, full-breakpoint verification of native finite-law exports.

All declared probabilities, decimal inputs and exported parameters are interpreted
as exact rationals. The native compiler is not imported. Uniform differences are
maximized on every affine interval, not estimated from a sampling grid.
"""
from __future__ import annotations
from fractions import Fraction as F
from itertools import combinations
from functools import lru_cache
from pathlib import Path
from time import monotonic
import argparse,hashlib,json
from pwlin import PWL,FiniteLaw,compile_model,rat,cells,mid,maximum,weighted,clip
from verify import uniform_bound,fp_value,nearest32,HistoryOracle


def from_hinge(row):
    knots=list(map(rat,row['knots']));weights=list(map(rat,row['weights']))
    assert len(knots)==len(weights) and knots==sorted(set(knots))
    m,b=rat(row['slope']),rat(row['bias']);lines=[(m,b)]
    for k,w in zip(knots,weights,strict=True):
        m+=w;b-=w*k;lines.append((m,b))
    return PWL.compress(knots,lines)


def critical_points(functions,domain,intersections=True):
    knots=sorted({-domain,domain}|{k for f in functions for k in f.knots if -domain<k<domain})
    roots=[]
    if intersections:
        for lo,hi in zip(knots,knots[1:]):
            ls=[f.line((lo+hi)/2)for f in functions]
            for (m,b),(n,c)in combinations(ls,2):
                if m==n:continue
                k=(c-b)/(m-n)
                if lo<k<hi:roots.append(k)
    return sorted(set(knots+roots))


def sup_error(a,b,domain):
    knots=critical_points([a,b],domain,False)
    x=max(knots,key=lambda x:abs(a(x)-b(x)))
    return abs(a(x)-b(x)),x


def policy_regret(truth,candidate,domain,available):
    if not available:return F(0),0,None
    knots=critical_points(candidate,domain)
    knots=sorted(set(knots)|{k for f in truth for k in f.knots if -domain<k<domain})
    worst=F(0);witness=None;changes=0
    for lo,hi in zip(knots,knots[1:]):
        x=(lo+hi)/2;take=max(range(3),key=lambda j:candidate[j](x))
        best=max(range(3),key=lambda j:truth[j](x))
        changes+=truth[best](x)>truth[take](x)
        for x in (lo,hi):
            regret=max(f(x)for f in truth)-truth[take](x)
            if regret>worst:worst=regret;witness=dict(credit=str(x),action=take)
    for x in knots:
        take=max(range(3),key=lambda j:candidate[j](x))
        regret=max(f(x)for f in truth)-truth[take](x)
        if regret>worst:worst=regret;witness=dict(credit=str(x),action=take)
    return worst,changes,witness


def zero_credit_value(compiled):
    """Exact frozen-policy ablation; only the first-credit observation is erased."""
    m=compiled.m;K,G,T=m.K,m.gamma,m.T
    @lru_cache(None)
    def solve(t,c,first):
        if t==T:return F(0)if first is None else G**first[0]*clip(first[1],-K,K)
        action=compiled.action(t,c,None if first is None else(first[0],F(0)))
        total=F(0)
        for z in m.levels[t][c]:
            if not action:value=solve(t+1,z['next'],first)
            else:
                b=m.payment(z,action)
                if first is not None:
                    s,a=first;value=G**s*clip(a+G**(t-s)*clip(b,-K,K),-K,K)
                elif z['gap']:value=-G**t*K
                else:value=solve(t+1,z['next'],(t,b))
            total+=z['p']*value
        return total
    value=sum(p*solve(0,c,None)for c,p in m.initial.items())
    assert value<=compiled.value
    return dict(value=str(value),value_decimal=float(value),finite_model_regret=str(compiled.value-value),
        finite_model_regret_decimal=float(compiled.value-value),cached_states=solve.cache_info().currsize,
        scope='same declared finite law and initial distribution; not out-of-sample utility')


def check(name,raw,native,history=True):
    started=monotonic();m=FiniteLaw(raw);exact=compile_model(m)
    assert native['objective']==m.objective
    assert rat(native['K'])==m.K and rat(native['gamma'])==m.gamma
    # The native forward actually clamps its scalar input to K(1+gamma).
    # Current-compatible models only visit [-K,K], checked separately below.
    domain=m.K*(1+m.gamma)
    legal_domain=domain if m.objective=='raw_cash_before_outer_clip'else m.K
    source={(r['s'],r['t'],r['cell']):r for r in native['continuation']}
    assert source.keys()==exact.Q.keys()
    panels=[];maxerror=F(0);maxbound=F(0);maxfirst=F(0);maxvalue=F(0)
    maxobserved=F(0);fpregret=F(0);npoints=0
    for key,qs in exact.Q.items():
        s,t,c=key;rows=source[key]['q'];assert len(rows)==3
        candidates=[from_hinge(row)for row in rows]
        errors=[sup_error(a,b,domain)[0]for a,b in zip(qs,candidates,strict=True)]
        complete=[uniform_bound(row,domain)for row in rows]
        total=[e+b[0]for e,b in zip(errors,complete,strict=True)]
        modelregret,changed,witness=policy_regret(qs,candidates,legal_domain,c not in m.unavailable)
        panelbound=max(total);maxerror=max(maxerror,*errors);maxbound=max(maxbound,panelbound)
        assert modelregret<=2*max(errors)
        points=critical_points([*qs,*candidates],legal_domain)
        points+= [(a+b)/2 for a,b in zip(points,points[1:])]
        localobserved=F(0);localregret=F(0)
        for x in points:
            candidate=[fp_value(v[1],x)for v in complete]
            chosen=max(range(3),key=lambda j:candidate[j])
            true=[f(x)for f in qs]
            regret=F(0)if c in m.unavailable else max(true)-true[chosen]
            localregret=max(localregret,regret)
            for j in range(3):
                observed=abs(F(candidate[j])-true[j]);localobserved=max(localobserved,observed)
                assert observed<=total[j],(name,key,j,str(x),float(observed),float(total[j]))
            assert regret<=2*panelbound
        npoints+=len(points);maxobserved=max(maxobserved,localobserved);fpregret=max(fpregret,localregret)
        choices=critical_points(qs,legal_domain)
        choices=choices+[(a+b)/2 for a,b in zip(choices,choices[1:])]
        actions={0}if c in m.unavailable else{max(range(3),key=lambda j:qs[j](a))for a in choices}
        panels.append(dict(s=s,t=t,cell=c,exact_knots=[len(f.knots)for f in qs],native_knots=[len(f.knots)for f in candidates],
            coefficient_sup_error=float(max(errors)),full_fp32_score_bound=float(panelbound),observed_fp32_error=float(localobserved),
            exact_coefficient_policy_regret=float(modelregret),coefficient_changed_intervals=changed,coefficient_witness=witness,
            observed_fp32_policy_regret=float(localregret),points=len(points),
            legal_credit_action_set=[(0,1,-1)[j]for j in sorted(actions)]))
    first=[]
    for (t,c),qs in sorted(exact.first_q.items()):
        ns=native['first'][t][c];assert len(ns)==3
        error=max(abs(rat(n)-q)for n,q in zip(ns,qs,strict=True))
        fp=max(abs(F(nearest32(n))-q)for n,q in zip(ns,qs,strict=True))
        value_error=abs(rat(native['values'][t][c])-exact.V[t,c])
        maxfirst=max(maxfirst,error);maxvalue=max(maxvalue,value_error)
        chosen=max(range(3),key=lambda j:nearest32(ns[j]))
        regret=F(0)if c in m.unavailable else max(qs)-qs[chosen]
        assert regret<=2*fp
        first.append(dict(t=t,cell=c,coefficient_error=float(error),fp32_error=float(fp),regret=float(regret),q_exact=list(map(str,qs))))
    assert all(rat(x)==0 for x in native['values'][m.T])
    oracle_summary=None
    if history:
        oracle=HistoryOracle(m)
        value=sum(p*oracle.solve(0,c,2,())[0]for c,p in m.initial.items())
        assert value==exact.value
        oracle_summary=dict(value=str(value),states=oracle.visits)
    return dict(name=name,objective=m.objective,declared_initial=raw['initial'],initial_value=str(exact.value),
        interpretation='value of declared initial cell distribution; not a realized market-return estimate',
        atoms=sum(len(row)for level in m.levels for row in level.values()),panels=len(panels),full_domain_points=npoints,
        max_coefficient_score_error=float(maxerror),max_first_score_error=float(maxfirst),max_value_error=float(maxvalue),
        max_full_fp32_score_bound=float(maxbound),max_observed_fp32_score_error=float(maxobserved),
        max_observed_fp32_policy_regret=float(fpregret),history_oracle=oracle_summary,
        credit_dependent_panels=sum(len(p['legal_credit_action_set'])>1 for p in panels),
        zero_credit_ablation=zero_credit_value(exact),
        seconds=monotonic()-started,first=first,continuation=panels)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('audit',type=Path)
    parser.add_argument('--output',type=Path);parser.add_argument('--no-history',action='store_true')
    args=parser.parse_args();data=args.audit.read_bytes();obj=json.loads(data)
    out=dict(source_sha256=hashlib.sha256(data).hexdigest(),checks=[])
    for name in ('selected','original','drift'):
        result=check(name,obj[name+'_model'],obj[name+'_compiled'],not args.no_history)
        out['checks'].append(result)
        print(json.dumps({k:v for k,v in result.items()if k not in ('first','continuation')},ensure_ascii=False),flush=True)
    target=args.output or args.audit.with_name(args.audit.stem+'_fraction.json')
    target.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':main()
