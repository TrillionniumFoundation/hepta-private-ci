"""Matched published synthetic models, independent constructions and gradient controls."""
import json,sys,hashlib,importlib.util,collections,time,platform
from pathlib import Path
import numpy as np
from solvers import decoder,delay,proposals
HERE=Path(__file__).resolve().parent
REV='8b6c71790a189a5f3482e10f3c270d0d74dd2723'
FILES={'tr02_super_lib/net.py':'2c12278fe09b39185f7ac4067184e3a98fa0dd56cf944d57b36fb356b2f2b792',
       'tr04_horizon_lib/env.py':'3439fbd28b666ceb84e7d6305f5e36c4d6d4e8f76b8b62d15679a1d06ca47a9d',
       'tr02_super.py':'22b0908bce9a1974faf57dfff12d04dad2d7b7af4880981d94b57e0fcf72bf0b',
       'tr04_horizon.py':'8c6d35d807d7a83b5b0b3a475a5002ccdd43f25398d2e1797af3f8d4e640f83d'}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def sources(root):
    parent=root/'weightbench'/'tracks'
    modules=[]
    for k,pin in FILES.items():
        file=parent/k
        assert digest(file)==pin
        if '_lib/' in k:
            spec=importlib.util.spec_from_file_location(file.stem,file)
            m=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            modules.append(m)
    return modules

def bp_readout(E,D):
    y=np.eye(E.shape[1])
    x=D.copy()
    eig=np.linalg.eigvalsh(E@E.T)
    step=2./(eig[0]+eig[-1])
    for _ in range(256):x-=step*((x@E-y)@E.T)
    return x-D

def derivatives(e,d,v,targets):
    a=e@v
    h=np.maximum(a,0.)
    z=d@h
    u=z-z.max(0,keepdims=True)
    p=np.exp(u);p/=p.sum(0,keepdims=True)
    n=len(targets)
    loss=-np.log(p[targets,np.arange(n)]).mean()
    p[targets,np.arange(n)]-=1.
    p/=n
    return loss,((d.T@p)*(a>0))@v.T,p@h.T

def bp(E,D,v,y,joint):
    e=E.copy();d=D.copy()
    first=[np.zeros_like(x) for x in (e,d)]
    second=[a.copy() for a in first]
    for i in range(1,257):
        loss,ge,gd=derivatives(e,d,v,y)
        assert np.isfinite(loss)
        for j,(param,g) in enumerate(((e,ge),(d,gd))):
            if j==0 and not joint:continue
            first[j]=.9*first[j]+.1*g
            second[j]=.999*second[j]+.001*g*g
            param-=.02*(first[j]/(1-.9**i))/(np.sqrt(second[j]/(1-.999**i))+1.e-8)
    return e-E,d-D

def as_written(x):return x.astype(np.float32).astype(np.float64)
def readout(N,seed,K):
    sample=N.generate(K,seed)
    e,d=[as_written(sample[k]) for k in ('enc','dec')]
    arms,proof=decoder(e,d)
    arms['gd']=bp_readout(e,d)
    floor=N.recovery_error(e,d)
    best=N.ceiling_error(e)
    assert abs(best-(K-e.shape[0]))<1.e-9
    assert abs(N.recovery_error(e,d+arms['rank1'])-best-proof['rank_remaining'])<1.e-8
    assert abs(N.recovery_error(e,d+arms['sparse'])-floor+proof['sparse_gain'])<1.e-8
    assert np.count_nonzero(arms['sparse'])<=len(e)
    result={}
    for name,change in arms.items():
        u=as_written(change)
        score=N.recovery_error(e,d+u)
        real=N.recovery_error(e,as_written(d+u))
        result[name]=dict(base=floor,loss=score,min_error=best,excess=score-best,
             s=N.normalised_gain(floor,score,best),floor_hits=int(abs(score-best)<1e-8),
             words=int(np.count_nonzero(u)),fro=float(np.linalg.norm(u)),storage_error=abs(score-real),
             rank_real=int(np.linalg.matrix_rank(change)),rank_after_rounding=int(np.linalg.matrix_rank(u)))
    return result

def control(E,seed,H):
    sample=E.generate(seed);P,R=sample['P'],sample['R']
    n,A=R.shape
    e,d=map(as_written,E.init_network(seed,n,A,H))
    edits,margin=proposals(e,d,P,R,H)
    rule=delay(P,R,H)
    assert np.array_equal(rule,E.optimal_table(P,R,H))
    goal=np.repeat(rule,A**(H-1))
    v=E.observations(n,A,H)
    for j in (False,True):
        edits['bp_all' if j else 'bp_last']=bp(e,d,v,goal,j)
    g0=E.gain(P,R,np.zeros_like(goal),H)
    best=E.ceiling(P,R,H)
    assert best>g0
    def act(z,t):
        a=E.policy_actions(z,t,n,A,H)
        assert a.shape==goal.shape
        return a
    result={}
    for name,(de,dd) in edits.items():
        de,dd=map(as_written,(de,dd))
        ef,df=e+de,d+dd
        a=act(ef,df)
        gain=E.gain(P,R,a,H)
        b=act(as_written(ef),as_written(df))
        miss=int(np.sum(a!=goal))
        writes=int(np.count_nonzero(de)+np.count_nonzero(dd))
        if name in ('sparse','static'):
            assert writes<=n+1
        z=df@np.maximum(ef@v,0.)
        smallest=float(((z[1]-z[0])*(2*goal-1)).min())
        result[name]=dict(gain=gain,floor=g0,best=best,regret=best-gain,s=E.normalised_gain(gain,g0,best),
          misses=miss,all_actions=int(miss==0),achieves=int(abs(gain-best)<1.e-9),
          storage_flips=int(np.sum(a!=b)),words=writes,fro=float(np.linalg.norm(de)+np.linalg.norm(dd)),
          minimum_gap=smallest,word_max=max(float(abs(de).max()),float(abs(dd).max())))
    return result

def summarize(items):
    out={}
    for name in items[0]:
        temp=out[name]={}
        for k in items[0][name]:
            x=np.array([w[name][k] for w in items])
            if k in ('floor_hits','storage_flips','misses','all_actions','achieves'):
                temp[k]=int(x.sum())
            else:
                temp[k]=[float(x.min()),float(x.mean()),float(x.max())]
        temp['seed_0']=items[0][name]
    return out
def main(root):
    net,env=sources(root)
    seeds=range(64)
    out=dict(rev=REV,upstream=FILES,pins={p:digest(HERE/p) for p in ['PROTOCOL.md','solvers.py','run.py']},
             numpy=np.__version__,python=platform.python_version(),seed_range=[0,63],timing=False,
             leaderboard=False,superposition={},horizon={})
    for key,f,mod,sizes in [('superposition',readout,net,(1,2,4,8)),('horizon',control,env,(1,2,4))]:
        for n in sizes:
            sample=[f(mod,s,n) for s in seeds]
            out[key][str(n)]=summarize(sample)
            print(key,n,'complete',file=sys.stderr,flush=True)
    print(json.dumps(out,sort_keys=True,separators=(',',':'),allow_nan=False))
if __name__=='__main__':
    if not __debug__:raise ValueError('enable assertions')
    main(Path(sys.argv[1]))
