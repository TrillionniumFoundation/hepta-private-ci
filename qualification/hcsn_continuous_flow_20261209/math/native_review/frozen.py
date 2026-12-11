"""Label-free continuation diagnostics at fixed whole-schedule checkpoints."""
from check import (Path,np,sys,os,json,sha,HERE,top,parse,K,MODES,softmax,schedule,apply,auxiliary)
from contraction import divergences

def continue_schedule(V,T,mode,coeff):
    # 1 original + 16 exploratory fixed-coefficient passes, no model refitting.
    x=V.copy()
    goal=softmax(T,axis=1)
    original=top(V)
    initial=np.ptp(softmax(V,axis=1)/goal,axis=1)
    history=[]
    err=0.
    for n in range(18):
        p=softmax(x,axis=1)
        div=divergences(p,goal)
        if n:
            err=max(err,float(np.max(div-prev)))
        if n in (0,1,2,3,5,9,17):
            ratio=np.ptp(p/goal,axis=1)/initial
            history.append(dict(passes=n,mean_divergence=div.mean(axis=0).tolist(),tv_max=float(div[:,2].max()),
                                ratio_max=float(ratio.max()),different_winner=int(sum(top(x)!=top(T))),
                                initial_winner_changed=int(sum(top(x)!=original))))
        if n==17:break
        prev=div
        for j,b in enumerate(schedule()):
            for k,pair in enumerate(b):
                x,_=apply(x,T,pair,mode,coeff[j,k])
    assert err<1e-11
    return dict(max_whole_pass_increase=err,checkpoints=history)

def stalled():
    x=np.array([[1.,1.,1.,0.,0.,0.,0.,0.,0.,0.]])
    t=np.arange(10.).reshape(1,-1)
    for mode in ['narrow','weak']:
        v=x.copy()
        for block in schedule():
            for p in block:
                v,_=apply(v,t,p,mode,1.)
        assert np.array_equal(x,v)
    return True

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    source=Path(sys.argv[2])
    assert sha(source)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    v,records=parse(source)
    _,target,_=auxiliary(Path(sys.argv[1]))
    out=dict(counterexample=stalled(),order=['KL(p||q)','KL(q||p)','TV'],paths={})
    for seed,T in target.items():
        out['paths'][seed]={}
        for mode in MODES:
            data=continue_schedule(v[K:],T[K:],mode,records[seed][3][mode][0])
            out['paths'][seed][mode]=data
            print(seed,mode,data['checkpoints'][-1],flush=True)
    (HERE/'FROZEN.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

