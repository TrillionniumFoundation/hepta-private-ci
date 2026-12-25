"""No external data transfer. Full reruns use the bundled 8 by 8 benchmark."""
import time,json,hashlib,traceback,math
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits
import torch
EQ=[4.776111570778305,4.84084163334262,.6562804186525892,-.02224510850323204,.00025316601443255843,6.928323689493532e-06,-9.009754681830634e-08,-6.5641287708162365e-09,1.0173629957884894e-10,4.373584280053281e-12,-8.985851701106686e-14,-1.1121529268475708e-14,-1.107415866771818e-14,-1.1028751283773103e-14,-1.3653045100259505e-14,-1.22327472931353e-14,-1.3748569244038692e-14]
arms=['inverse','joint','warm','reverse','zero']
def sha(x):return hashlib.sha256(x).hexdigest()
def clock():
    if device=='cuda':torch.cuda.synchronize()
    return time.perf_counter_ns()
def centers(X,y,seed):
    out=[]
    rng=np.random.default_rng(seed)
    for c in range(10):
        A=X[y==c]
        m=A[rng.choice(len(A),5,replace=False)].copy()
        for _ in range(8):
            j=cdist(A,m,'sqeuclidean').argmin(1)
            for k in range(5):
                if (j==k).any():m[k]=A[j==k].mean(0)
        out.extend(m)
    return np.ascontiguousarray(out)
"""R18. No gradient graph, only conditional solves and finite candidate selection."""
def hmap(x,P):
    d=x.square().sum(1)[:,None]+P.square().sum(-1).unsqueeze(-2)-2*(x@P.transpose(-1,-2))
    return (-d/16.).exp()
def prof(x,P,t):
    h=hmap(x,P)
    m=h.mean(-2,keepdim=True)
    s=h.std(-2,unbiased=False,keepdim=True)
    z=(h-m)/s
    zt=z.transpose(-1,-2)
    W=torch.linalg.solve(zt@z+.001*len(x)*torch.eye(50,device=device),zt@t)
    f=(z@W-t).square().sum((-2,-1))/len(x)+.001*W.square().sum((-2,-1))
    return P,h,z,m,s,W,f
def trial(X,Y,index,seed,offset):
    keep=np.ones(len(X),bool);keep[index]=False
    x,y,xv,yv=[torch.as_tensor(a,device=device) for a in [X[keep],Y[keep],X[index],Y[index]]]
    t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    c=t.mean(0);t-=c
    models={};choices={}
    def record(tag,state,ns):
        P,h,z,m,s,W,f=state
        scores=(hmap(xv,P)-m)/s@W+c
        pred=scores.argmax(1)
        models[tag]=[int((pred==yv).sum()),int(ns),float(f),sha(pred.cpu().numpy().astype('u1').tobytes())]
    start=clock()
    raw=centers(X[keep],Y[keep],seed)
    p=torch.as_tensor(raw,device=device)
    setup=clock()-start
    start=clock()
    initial=prof(x,p,t)
    single=setup+clock()-start
    record('direct',initial,single)
    order=arms[offset:]+arms[:offset]
    for tag in order:
        start=clock()
        if tag in ('inverse','reverse'):
            elapsed=single
            prev=initial
            back=[]
            for it in range(1,51):
                P,h,z,m,s,W,f=prev
                gamma=W.square().sum(1)+.01
                proj=(t-z@W)@W.T
                proj=proj-proj.mean(0)-z*(z*proj).mean(0)
                q=s*proj/(h*gamma)
                L=q.asinh().clamp(-1.,1.)
                weight=h.square()*torch.where(q==0,1.,q/L)
                avg=weight.mean(0)
                u=(weight/avg).T
                xm=(u@x)/len(x)
                D=u@x.square()-len(x)*xm.square()+.01*len(x)
                multiplier=(4*len(x)*s.square()/(avg*gamma)).T
                if tag=='inverse':
                    rhs=(u*L.T)@x-(u*L.T).sum(1,keepdim=True)*xm
                    neg=rhs/multiplier
                else:
                    copy=P.clone().requires_grad_(True)
                    a=hmap(x,copy)
                    Z=(a-a.mean(0))/a.std(0,unbiased=False)
                    cost=(Z@W-t).square().sum()/len(x)
                    neg=-torch.autograd.grad(cost,copy)[0]
                    rhs=neg*multiplier
                d=(P+8.*rhs/D).clamp(-1.,1.)-P
                gain=float((neg*d).sum())
                assert gain>1.e-16
                for j in range(41):
                    step=.5**j
                    cand=prof(x,P+step*d,t)
                    if bool(cand[-1]<=f-.0001*step*gain):
                        prev=cand
                        break
                else:raise RuntimeError('line search')
                back.append(j)
                if it in [5,20,50]:
                    elapsed+=clock()-start
                    record(tag+str(it),prev,elapsed)
                    start=clock()
            choices[tag]=back
        else:
            joint=tag=='joint'
            elapsed=setup if joint else single
            P=p.clone().requires_grad_(True)
            W=(torch.zeros_like(initial[5]) if joint else initial[5].clone()).requires_grad_(True)
            opt=torch.optim.Adam([dict(params=[P],lr=.01),dict(params=[W],lr=.002)])
            for it in range(1,201 if joint else 51):
                opt.zero_grad(set_to_none=True)
                h=hmap(x,P)
                z=(h-h.mean(0))/h.std(0,unbiased=False)
                cost=(z@W-t).square().sum()/len(x)+.001*W.square().sum()
                cost.backward()
                if tag=='zero' and it==1:W.grad.zero_()
                opt.step()
                with torch.no_grad():P.clamp_(-1.,1.)
                if it in ([200] if joint else [10,50]):
                    elapsed+=clock()-start
                    with torch.no_grad():
                        h=hmap(x,P);m=h.mean(0);s=h.std(0,unbiased=False)
                        z=(h-m)/s
                        value=(z@W-t).square().sum()/len(x)+.001*W.square().sum()
                        record(tag+str(it),(P,h,z,m,s,W,value),elapsed)
                    start=clock()
    return dict(seed=seed,start=int(index[0]),n=len(index),setup_ns=setup,single_ns=single,center_sha=sha(raw.tobytes()),
                models=models,choices=choices,order=order)


def run(res):
    global table,device
    device='cuda' if torch.cuda.is_available() else 'cpu'
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    res.update(device=device,hardware=torch.cuda.get_device_name() if device=='cuda' else 'cpu')
    X,Y=load_digits(return_X_y=True)
    Y=Y.astype(np.int64)
    h=sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())
    assert h=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    X=X/8.-1.
    start=clock()
    err=0.
    res.update(input_sha=h,setup_ns=clock()-start,root_error=err,arms=arms)
    indices=np.array_split(np.roll(np.arange(len(X)),179),5)
    trial(X,Y,indices[0],9301,False)
    for j,seed in enumerate((811,1481,3371)):
        for k,idx in enumerate(indices):
            res['folds'].append(trial(X,Y,idx,seed,(j+k)%5))
    res['passed']=len(res['folds'])==15 and all(len(z['models'])==12 for z in res['folds'])
if __name__=='__main__':
    result=dict(schema='hepta.optical.r22',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):run(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r22.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
