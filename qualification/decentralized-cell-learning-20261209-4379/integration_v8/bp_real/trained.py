"""Class prediction using two trainable maps vs direct two-map construction. Single-thread CPU."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'teacher'))
from smallio import *
from scipy.sparse import csr_matrix
import time
from threadpoolctl import threadpool_limits
SEEDS=[4401,4402,4403];EPOCHS={1,2,4,8,12,20}
RIDGES=(.03,.3,3.,30.,300.)
def fg(X,Y,w,A,B,loss):
    h=np.tanh(X@A)
    f=h@B
    if loss=='ce':
        logits=f-f.max(1)[:,None]
        exp=np.exp(logits);den=exp.sum(1)
        obj=w@(np.log(den)-(Y*logits).sum(1))
        R=exp/den[:,None]-Y
    else:
        R=f-Y;obj=.5*(w@(R*R).sum(1))
    delta=w[:,None]*R
    return obj,h.T@delta,X.T@((delta@B.T)*(1-h*h))
def finite():
    g=np.random.default_rng(345)
    X=csr_matrix(g.normal(size=(13,9)));Y=np.eye(4)[g.integers(4,size=13)]
    w=g.random(13)
    A=g.normal(size=(9,16));B=g.normal(size=(16,4));out={}
    for kind in ('mse','ce'):
        v,gb,ga=fg(X,Y,w,A,B,kind)
        errors=[]
        for _ in range(12):
            a=g.normal(size=A.shape);b=g.normal(size=B.shape)
            t=1.e-6
            q=[fg(X,Y,w,A+h*a,B+h*b,kind)[0]for h in (-t,t)]
            deriv=(q[1]-q[0])/(2*t)
            ref=(ga*a).sum()+(gb*b).sum()
            errors.append(float(abs(deriv-ref)/(1+abs(ref))))
        out[kind]=max(errors)
        assert out[kind]<5.e-7
    return out
def bank(X,Y,w):
    G,H=mass(X,Y,w)
    return 4*np.hstack([direct(G,H,r)for r in RIDGES[1:]])
def init(X,Y,seed):
    rng=np.random.default_rng(seed)
    k=Y.shape[1]
    return rng.normal(0,math.sqrt(2/(X.shape[1]+4*k)),(X.shape[1],4*k)),rng.normal(0,math.sqrt(2/(5*k)),(4*k,k))
def outputs(A,B,U):
    return (np.tanh(U@A)@B).argmax(1)
def train(d):
    X,Y,w=d.batch(d.train())
    idx,V,validation=d.judge('dev')
    # Exact equal group, source and trajectory weights for fast validation.
    wv=episode_weight([d.keys[i] for i in idx]);wv/=wv.sum()
    yv=d.y[idx]
    models=defaultdict(lambda:defaultdict(list));rows=defaultdict(lambda:defaultdict(list))
    def log(family,key,A,B,t):
        vals=(outputs(A,B,V)==yv)
        if not rows[family][key]:assert abs(wv@vals-validation(outputs(A,B,V))['score'])<1.e-12
        rows[family][key].append(dict(held_dev=float(wv@vals),seconds=t))
        models[family][key].append((A.copy(),B.copy()))
    for seed in SEEDS:
        start=perf_counter();L=bank(X,Y,w);tbank=perf_counter()-start
        start=perf_counter();A0,B0=init(X,Y,seed);t0=perf_counter()-start
        for method,A,setup in [('random',A0,t0),('analytic',L,tbank)]:
            start=perf_counter();H=np.tanh(X@A)
            G=H.T@(H*w[:,None]);J=H.T@(Y*w[:,None])
            t=setup+perf_counter()-start
            for r in RIDGES:
                start=perf_counter();B=direct(G,J,r)
                log(method,str(r),A,B,t+perf_counter()-start)
        for loss,warm in [('mse',False),('ce',False),('ce',True)]:
            for lr in (.003,.01):
                s0=perf_counter()
                A=(L if warm else A0).copy();B=B0.copy()
                g=np.random.default_rng(seed+1)
                ma,mb,va,vb=[np.zeros_like(z)for z in (A,B,A,B)]
                n=len(w);wn=w*(len(w)/w.sum());step=0
                seconds=perf_counter()-s0+t0+(tbank if warm else 0)
                for ep in range(1,21):
                    t=perf_counter()
                    seq=g.permutation(n)
                    for start in range(0,n,128):
                        ii=seq[start:start+128];step+=1
                        _,gb,ga=fg(X[ii],Y[ii],wn[ii]/len(ii),A,B,loss)
                        for p,m,v,grad in [(A,ma,va,ga),(B,mb,vb,gb)]:
                            m*=.9;m+=.1*grad
                            v*=.999;v+=.001*grad*grad
                            p*=1-lr*.005
                            p-=(lr/(1-.9**step))*m/(np.sqrt(v/(1-.999**step))+1.e-8)
                    seconds+=perf_counter()-t
                    if ep in EPOCHS:log('bp_'+loss+('_bank' if warm else ''),f'{lr}@{ep}',A,B,seconds)
        print(d.dm,seed,'trained',flush=True)
    winner={m:max(kv,key=lambda k:np.mean([s['held_dev']for s in kv[k]])) for m,kv in rows.items()}
    return {m:models[m][k]for m,k in winner.items()},dict(chosen=winner,dev=rows)
def run():
    start=perf_counter();info={'checks':finite(),'plan':sha((ROOT/'plan.json').read_bytes())}
    data,_=dataset('dev')
    models={}
    for dm,d in data.items():models[dm],info[dm]=train(d)
    info['dev_total_seconds']=perf_counter()-start
    (ROOT/'selection.json').write_text(json.dumps(info,indent=1,sort_keys=True)+'\n')
    del data
    test,_=dataset('test');result={};profiles=defaultdict(lambda:[{}for s in SEEDS])
    for dm,d in test.items():
        _,U,score=d.judge('test')
        result[dm]={}
        for m,candidates in models[dm].items():
            scores=[]
            for j,(A,B)in enumerate(candidates):
                z=score(outputs(A,B,U))
                profiles[m][j].update(z.pop('by'));scores.append(z)
            result[dm][m]=dict(metrics=scores,
                seconds=np.median([row['seconds']for row in info[dm]['dev'][m][info[dm]['chosen'][m]]]))
    avg={m:{p:np.mean([g[p] for g in groups])for p in groups[0]}for m,groups in profiles.items()}
    original=json.loads((D/'transfer.json').read_bytes())
    for m in ('gs','logistic'):
        avg[m]={p:v for dm in original['domains'].values()for p,v in dm['metrics'][m]['by'].items()}
    out=dict(selection_sha=sha((ROOT/'selection.json').read_bytes()),domains=result,
             by_seed={m:[np.mean(list(g.values()))for g in sets]for m,sets in profiles.items()},
             means={k:np.mean(list(v.values()))for k,v in avg.items()},
             vs_analytic={m:paired(v,avg['analytic'])for m,v in avg.items()})
    (ROOT/'result.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    print(out['means'],flush=True)
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
