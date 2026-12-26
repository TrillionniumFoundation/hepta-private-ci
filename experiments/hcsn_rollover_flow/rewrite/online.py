"""Compare replay and sequential writes on the same two-layer boundary encoder."""
import os
import sys
sys.dont_write_bytecode = True
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import time, csv, argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from threadpoolctl import threadpool_limits
from sklearn.model_selection import train_test_split
from flow.paired import load
from flow.kernel import lag, flow, inverse, readout, forward, backward, write, ridge

WARM, SIZE, WIDTH = 333, 102, 24
K, G, POOL = 'hx', 1.5, 'flat'
SEEDS=(13,29,47,71,101)
METHODS=('refit','replay','stale','periodic','locked1','fixed_full','fixed_gram','fixed_rls','adam')
LAMBDA=3e-4


def scaffold(x,y,seed):
    rng=np.random.default_rng(seed)
    spec=[]
    for i in range(2):
        a=lag(x)
        scale=np.maximum(a[:,:,:-1].std((0,1)),.01)
        rnd=rng.standard_normal((len(scale),WIDTH))
        sup=ridge(a,np.broadcast_to(y[:,None,:],(*a.shape[:2],y.shape[-1])),.003)
        v=(a[:,:,:-1]/scale) @ rnd
        v[:,:,:10]=a@sup
        spec.append((scale,rnd,sup,v.mean((0,1)),np.maximum(v.std((0,1)),1.e-6)))
        z=desired(a,spec[-1])
        w=ridge(a,z,1.e-5)
        x=flow(a@w,K,G)[0]
    return spec


def desired(a,spec):
    scale,rnd,sup,mu,sd=spec
    v=(a[:,:,:-1]/scale)@rnd
    v[:,:,:10]=a@sup
    target=.22*np.tanh((v-mu)/sd)
    for i in range(1,v.shape[1]):
        target[:,i]=.65*target[:,i]+.35*target[:,i-1]
    return inverse(target,K,G)


def stats(a,b,layer,prior=None):
    a=a.reshape(-1,a.shape[-1])
    b=b.reshape(-1,b.shape[-1])
    if prior is None:
        strength=WARM*(8.e-5 if layer<2 else LAMBDA)
        mat=strength*np.eye(a.shape[1])
        mat[-1,-1]=0.
        rhs=np.zeros((a.shape[1],b.shape[1]))
    else:
        mat,rhs=prior
    mat=mat+a.T@a
    rhs=rhs+a.T@b
    cf=cho_factor(mat,lower=True)
    return cho_solve(cf,rhs),(mat,rhs),cf


def woodbury(w,p,z,y):
    v=p@z.T
    gain=cho_solve(cho_factor(np.eye(len(z))+z@v,lower=True),v.T).T
    new=p-gain@v.T
    return w+gain@(y-z@w), .5*(new+new.T)


def initial(x,y,seed):
    spec=scaffold(x,y,seed)
    w=[]; gs=[]
    for j in range(2):
        a=lag(x)
        layer,st,_=stats(a,desired(a,spec[j]),j)
        gs.append(st)
        w.append(layer)
        x=flow(a@layer,K,G)[0]
    h=readout(x,POOL)
    layer,st,cf=stats(h,y,2)
    gs.append(st)
    w.append(layer)
    inv=cho_solve(cf,np.eye(len(layer)))
    return spec,w,gs,inv,h


def advance(name,state,spec,x,y,seed,it):
    old,gs,p,hist,m,v=state
    a=x[-SIZE:]
    b=y[-SIZE:]
    if name=='refit':
        return write(x,y,K,G,POOL,seed,lam=LAMBDA),None,None,None,None,None
    if name=='adam':
        pred,cache=forward(a,old,K,G,POOL)
        grad,_=backward(old,cache,(pred-b)/SIZE,POOL)
        w=[]
        for j in range(3):
            m[j]=.9*m[j]+.1*grad[j]
            v[j]=.999*v[j]+.001*grad[j]**2
            w.append(old[j]-.0003*(m[j]/(1-.9**it))/(np.sqrt(v[j]/(1-.999**it))+1.e-8))
        return w,None,None,None,m,v
    if name.startswith('fixed'):
        for layer in old[:2]:
            a=flow(lag(a)@layer,K,G)[0]
        z=readout(a,POOL)
        if name=='fixed_rls':
            head,p=woodbury(old[2],p,z,b)
        elif name=='fixed_full':
            hist=np.vstack((hist,z))
            head,_,_=stats(hist,y,2)
        else:
            head,gs[2],_=stats(z,b,2,gs[2])
        return old[:2]+[head],gs,p,hist,None,None
    w=[]
    # replay rebuilds the upper transformation on the complete prefix.
    # locked1 freezes layer 1, only replaying the second state and head.
    refresh=(name=='replay' or (name=='periodic' and it%3==0))
    h=x if name=='refit_fixed_targets' else a
    for j in range(2):
        design=lag(h)
        if j==0 and name=='locked1':
            layer=old[0]
        else:
            prior=None if ((j==1 and refresh) or name=='refit_fixed_targets') else gs[j]
            layer,gs[j],_=stats(design,desired(design,spec[j]),j,prior)
        w.append(layer)
        if j==0 and refresh:
            design=lag(x)
        if j==1 and name=='locked1':
            hist=np.concatenate((hist,design))
            design=hist
        h=flow(design@layer,K,G)[0]
    z=readout(h,POOL)
    if refresh or name in ('locked1','refit_fixed_targets'):
        head,_,cf=stats(z,y,2)
        if name=='periodic':
            p=cho_solve(cf,np.eye(len(head)))
    else:
        head,p=woodbury(old[2],p,z,b)
    w.append(head)
    return w,gs,p,hist,None,None


