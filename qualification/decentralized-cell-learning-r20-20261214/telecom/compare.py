"""Equal observation and feasible-action interface. Exploratory CPU benchmark."""
import run
import argparse, json, hashlib, sys, platform
from pathlib import Path
from time import perf_counter
from collections import defaultdict,Counter
import numpy as np
from world import Suite, ACTIONS, act, observe
from repair import features
from shift import SETS,inject,training
from bitfit import train

def predict(params,x):
    if len(params)==1:
        a=params[0]
        return x@a[:-1]+a[-1]
    u,b,v,c=params
    return np.tanh(x@u+b)@v+c

def bp(x,y,width,steps,seed):
    rng=np.random.default_rng(seed)
    x=x.astype(float)
    n,p=x.shape
    k=y.shape[1]
    def weight(a,b):
        return rng.normal(0,1/np.sqrt(a),(a,b))
    if width:
        par=[weight(p,width),np.zeros(width),weight(width,k),np.zeros(k)]
    else:
        x=np.column_stack([x,np.ones(n)])
        par=[weight(p+1,k)]
    m=[np.zeros_like(v) for v in par]
    r=[np.zeros_like(v) for v in par]
    for t in range(1,steps+1):
        if width:
            h=np.tanh(x@par[0]+par[1])
            logits=h@par[2]+par[3]
        else:
            logits=x@par[0]
        e=(1/(1+np.exp(-logits))-y)/n
        if width:
            d=(e@par[2].T)*(1-h*h)
            grads=(x.T@d,d.sum(0),h.T@e,e.sum(0))
        else:
            grads=(x.T@e,)
        for j,g in enumerate(grads):
            m[j]*=0.9
            m[j]+=0.1*g
            r[j]*=0.999
            r[j]+=0.001*g*g
            par[j]-=0.03*(m[j]/(1-0.9**t))/(np.sqrt(r[j]/(1-0.999**t))+1e-8)
    return par

def ridge(x,y):
    a=np.column_stack([x,np.ones(len(x))])
    w=np.linalg.solve(a.T@a+2*np.eye(a.shape[1]),a.T@y)
    w[-1]-=0.5
    return [w]

def benchmark(x,y):
    funcs=dict(bit2=lambda:[train(x,y,2)],bit3=lambda:[train(x,y,3)],ridge=lambda:ridge(x,y))
    for width in (0,32):
        for steps in (8,32,128,512):
            for seed in (17,37,71):
                funcs[f'bp{width}_{steps}_{seed}']=lambda a=width,b=steps,c=seed:bp(x,y,a,b,c)
    costs={k:dict(fit_ms=[],predict_ms=[]) for k in funcs}
    models={}
    rng=np.random.default_rng(444)
    for epoch in range(6):
        for name in rng.permutation(list(funcs)):
            start=perf_counter()
            par=funcs[name]()
            ms=(perf_counter()-start)*1000
            start=perf_counter()
            for step in range(20):out=predict(par,x)
            pred_ms=(perf_counter()-start)*50
            item=costs[name]
            if epoch:
                assert all(np.array_equal(a,b) for a,b in zip(models[name],par))
                item['fit_ms'].append(ms)
                item['predict_ms'].append(pred_ms)
            else:
                item.update(train_err=int(((out>0)!=y).sum()),bytes=sum(a.nbytes for a in par))
                models[str(name)]=par
    return models,costs

def held(s,models,split):
    counts=defaultdict(Counter)
    sims=0
    for k in s.groups[split]:
        goal=s.goal(k)
        ref=run.reference(s,k)
        gold=set(ref)-{None}
        for label,indices in [('original',()),('joint',SETS[goal[0]])]:
            z=features(goal,observe(inject(s,k,indices)))
            x=np.array(list(z.values()),dtype=float)
            cache={}
            for name,par in models.items():
                seq=[ACTIONS[i] for i in np.flatnonzero(predict(par,x)>0)]
                if not z['abroad'] and 'enable_roaming' in seq:seq.remove('enable_roaming')
                if not z['active'] or z['locked'] or len(seq)>12:seq=[]
                key=tuple(seq)
                if key not in cache:
                    w=inject(s,k,indices)
                    for v in seq:act(w,v)
                    cache[key]=int(s.score(w,k))
                    sims+=1
                ok=cache[key]
                extras=set(seq)-gold
                counts[label+'/'+name].update(n=1,success=ok,clean=int(ok and not extras),
                    extra=len(extras),writes=len(seq),exact=int(None not in ref and set(seq)==gold))
    return dict(scores=counts,unique_sims=sims)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    s=Suite(a.repo)
    start=perf_counter()
    x,y=training(s,True)
    common=perf_counter()-start
    models,costs=benchmark(x,y)
    print(common,[(k,v['train_err'],round(float(np.median(v['fit_ms'])),2)) for k,v in costs.items() if k.endswith('17') or not k.startswith('bp')],flush=True)
    result=dict(python=sys.version.split()[0],numpy=np.__version__,arch=platform.machine(),
         shared_seconds=common,train=[len(x),x.shape[1],y.shape[1]],timings=costs,
         twice_weights=models['bit3'][0].tolist())
    for split in ('test','extra'):
        result[split]=held(s,models,split)
        print(split,result[split]['unique_sims'],result[split]['scores']['joint/bit3'],flush=True)
    (a.out/'compare.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
