"""Replicated time to a common validation objective, with counterfactual controls."""
from .paired import load
from .kernel import forward,write,backward
import csv,time
import numpy as np
from pathlib import Path
from sklearn.kernel_ridge import KernelRidge

# Exploratory follow-up on new splits. The thresholds are chosen before fitting here.
SEEDS=(1403,1481,1511,1649,1777)
TARGETS=(.35,.30,.25)
clock=time.perf_counter
def run(seed,mode,method,rate=.003):
    x,y,_,n,t=load('.', 'digits',seed)
    tr=x[:n];val=x[n:t];te=x[t:]
    steps=(5,10,20,40,80,120,180,240,320,480)
    kind='hx' if mode=='rbf' else mode
    data=[]
    t0=clock()
    c0=time.process_time()
    if mode=='rbf':
        # Scale chosen analytically for 64 pixels centered at shared normalizer.
        model=KernelRidge(kernel='rbf',alpha=.15,gamma=1./32)
        model.fit(tr.reshape(n,-1),y[:n])
        def score(X):return model.predict(X.reshape(len(X),-1))
    else:
        def score(X):return forward(X,w,kind,1.5,'flat')[0]
    def report(step):
        v=score(val)
        loss=float(np.sum((v-y[n:t])**2,1).mean())
        data.append([step,loss,clock()-t0,time.process_time()-c0])
    rng=np.random.default_rng(seed)
    if method=='direct':
        w=write(tr,y[:n],kind,1.5,'flat',seed,lam=3.e-5)
        report(0)
    elif method=='adam':
        dims=[(17,24),(49,24),(193,10)]
        w=[rng.normal(0,s/np.sqrt(a),(a,b)) for (a,b),s in zip(dims,(.35,.65,.25))]
        rng=np.random.default_rng(seed+2000)
        m,v=[0.]*3,[0.]*3
        for i in range(1,481):
            ids=rng.choice(n,96,replace=False)
            p,c=forward(tr[ids],w,kind,1.5,'flat')
            dw,_=backward(w,c,(p-y[ids])/len(ids),'flat')
            for k in range(3):
                m[k]=.9*m[k]+.1*dw[k]
                v[k]=.999*v[k]+.001*dw[k]**2
                w[k]-=rate*m[k]/(1-.9**i)/(np.sqrt(v[k]/(1-.999**i))+1.e-8)
            if i in steps:report(i)
    else:
        report(0)
    pred=score(te)
    end=float(np.mean(pred.argmax(1)==y[t:].argmax(1)))
    out=dict(seed=seed,mode=mode,method=method,final_acc=end,final_val=data[-1][1],
             final_s=data[-1][2],final_cpu=data[-1][3])
    for target in TARGETS:
        hit=next((r for r in data if r[1]<=target),['']*4)
        for k,r in zip(['step','mse','s','cpu'],hit):out[f'{target}_{k}']=r
    return out

if __name__=='__main__':
    out=[]
    for seed in SEEDS:
        pairs=[('hx','direct'),('poly','direct'),('hx','adam'),('poly','adam'),('rbf','kernel')]
        np.random.default_rng(seed).shuffle(pairs)
        for mode,method in pairs:
            r=run(seed,mode,method)
            print(seed,mode,method,r['final_acc'],flush=True)
            out.append(r)
            with (Path(__file__).parent/'results/latency.csv').open('w',newline='')as fp:
                wr=csv.DictWriter(fp,list(r));wr.writeheader();wr.writerows(out)