def run(seed,order):
    x,y,_,n,t=load('.', 'digits',seed)
    assert n==WARM+8*SIZE
    init,stream=train_test_split(np.arange(n),train_size=WARM,stratify=y[:n].argmax(1),random_state=seed+908)
    if order=='by_class':
        stream=stream[np.argsort(y[stream].argmax(1),kind='stable')]
    ids=np.r_[init,stream]
    tr=x[ids]; labels=y[ids]
    start=time.perf_counter()
    spec,w,gs,p,h=initial(tr[:WARM],labels[:WARM],seed)
    start_ms=1000*(time.perf_counter()-start)
    original=write(tr[:WARM],labels[:WARM],K,G,POOL,seed,lam=LAMBDA)
    warm_err=max(np.max(np.abs(u-v)) for u,v in zip(w,original))
    assert warm_err<1.e-8
    methods=list(METHODS)+['refit_fixed_targets']
    states={}
    for key in methods:
        hist=h if key=='fixed_full' else None
        if key=='locked1':
            hist=lag(flow(lag(tr[:WARM])@w[0],K,G)[0])
        states[key]=(w,list(gs),p,hist,[0.]*3,[0.]*3)
    rng=np.random.default_rng(seed+8320)
    rows=[]
    for step in range(1,9):
        rng.shuffle(methods)
        end=WARM+step*SIZE
        local={}
        for key in methods:
            start=time.perf_counter()
            cpu=time.process_time()
            states[key]=advance(key,states[key],spec,tr[:end],labels[:end],seed,step)
            used_cpu=(time.process_time()-cpu)*1000
            ms=(time.perf_counter()-start)*1000
            local[key]=dict(seed=seed,order=order,step=step,n=end,method=key,warm_ms=start_ms,
                            warm_error=warm_err,wall_ms=ms,cpu_ms=used_cpu)
        # Evaluation is never used for candidate selection or an optimizer update.
        check={}
        if step in (1,3,6,8):
            for key in methods:
                z=forward(x[n:t],states[key][0],K,G,POOL)[0]
                check[key]=z
                local[key].update(val_acc=np.mean(z.argmax(1)==y[n:t].argmax(1)),
                            val_mse=np.mean(np.sum((z-y[n:t])**2,axis=1)))
                if step==8:
                    xt=forward(x[t:],states[key][0],K,G,POOL)[0]
                    local[key].update(test_acc=np.mean(xt.argmax(1)==y[t:].argmax(1)),
                                    test_mse=np.mean(np.sum((xt-y[t:])**2,axis=1)))
        for key in methods:
            compare='fixed_full' if key.startswith('fixed') else 'refit_fixed_targets'
            reference=states[compare][0]
            errors=[np.linalg.norm(u-v)/max(1.e-12,np.linalg.norm(v))
                    for u,v in zip(states[key][0],reference)]
            row=local[key]
            row.update(reference=compare,rel_w1=errors[0],rel_w2=errors[1],rel_head=errors[2])
            if check:
                row.update(val_logits_rmse=np.sqrt(np.mean((check[key]-check[compare])**2)),
                           disagreements=np.count_nonzero(check[key].argmax(1)!=check[compare].argmax(1)))
            if key in ('fixed_rls','fixed_gram','replay') or (key=='periodic' and step%3==0):
                if max(errors)>1.e-7:
                    raise ArithmeticError((key,step,errors))
            rows.append(row)
    return rows


def save(rows,path):
    columns=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,columns,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--seeds',type=int,nargs='+',default=SEEDS)
    parser.add_argument('--out',type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for seed in args.seeds:
        for order in ('random','by_class'):
            rows.extend(run(seed,order))
            save(rows,args.out/'updates.csv')
            print(seed,order,flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=1):
        main()
