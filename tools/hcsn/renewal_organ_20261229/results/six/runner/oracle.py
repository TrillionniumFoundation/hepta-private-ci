"""Independent finite-path and deletion oracles. All signals and features are synthetic."""
import collections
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

ROOT=Path(__file__).resolve().parent
SIX=(4,4,4,25,10,4)
FIRST=(0,4,8,12,37,47)
ACT=(0,1,3,4)


def check(ok,msg='invariant'):
    if not ok:
        raise ValueError(msg)


def local(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


m=local(ROOT/'six_runner.py','six_runner')


def small_paths(e,p,g,sizes):
    # Independent model: a path is a word tuple and the durations of every substate
    # and silence. Every substate consumes one frame plus its extra self loops.
    t,w,h=e.shape
    extra=t-6*h
    if extra<0:
        return
    start=np.cumsum([0]+list(sizes[:-1]))
    for y in itertools.product(*(range(s) for s in sizes)):
        ids=start+np.array(y)
        for positions in itertools.combinations_with_replacement(range(6*h+7),extra):
            steps=collections.Counter(positions)
            frame=0
            terms=[]
            for s in range(7):
                pause=steps[s]
                if pause==0:
                    terms.append(math.log1p(-float(g[0,s])))
                else:
                    terms.extend([math.log(float(g[0,s])), math.log(float(g[1,s]))])
                    terms.extend([math.log1p(-float(g[1,s]))]*(pause-1))
                    frame+=pause
                if s==6:
                    break
                word=ids[s]
                for q in range(h):
                    num=1+steps[7+h*s+q]
                    terms.extend(float(e[k,word,q]) for k in range(frame,frame+num))
                    terms.extend([math.log1p(-float(p[word]))]*(num-1))
                    terms.append(math.log(float(p[word])))
                    frame+=num
            check(frame==t)
            yield y,math.fsum(terms)


def small_oracle(e,p,g,sizes):
    best={}
    count=0
    for y,s in small_paths(e,p,g,sizes):
        count+=1
        if math.isfinite(s):
            best[y]=max(s,best.get(y,-math.inf))
    if not best:
        return (-1,)*6,[-math.inf]*3,count
    y=max(best,key=best.get)
    return y,[best[y],max((s for path,s in best.items() if y!=path),default=-math.inf),
             max((s for path,s in best.items() if any(path[k]!=y[k] for k in ACT)),default=-math.inf)],count


def simple_audit():
    rng=np.random.default_rng(839)
    total=checks=missing=0
    maximum=0.
    for sizes in [(2,1,2,2,1,1),(1,2,2,1,2,2),(2,2,2,2,2,2)]:
        for h in [1,2]:
            for extra in [-1,0,1,2]:
                for trial in range(2):
                    t=6*h+extra
                    p=rng.uniform(.1,.9,sum(sizes))
                    g=rng.uniform(.1,.9,(2,7))
                    e=rng.uniform(-2,3,(t,sum(sizes),h))
                    if trial:
                        e[rng.random(e.shape)<.07]=-np.inf
                    if t==6*h+1 and trial and h==1:
                        e[:,0:sizes[0],:]=-np.inf
                    y,ref,count=small_oracle(e,p,g,sizes)
                    total+=count
                    checks+=1
                    pred=m._run(e[None],np.array([len(e)]),p,g,np.asarray([y]),sizes,True,True)
                    for a,b in zip(pred,ref):
                        if math.isfinite(b):
                            maximum=max(maximum,abs(float(a[0])-b))
                            check(abs(float(a[0])-b)<2.e-12,'small score')
                        else:
                            check(a[0]==-np.inf)
                    for j in [1,2]:
                        if math.isfinite(ref[j]):
                            check(pred[j+2][0]<=ref[0]-ref[j],'conservative gap exceeded direct sum')
                        else:
                            check(pred[j+2][0]==-np.inf)
                    missing+=int(not math.isfinite(ref[0]))
    return dict(models=checks,paths=total,missing=missing,worst_abs_error=maximum)


def masked(official,e,l,p,g,y):
    # Mask each winner word separately over the entire sequence at its distinct
    # absolute vocabulary index. Taking a maximum realizes the union over slots.
    _,best=official.search(e,l,p,g)
    rows=np.flatnonzero((y>=0).all(1))
    cols=[]
    for k,b in enumerate(FIRST):
        xx=e.copy()
        xx[rows,:,b+y[rows,k],:]=-np.inf
        cols.append(official.search(xx,l,p,g)[1])
    return best,np.maximum.reduce(cols),np.maximum.reduce([cols[k] for k in ACT])


def compare(official,e,l,p,g):
    y=official.search(e,l,p,g)[0]
    a=m.score(e,l,p,g,y)
    b=masked(official,e,l,p,g,y)
    c=m.score(e,l,p,g,y,strict=False)
    d=m.certified(e,l,p,g,y)
    for j in range(3):
        check(np.array_equal(a[j],b[j]) and np.array_equal(a[j],c[j]) and np.array_equal(a[j],d[j]),'reference mismatch')
    return y,d


def variable_audit(official):
    rng=np.random.default_rng(209)
    result=collections.Counter()
    for typ in ('<f4','<f8'):
        for h in (1,2,4,9):
            n=8
            t=6*h+7
            l=np.asarray([1,6*h-1,6*h,6*h+1,6*h+3,t,t,t])
            for k in range(4):
                e=rng.normal(0,3,(n,t,51,h)).astype(typ)
                g=rng.uniform(.03,.97,(2,7)).astype(typ)
                p=rng.uniform(.03,.97,51).astype(typ)
                if k==1:
                    e[rng.random(e.shape)<.12]=-np.inf
                elif k==2:
                    g.fill(.5)
                    p.fill(.5)
                    e.fill(0.)
                elif k==3:
                    e[3,:,12:37]=-np.inf
                    e[6,:,1:4]=-np.inf
                    e[7,:,0:51]=-np.inf
                    e[7,:,list(FIRST)]=0.
                y,d=compare(official,e,l,p,g)
                result['rows']+=len(y)
                result['no_path']+=int((~np.isfinite(d[0])).sum())
                result['no_other_six']+=int((np.isfinite(d[0])&~np.isfinite(d[1])).sum())
                result['no_other_action']+=int((np.isfinite(d[0])&~np.isfinite(d[2])).sum())
                result['tie_six']+=int((np.isfinite(d[0])&(d[0]==d[1])).sum())
                tail=e.copy()
                tail[np.arange(t)[None,:]>=l[:,None]]=np.nan
                padded=m.score(tail,l,p,g,y)
                check(all(np.array_equal(padded[j],d[j])for j in range(3)))
                result['inactive_nan_rows']+=int((l<t).sum())
    return dict(result)


def hand(official):
    p=np.full(51,.5)
    g=np.full((2,7),.5)
    e=np.zeros((1,7,51,1))
    for slot,(b,k) in enumerate(zip(FIRST,SIX)):
        e[:,:,b+1:b+k,:]=-3. if slot in ACT else -1.
    l=np.array([7])
    y,d=compare(official,e,l,p,g)
    check(y.tolist()==[[0]*6])
    # The 13 ways of assigning one extra frame to six words/seven gaps all
    # have the same mathematical score for the all-zero winner.
    paths=list(small_paths(e[0,:,list(FIRST),:].reshape(6,7,1).transpose(1,0,2),p[list(FIRST)],g,(1,)*6))
    check(len(paths)==13 and len(set(pair[1] for pair in paths))==1)
    atonce=e.copy()
    atonce[:,:,list(FIRST)]=-np.inf
    low=official.search(atonce,l,p,g)[1]
    margin6=float(d[0][0]-d[1][0])
    margin4=float(d[0][0]-d[2][0])
    bad=float(d[0][0]-low[0])
    check(abs(margin6-1)<1.e-12 and abs(margin4-3)<1.e-12 and abs(bad-14)<1.e-12)
    # A change in the preposition only can give zero six-word margin but positive action margin.
    alt=e.copy()
    alt[:,:,9]=0
    _,duo=compare(official,alt,l,p,g)
    check(duo[0][0]==duo[1][0] and duo[0][0]>duo[2][0])
    # With no spare frames every utterance has one path. A large common score
    # can hide the same action difference at lower precision.
    single=e[:,:6].copy()
    single[:,0]+=2.**28
    _,large=compare(official,single,np.array([6]),p,g)
    cast=float(np.float32(large[0][0])-np.float32(large[2][0]))
    check(cast==0 and large[4][0]>0)
    wide=e[:,:6].copy()
    wide[:,0]+=2.**47
    _,fragile=compare(official,wide,np.array([6]),p,g)
    check(fragile[4][0]<=0)
    return dict(optimal_paths_same_words=len(paths),top_two_path_gap=0.,true_six_gap=margin6,
                true_action_gap=margin4,incorrect_joint_mask_gap=bad,
                optional_slot_tie_action_gap=float(duo[0][0]-duo[2][0]),
                common_2pow28_action_gap=float(large[0][0]-large[2][0]),float32_subtraction=cast,
                common_2pow47_action_gap=float(fragile[0][0]-fragile[2][0]),
                common_2pow47_certified_lower=float(fragile[4][0]))


def malformed():
    e=np.zeros((1,6,51,1))
    l=np.array([6])
    p=np.full(51,.5)
    g=np.full((2,7),.5)
    y=np.zeros((1,6),int)
    e[:,:,:4]=-10.
    e[:,:,0]=2.
    wrong=y.copy()
    wrong[0,0]=1
    bad=np.array([[0,0,-1,0,0,0]])
    missing=np.full((1,6),-1)
    high=y.copy()
    high[0,3]=25
    positive=e.copy()
    positive[0,1,0,0]=np.inf
    nan=e.copy()
    nan[0,0,0,0]=np.nan
    cases=[(e,l,p,g,wrong),(e,l,p,g,bad),(e,l,p,g,missing),(e,l,p,g,high),(e,np.array([7]),p,g,y),
           (e,np.array([-1]),p,g,y),(e,l,p*0.,g,y),(e,l,p,g*2.,y),(e,l,p,g,y.astype(float)),
           (positive,l,p,g,y),(nan,l,p,g,y),(e[:,:,:50],l,p,g,y)]
    for args in cases:
        try:
            m.score(*args)
        except ValueError:
            continue
        raise ValueError('accepted malformed input')
    # T=0 empty lengths and an entirely impossible lattice.
    for obs,length in ((e[:,:0],0),(e,0),(np.full_like(e,-np.inf),6)):
        result=m.certified(obs,np.array([length]),p,g,missing)
        check(all(z[0]==-np.inf for z in result))
    return dict(rejected=len(cases),empty=3)


def restricted(official):
    obs=np.full((1,6,51,1),-np.inf)
    obs[:,:,list(FIRST)]=0.
    obs[:,:,9]=-1.
    p,g=np.full(51,.5),np.full((2,7),.5)
    y,d=compare(official,obs,np.array([6]),p,g)
    check(np.isfinite(d[1][0]) and d[2][0]==d[4][0]==-np.inf and d[3][0]>0)
    # Winner supplied by another implementation in a complete tie, also accepted.
    v=np.zeros_like(obs)
    high=np.array(SIX)[None]-1
    tied=m.score(v,np.array([6]),p,g,high)
    check(tied[0][0]==tied[1][0]==tied[2][0])
    return dict(optional_rival_only=True,action_rival_missing=True,tie_any_winner=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tick(fn):
    t=time.perf_counter_ns()
    obj=fn()
    return obj,time.perf_counter_ns()-t


def stats(d):
    return dict(min=float(np.min(d)),median=float(np.median(d)),max=float(np.max(d)))


def hdiff(stream,w):
    # Only the synthetic fixtures, active child and frozen hdiff4. No corpus or labels.
    samples=stream.synthesise()
    core=stream.active_child()
    (_,features),front=tick(lambda:stream.features(samples,core))
    obs,head=tick(lambda:stream.emissions(w,features))
    n,t,_,h=obs.shape
    lens=np.full(n,t)
    p,g=w['leave'],w['gaps']
    official=stream.viterbi
    y,d=compare(official,obs,lens,p,g)
    b,six,act,low6,low4=d
    check(np.isfinite(np.array(d)).all())
    check(np.all(low6<=b-six) and np.all(low4<=b-act))
    check(np.all(b>=six) and np.all(six>=act))
    # These are distinct synthetic signals, not independent speakers.
    result=dict(n=n,shape=list(obs.shape),equal_reference_all_scores=True,
                same_six_and_action_margin=int((six==act).sum()),
                six_gap=stats(b-six),action_gap=stats(b-act),certified_positive_six=int((low6>0).sum()),
                certified_positive_action=int((low4>0).sum()),
                all_zero_waveform=dict(valid_best=bool(np.isfinite(b[0])),six_gap=float(b[0]-six[0]),
                                      action_gap=float(b[0]-act[0]),certified_action=float(low4[0])))
    lens2=np.array([1,53,54,55,81,109,120,t])
    yy,ds=compare(official,obs,lens2,p,g)
    result['variable_lengths']=dict(n=len(yy),no_path=int((~np.isfinite(ds[0])).sum()),exact_reference=True)
    jobs={
       'caller_trusted':lambda:m.score(obs,lens,p,g,y,strict=False),
       'strict':lambda:m.score(obs,lens,p,g,y),
       'bounds':lambda:m.certified(obs,lens,p,g,y),
       'seven_searches':lambda:masked(official,obs,lens,p,g,y),
       'single_search':lambda:official.search(obs,lens,p,g)}
    # Warm each once then rotate the order. Timing is excluded from the deterministic receipt.
    for fn in jobs.values():
        fn()
    names=list(jobs)
    measurements={key:[] for key in jobs}
    for i in range(5):
        for key in names[i:]+names[:i]:
            _,elapsed=tick(jobs[key])
            measurements[key].append(elapsed)
    timing=dict(cpu='single BLAS thread',n=n,t=t,h=h,frontend_ns=front,emissions_ns=head,
                elapsed_ns=measurements,median_ms={k:float(np.median(v))/1.e6 for k,v in measurements.items()},
                speedup_strict_vs_seven=float(np.median(measurements['seven_searches'])/np.median(measurements['strict'])),
                python=sys.version.split()[0],numpy=np.__version__)
    return result,timing


def main():
    os.umask(0o077)
    dep=Path(sys.argv[1]).resolve()
    src=Path(sys.argv[2]).resolve()
    check(sha(dep/'stream.py')=='11f804026752a105079051fb146ae40e981a19d1dae1e6576ac76c9eaa0da25c')
    check(sha(dep/'pins.json')=='beb2dde20d4d751b861883b406b77f79821d59e7f1abab55654dbcb2aa17b203')
    # The earlier pinned loader creates its own temporary dependency tree. Direct
    # that ephemeral tree here, with only the immutable pin manifest copied.
    check((ROOT/'pins.json').read_bytes()==(dep/'pins.json').read_bytes())
    stream=local(dep/'stream.py','stream')
    stream.ROOT=ROOT
    _,w,_,_=stream.load(src)
    result=dict(algorithm_sha=sha(ROOT/'six_runner.py'),small_oracle=simple_audit(),
                invalid=malformed(),official_random=variable_audit(stream.viterbi),
                arithmetic=hand(stream.viterbi),missing_rival=restricted(stream.viterbi))
    result['hdiff4'],timing=hdiff(stream,w)
    for name,obj in [('runner_result.json',result),('runner_time.json',timing)]:
        b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        dest=ROOT/name
        if '--check' in sys.argv[3:]:
            if name=='runner_result.json':
                check(dest.read_bytes()==b,'receipt mismatch')
        else:
            with dest.open('xb') as f:
                f.write(b)
        print(name,len(b),hashlib.sha256(b).hexdigest())


if __name__=='__main__':
    main()
