"""No external data transfer. Full reruns use the bundled 8 by 8 benchmark."""
import time,json,hashlib,traceback,math
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits
import torch
EQ=[4.776111570778305,4.84084163334262,.6562804186525892,-.02224510850323204,.00025316601443255843,6.928323689493532e-06,-9.009754681830634e-08,-6.5641287708162365e-09,1.0173629957884894e-10,4.373584280053281e-12,-8.985851701106686e-14,-1.1121529268475708e-14,-1.107415866771818e-14,-1.1028751283773103e-14,-1.3653045100259505e-14,-1.22327472931353e-14,-1.3748569244038692e-14]
arms=['inverse','closed','reverse','cached','adaptive']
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
"""R23. Reuse the accepted forward graph in the autograd control."""
def cacheprof(x,P,t,cached):
    if not cached:return prof(x,P,t)
    leaf=P.detach().requires_grad_(True)
    a=hmap(x,leaf)
    mu=a.mean(-2,keepdim=True)
    sd=a.std(-2,unbiased=False,keepdim=True)
    Z=(a-mu)/sd
    with torch.no_grad():
        z=Z.detach()
        W=torch.linalg.solve(z.T@z+.001*len(x)*torch.eye(50,device=device),z.T@t)
        f=(z@W-t).square().sum()/len(x)+.001*W.square().sum()
    return leaf.detach(),a.detach(),z,mu.detach(),sd.detach(),W,f,Z,leaf

def trial(X,Y,index,seed,offset):
    keep=np.ones(len(X),bool);keep[index]=False
    x,y,xv,yv=[torch.as_tensor(a,device=device) for a in [X[keep],Y[keep],X[index],Y[index]]]
    t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    c=t.mean(0);t-=c
    models={};choices={};order=[]
    start=clock()
    raw=centers(X[keep],Y[keep],seed)
    p=torch.as_tensor(raw,device=device)
    setup=clock()-start
    for repeat in range(3):
        j=(offset+repeat)%5
        for tag in arms[j:]+arms[:j]:
            order.append(tag)
            start=clock()
            use=tag in ('cached','adaptive')
            prev=cacheprof(x,p,t,use)
            back=[]
            for it in range(20):
                P,h,z,m,s,W,f=prev[:7]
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
                    if tag=='closed':
                        neg=((h*proj).T@x)/(4*len(x)*s.T)
                    else:
                        if use and len(prev)==9:
                            Z,leaf=prev[7:9]
                        else:
                            leaf=P.clone().requires_grad_(True)
                            a=hmap(x,leaf)
                            Z=(a-a.mean(0))/a.std(0,unbiased=False)
                        cost=(Z@W-t).square().sum()/len(x)
                        neg=-torch.autograd.grad(cost,leaf)[0]
                    rhs=neg*multiplier
                d=(P+8.*rhs/D).clamp(-1.,1.)-P
                gain=float((neg*d).sum())
                assert gain>1.e-16
                for j in range(41):
                    step=.5**j
                    cand=cacheprof(x,P+step*d,t,use and (tag!='adaptive' or (j>0 and it<19)))
                    if bool(cand[6]<=f-.0001*step*gain):
                        prev=cand
                        break
                else:raise RuntimeError('line search')
                back.append(j)
            ns=setup+clock()-start
            P,h,z,m,s,W,f=prev[:7]
            scores=(hmap(xv,P)-m)/s@W+c
            pred=scores.argmax(1)
            record=[int((pred==yv).sum()),float(f),sha(pred.cpu().numpy().astype('u1').tobytes())]
            if repeat==0:
                models[tag]=record+[[]]
                choices[tag]=back
            else:
                assert models[tag][:3]==record and choices[tag]==back
            models[tag][-1].append(ns)
    return dict(seed=seed,start=int(index[0]),n=len(index),setup_ns=setup,
                models=models,choices=choices,order=order)


def run(res,shift,seeds):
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
    indices=np.array_split(np.roll(np.arange(len(X)),shift),5)
    trial(X,Y,indices[0],9301,False)
    for j,seed in enumerate(seeds):
        for k,idx in enumerate(indices):
            res['folds'].append(trial(X,Y,idx,seed,(j+k)%5))
    res['passed']=len(res['folds'])==15 and all(len(z['models'])==5 for z in res['folds'])

if __name__=='__main__':
    import zipfile
    with zipfile.ZipFile('schedule.zip','w',compression=zipfile.ZIP_DEFLATED) as zf:
        for shift,seeds in [(179,(811,1481,3371)),(71,(229,1289,2179))]:
            result=dict(schema='hepta.optical.r25',torch=str(torch.__version__),passed=False,folds=[],shift=shift)
            try:
                with threadpool_limits(1):run(result,shift,seeds)
            except Exception:
                result['error']=traceback.format_exc()[-1400:]
            zf.writestr('schedule_%d.json'%shift,json.dumps(result,allow_nan=False))
            print(result['passed'])
