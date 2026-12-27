"""Compare task-level direct writes, warm starts, Adam and simple controls."""
import os
for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[env]='1'
import sys, csv, time, json, hashlib
from pathlib import Path
import numpy as np
from .kernel import forward, backward, write, flow, readout, ridge
from .cloud_digits import digits

SEEDS=(13,29,47,71,101)
CLOCK=time.perf_counter


def load(root,task,seed):
    path = Path(root)
    if task=='digits':
        a,b,c,d=digits(seed)
        from sklearn.model_selection import train_test_split
        train,val=train_test_split(np.arange(len(a)),test_size=.2,random_state=seed+723,stratify=b.argmax(1))
        order=np.r_[train,val]
        return np.concatenate([a[order],c]),np.concatenate([b[order],d]),np.arange(len(a)+len(c)),len(train),len(a)
    if task=='av':
        p=path/'model/clips.u8'
        assert hashlib.sha256(p.read_bytes()).hexdigest()=='34ae92f242d65289ad5c8b2ed0e3f06b880a4b77f648cbc004e2a6a9d083f176'
        a=np.fromfile(p,'u1').reshape(-1,243)
        x,y,who,tr,te=a[:,3:].reshape(-1,12,20).astype(float),np.eye(4)[a[:,2]]-.25,a[:,0],575,767
    elif task=='har':
        p=path/'transfer/har.npz'
        assert hashlib.sha256(p.read_bytes()).hexdigest()=='5c89e67442cca4780c9265fa79829fdb1beeb1bf6c6b7c5a79e020bae9bec9f9'
        a=np.load(p,allow_pickle=False)
        order=np.r_[np.argsort(np.isin(a['who'][:7352],[8,17,25,30]),kind='stable'),np.arange(7352,10299)]
        x,y,who,tr,te=a['x'][order].astype(float),np.eye(6)[a['y'][order]]-1/6,a['who'][order],5911,7352
    else:
        raise ValueError(task)
    assert not set(who[:tr])&set(who[tr:te]) and not set(who[:te])&set(who[te:])
    x=((x-x[:tr].mean((0,1)))/np.maximum(x[:tr].std((0,1)),1 if task=='av' else 1.e-6)).clip(-5,5)
    return x,y,who,tr,te


def risk(p,y):
    return np.mean(np.sum((p-y)**2,1))


def run(root,task,seed,mode,out):
    x,y,who,n,t=load(root,task,seed)
    a,b=x[:n],y[:n]
    pool='flat' if task=='digits' else 'stats'
    stages=(5,10,20,40,80,120,180,240)
    gain=1.5
    def record(name,steps,elapsed,v,z,lam,train_n):
        labels=y[t:].argmax(1)
        hit=(z.argmax(1)==labels)
        out.append(dict(task=task,seed=seed,kernel=mode,fit=name,steps=steps,fit_s=elapsed,
                 val_mse=risk(v,y[n:t]),val_acc=np.mean(v.argmax(1)==y[n:t].argmax(1)),
                 test_mse=risk(z,y[t:]),test_acc=hit.mean(),lam=lam,parameters=train_n))
        return z
    lambdas=(.00003,.0003,.003,.03)
    if mode=='ordinary':
        for key in ('flat','stats'):
            start=CLOCK()
            f=readout(a,key)
            sols=[ridge(f,b,L) for L in lambdas]
            val=readout(x[n:t],key)
            best=np.argmin([risk(val@w,y[n:t]) for w in sols])
            elapsed=CLOCK()-start
            w=sols[best]
            record(key,0,elapsed,val@w,readout(x[t:],key)@w,lambdas[best],w.size)
        return {}
    t0=CLOCK()
    init=write(a,b,mode,gain,pool,seed,lam=.0003)
    # Reuse the actual hidden trajectories when selecting the head penalty.
    ft=forward(a,init,mode,gain,pool)[1][1]
    fv=forward(x[n:t],init,mode,gain,pool)[1][1]
    heads=[ridge(ft,b,L)for L in lambdas]
    best=np.argmin([risk(fv@w,y[n:t]) for w in heads])
    init[-1]=heads[best]
    dt=CLOCK()-t0
    params=sum(w.size for w in init)
    pred=lambda w,x:forward(x,w,mode,gain,pool)[0]
    scores={'direct':record('direct',0,dt,fv@init[-1],pred(init,x[t:]),lambdas[best],params)}
    if mode not in ('hx','poly','leak'): return scores
    for recipe in ('cold','warm'):
        rng=np.random.default_rng(seed)
        w=[r.copy() for r in init] if recipe=='warm' else [rng.normal(0,s/np.sqrt(len(r)),r.shape) for r,s in zip(init,(.35,.65,.25))]
        rng=np.random.default_rng(seed+2000)
        m,v=[0.]*3,[0.]*3
        elapsed=0 if recipe=='cold' else dt
        checkpoints=[]
        lr=.003 if recipe=='cold' else .0003
        for i in range(1,stages[-1]+1):
            start=CLOCK()
            idx=rng.choice(n,96,replace=False)
            p,c=forward(a[idx],w,mode,gain,pool)
            dw,_=backward(w,c,(p-b[idx])/len(idx),pool)
            for k in range(3):
                m[k]=.9*m[k]+.1*dw[k]
                v[k]=.999*v[k]+.001*dw[k]**2
                w[k]-=lr*m[k]/(1-.9**i)/(np.sqrt(v[k]/(1-.999**i))+1.e-8)
            if i in stages:
                q=pred(w,x[n:t])
                checkpoints.append((risk(q,y[n:t]),i,[r.copy() for r in w],q))
            elapsed+=CLOCK()-start
            if i in stages:
                checkpoints[-1]+= (elapsed,)
        _,steps,copy,val,when=min(checkpoints,key=lambda r:r[0])
        # Report the whole selection budget, separately from first-hit.
        scores[recipe]=record(recipe,steps,elapsed,val,pred(copy,x[t:]),0.,params)
        out[-1]['at_selected_s']=when
        for threshold in ([.35,.30,.25] if task=='digits' else [.62,.56,.50] if task=='av' else [.35,.26,.20]):
            out[-1]['hit_'+str(threshold)]=next((e for mse,j,_,_,e in checkpoints if mse<=threshold),'')
    return scores


def main():
    root,task=sys.argv[1:3]
    dest=Path(sys.argv[3]);dest.mkdir(parents=True,exist_ok=True)
    out=[]; scores={}
    for seed in SEEDS:
        modes=['hx','poly','leak','no_call','no_risk','ordinary']
        np.random.default_rng(seed).shuffle(modes)
        for mode in modes:
            pred=run(root,task,seed,mode,out)
            if task!='digits':
                for k,v in pred.items():scores[f'{mode}_{k}_{seed}']=v
            print(task,seed,mode,round(out[-1]['test_acc'],4),flush=True)
        with (dest/(task+'.csv')).open('w',newline='')as f:
            w=csv.DictWriter(f,sorted(set().union(*(r.keys() for r in out))))
            w.writeheader();w.writerows(out)
    if scores: np.savez_compressed(dest/(task+'_scores.npz'),**scores)


if __name__=='__main__':
    main()
