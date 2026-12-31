"""Standalone synthetic audit. No stored development or evaluation material is opened."""
import hashlib
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time
import numpy as np

BASE=Path(__file__).resolve().parent
PLAN='88e091fe18a0694031c837462e1844ec75c2bcaacb37efd446bd1b7c7574a527'
SOURCE='b45606ce8c3424bf140b767bdd584403b5d03fa8f1e8d5d1752d7ce1a47ba96d'
SEEDS=(130817426019739,130817426019773)
LEVELS=(.5,.6,.7,.8,.9,.95,.99,.999)
TIMES={}


def check(ok,why='contract'):
    if not ok:
        raise ValueError(why)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(root):
    global cb,fast,draw
    check(sha(BASE/'PLAN_ZH.md')==PLAN and sha(BASE/'clock_bayes.py')==SOURCE)
    pins=json.loads((BASE/'inputs.json').read_text())
    for path,oid in pins.items():
        check(sha(root/path)==oid,path)
    sys.path[:0]=[str(BASE),str(root),str(root/'clock33sweep1')]
    import clock_bayes as cb, clock_fast as fast, clock_draw as draw
    check(Path(cb.__file__)==BASE/'clock_bayes.py')
    check(Path(fast.__file__)==root/'clock33sweep1/clock_fast.py')
    check(Path(draw.__file__)==root/'clock33sweep1/clock_draw.py')
    scenarios=draw.scenarios()
    check(len(scenarios)==24)
    for n in (32,96):
        specs=[s for s in scenarios if s['n']==n]
        check(len(specs)==12)
        for t in range(n):
            law=[]
            for row in specs:
                k=row['kind']
                p,h=row['p'],row['hazard']
                if k=='forced_switch':
                    h=float(t==3*n//4)
                elif k=='reliability_shift' and t>=n//2:
                    p=.6
                elif k=='hazard_shift' and t>=n//2:
                    h=.25
                law.append((round(p*20),round(h*32)))
            check(law==cb._controls(n,t),'world schedule')
    return scenarios


def small(n):
    # Full latent-path sum. Independent of the two-mass DP, no normalization.
    x=np.array(list(itertools.product((-1,1),repeat=n)),dtype='i1')
    k=len(x)
    ref=np.empty((k,12,2),dtype=object)
    for m in range(12):
        h=[(0,1,4)[m%3] if m<9 else 0]*n
        p=[(13,16,19)[m//3] if m<9 else 16]*n
        if m==9:
            h[3*n//4]=32
        if m==10:
            h[n//2:]=[8]*(n//2)
        if m==11:
            h=[1]*n
            p=[19]*(n//2)+[12]*(n//2)
        # Lexicographic sign enumeration lets i XOR z indicate mismatched bits.
        a=[int(32*math.prod(h[t]if row[t]!=row[t-1]else 32-h[t] for t in range(1,n)))for row in x]
        e=[int(math.prod(p[t]if row[t]<0 else 20-p[t] for t in range(n)))for row in x]
        for i in range(k):
            ref[i,m,0]=sum(a[j]*e[i^j]for j in range(1,k,2))
            ref[i,m,1]=sum(a[j]*e[i^j]for j in range(0,k,2))
        check(sum(ref[:,m].flat)==2*640**n,'law mass')
    for i,row in enumerate(x):
        pos,neg=cb._integer(row)
        check(pos==list(ref[i,:,0])and neg==list(ref[i,:,1]),'enumeration')
    u,v=cb._masses(x)
    exact=np.array([sum(q[:,0])/sum(q.flat)for q in ref])
    diff=abs(exact-u.sum(1)/(u+v).sum(1))
    check(diff.max()<=cb.ERROR)
    return dict(n=n,strings=k,paths_with_models=k*k*12,components_checked=24*k,
                max_float_error=float(diff.max()),integer_mismatches=0)


def direct(x,stats):
    # Official full sequential wrapper reaching both frozen NumPy stems.
    n=len(x)
    organ=fast.ClockOrgan()
    sample=np.zeros(32)
    for k,z in enumerate(x):
        check(organ.predict()['index']==k)
        sample[0]=z
        organ.observe(sample)
    old=organ.terminal_query()['scores']
    check(organ.forward_calls==2*(n+1))
    delta=0.
    for key in ('hcsn_fast','hcsn_slow','hcsn_mix','ewma_fast','ewma_slow','ewma_mix','unknown_bayes'):
        delta=max(delta,abs(old[key]-stats[key]))
        check((old[key]>0)==(stats[key]>0),'sequential sign')
    return delta


def example():
    output={}
    for n in (32,96):
        xx=np.ones((1,n),dtype='i1')
        u,v=cb._integer(xx[0])
        pos=sum(u);den=pos+sum(v)
        estimate=cb.inspect(xx)
        force=estimate['conditional'][0,9]
        check(u[9]*4**(n//2)==v[9])
        check(estimate['positive'][0]>.99 and force<1e-7)
        output[str(n)]=dict(p_blind=pos/den,forced_branch_positive=force,
                      forced_branch_probability=float(estimate['model_mass'][0,9]),
                      input_probability=den/(24*640**n),
                      static_and_forced_common_prefix=3*n//4,
                      final_sign_optimum_opposite=True)
    malformed=[np.zeros((2,32)),np.ones((2,31)),np.ones((1,32),bool),np.zeros((1,32),complex),np.ones(96)]
    for x in malformed:
        try:
            cb.predict(x)
        except ValueError:
            continue
        raise AssertionError('malformed')
    return output


def timer(name,fn,*args):
    start=time.perf_counter_ns()
    ans=fn(*args)
    TIMES.setdefault(name,[]).append(time.perf_counter_ns()-start)
    return ans


def sign(v):
    return np.where(np.asarray(v)>0,1,-1).astype('i1')


def collect():
    rng=np.random.Generator(np.random.PCG64(SEEDS[0]))
    orient=np.random.Generator(np.random.PCG64(SEEDS[1]))
    allparts=[]
    tested={32:0,96:0}
    diagnostics=dict(integer_rows=0,mirror_probability_max=0.,posterior_max=0.,branch_max=0.,
                     min_info=1.,direct_max=0.,seq_calls=0,integer_half_ties=0,nominal_components=0)
    # Inference does not consume the hidden signs or generator indices.
    for batch in range(32):
        ix,data,d,truth=draw.draw(rng,1024)
        z=2*orient.integers(2,size=1024,dtype='i1')-1
        for n in (32,96):
            chosen=np.flatnonzero(d==n)
            x=data[chosen,:n]*z[chosen,None]
            num=len(x)
            q=timer('inspect'+str(n),cb.inspect,x)
            p=timer('predict'+str(n),cb.predict,x)
            check(np.array_equal(q['positive'],p))
            reverse=cb.predict(-x[::-1])[::-1]
            diagnostics['mirror_probability_max']=max(diagnostics['mirror_probability_max'],float(abs(reverse+p-1.).max()))
            raw=timer('two_cells_ewma_oldbank'+str(n),fast.vectors,x)
            raw.update(hcsn_fast=raw['margins'][:,0],hcsn_slow=raw['margins'][:,1],
                       ewma_fast=raw['ewma'][:,0],ewma_slow=raw['ewma'][:,1])
            keys=('hcsn_fast','hcsn_slow','ewma_fast','ewma_slow','hcsn_mix','ewma_mix','unknown_bayes','last','majority')
            answers={k:sign(raw[k])for k in keys}
            base=answers['hcsn_mix']
            answers['optimal']=cb.decide(x)
            answers['unanimous']=cb.protect(x,base)
            answers['mixture95']=cb.protect(x,base,rule='mixture95')
            clock=time.perf_counter_ns()
            whole=[cb._integer(row) for row in x]
            TIMES.setdefault('integer'+str(n),[]).append(time.perf_counter_ns()-clock)
            branch_pred=np.empty((num,12),dtype='i1')
            branch_prob=np.empty((num,12))
            exact=np.empty(num)
            for i,(a,b) in enumerate(whole):
                u,v=sum(a),sum(b)
                check((u>v)==(answers['optimal'][i]>0))
                check(max(a+b).bit_length()<=895 and (u+v).bit_length()<=900)
                diagnostics['integer_half_ties']+=int(u==v)
                branch_pred[i]=[1 if up>dn else -1 for up,dn in zip(a,b)]
                branch_prob[i]=[up/(up+dn) for up,dn in zip(a,b)]
                exact[i]=u/(u+v)
                # The robust rule must improve all 12 conditional posteriors, not just average risk.
                if answers['unanimous'][i]!=base[i]:
                    check(all((b0-a0)*int(base[i])>0 for a0,b0 in zip(a,b)))
                if answers['mixture95'][i]!=base[i]:
                    check(20*(u if base[i]<0 else v)>19*(u+v))
                if tested[n]<4:
                    machine=cb.Circuit(n)
                    for symbol in x[i]:
                        machine.feed(int(symbol))
                    check(machine.ratio()==(u,u+v) and cb.exact_ratio(x[i])==(u,u+v))
                    delta=direct(x[i],{key:raw[key][i]for key in keys})
                    diagnostics['direct_max']=max(diagnostics['direct_max'],delta)
                    diagnostics['seq_calls']+=2*(n+1)
                    tested[n]+=1
            diagnostics['posterior_max']=max(diagnostics['posterior_max'],float(abs(exact-p).max()))
            diagnostics['branch_max']=max(diagnostics['branch_max'],float(abs(branch_prob-q['conditional']).max()))
            diagnostics['integer_rows']+=num
            diagnostics['nominal_components']+=12*num
            diagnostics['min_info']=min(diagnostics['min_info'],float(q['information_gain'].min()))
            # Only now expose the true process to an explicitly labelled upper benchmark.
            spec=ix[chosen]
            check(np.all(32+64*(spec%2)==n))
            target=truth[chosen]*z[chosen]
            answers['oracle']=branch_pred[np.arange(num),spec//2]
            a=answers['optimal']
            adversary=np.where(a[:,None]>0,1.-branch_prob,branch_prob).max(1)
            baseline_risk=np.where(base>0,1.-exact,exact)
            allparts.append(dict(**answers,target=target,index=spec,length=d[chosen],p=exact,confidence=np.maximum(exact,1.-exact),
                         risk=np.minimum(exact,1.-exact),given=q['known_process_risk'],oldrisk=baseline_risk,worst=adversary))
    check(diagnostics['integer_rows']==32768)
    check(max(diagnostics[k]for k in ('mirror_probability_max','posterior_max','branch_max'))<cb.ERROR)
    check(diagnostics['min_info']>=-cb.ERROR)
    return {k:np.concatenate([d[k]for d in allparts])for k in allparts[0]},diagnostics


def evaluate(x,route,time):
    y=x['target']
    m=x['optimal']
    n=len(y)
    names=('hcsn_fast','hcsn_slow','hcsn_mix','ewma_fast','ewma_slow','ewma_mix','last','majority',
           'unknown_bayes','optimal','oracle','unanimous','mixture95')
    total={k:int(np.sum(y==x[k]))for k in names}
    def paired(key,old):
        changed=x[key]!=x[old]
        oldok=x[old]==y
        harm=np.where(x[old]>0,x['p'],1-x['p'])
        return dict(changed=int(changed.sum()),repaired=int((changed&~oldok).sum()),broken=int((changed&oldok).sum()),
                   expected_broken=float(harm[changed].sum()),expected_repair=float((1.-harm[changed]).sum()))
    changes={a+'_vs_'+b:paired(a,b) for a,b in [('optimal','hcsn_mix'),('optimal','unknown_bayes'),
                  ('unanimous','hcsn_mix'),('mixture95','hcsn_mix')]}
    # The two posteriors below average over hidden regimes. They cannot be
    # interpreted as per-regime probabilities after conditioning on the regime.
    info=dict(blind=float(x['risk'].mean()),known_model=float(x['given'].mean()),
        gain=float((x['risk']-x['given']).mean()),hcsn_risk=float(x['oldrisk'].mean()),
        remaining_hcsn_gap=float((x['oldrisk']-x['risk']).mean()))
    columns={}
    for tau in LEVELS:
        kept=x['confidence']>=tau
        size=int(kept.sum())
        errors=int(np.sum(kept&(y!=m)))
        row=dict(issued=size,wrong=errors,correct=size-errors,abstain=n-size,
                 observed_rate=(errors/size if size else None))
        if route is None:
            row.update(model_conditioned_mean=float(x['risk'][kept].mean()) if size else None,
                       branches_opposing=int(np.sum(kept&(x['worst']>.5+cb.ERROR))),
                       branches_error_ge_90=int(np.sum(kept&(x['worst']>=.90))))
        columns[str(tau)]=row
    return dict(n=n,successful=total,paired=changes,risks=(info if route is None else None),thresholds=columns)


def metrics(data,spec):
    out={}
    for n in (None,32,96):
        valid=np.ones(len(data['p']),bool) if n is None else data['length']==n
        part={k:x[valid]for k,x in data.items()}
        out[str(n) if n else 'all']=evaluate(part,None,n)
    groups=[]
    for i,m in enumerate(spec):
        rows=data['index']==i
        a=evaluate({k:v[rows]for k,v in data.items()},i,m['n'])
        # Expected losses in paired() used the blind posterior, not the conditioned one.
        for ch in a['paired'].values():
            del ch['expected_broken'],ch['expected_repair']
        groups.append(dict(kind=m['kind'],id=i,p=m['p'],h=m['hazard'],length=m['n'],out=a))
    out['by_world']=groups
    return out


def main():
    os.umask(0o077)
    spec=load(Path(sys.argv[1]).resolve())
    result=dict(plan=PLAN,model=SOURCE,seeds=list(SEEDS),exhaustive=[small(4),small(8)],witness=example())
    data,errors=collect()
    result.update(diagnostics=errors,**metrics(data,spec))
    times={k:dict(calls=len(t),median_ms=float(np.median(t))/1.e6,total_s=sum(t)/1.e9)for k,t in TIMES.items()}
    times.update(numpy=np.__version__,python=sys.version.split()[0])
    for fn,val in [('clock_result.json',result),('clock_timing.json',times)]:
        b=(json.dumps(val,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
        if '--check' in sys.argv[2:]:
            if fn=='clock_result.json':
                check((BASE/fn).read_bytes()==b,'aggregate drift')
        else:
            with (BASE/fn).open('xb')as f:
                f.write(b)
        print(fn,len(b),hashlib.sha256(b).hexdigest())


if __name__=='__main__':
    main()
