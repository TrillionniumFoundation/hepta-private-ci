"""No external data transfer. Full reruns use the bundled 8 by 8 benchmark."""
import time,json,hashlib,traceback,math
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits
import torch
EQ=[4.776111570778305,4.84084163334262,.6562804186525892,-.02224510850323204,.00025316601443255843,6.928323689493532e-06,-9.009754681830634e-08,-6.5641287708162365e-09,1.0173629957884894e-10,4.373584280053281e-12,-8.985851701106686e-14,-1.1121529268475708e-14,-1.107415866771818e-14,-1.1028751283773103e-14,-1.3653045100259505e-14,-1.22327472931353e-14,-1.3748569244038692e-14]
arms=['response','square','aligned','label']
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
def trial(X,Y,index,seed,flip):
    keep=np.ones(len(X),bool);keep[index]=False
    x,y,xv,yv=[torch.as_tensor(a,device=device) for a in [X[keep],Y[keep],X[index],Y[index]]]
    t=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    c=t.mean(0);t-=c
    start=clock()
    raw=centers(X[keep],Y[keep],seed)
    p=torch.as_tensor(raw,device=device)
    initial=prof(x,p,t)
    setup=clock()-start
    models={};choices={}
    def record(tag,state,ns):
        P,h,z,m,s,W,f=state
        pred=(((hmap(xv,P)-m)/s)@W+c).argmax(1)
        models[tag]=[int((pred==yv).sum()),int(ns),float(f),sha(pred.cpu().numpy().astype('u1').tobytes())]
    record('direct',initial,setup)
    fallbacks={}
    for tag in (arms[::-1] if flip else arms):
        start=clock()
        step=torch.tensor([4.,1.,.25,.0625],device=device)[:,None,None]
        eye=torch.eye(64,device=device)*(.01*len(x))
        if tag=='label':
            indicator=(y[:,None]==torch.arange(50,device=device)//5).double()
            wanted=(indicator-indicator.mean(0))/indicator.std(0,unbiased=False)
        prev=initial
        picked=[]
        counts=torch.zeros(4,device=device,dtype=torch.long)
        lapse=setup
        for it in range(1,51):
            P,h,z,m,s,W,f=prev
            if tag=='label':
                delta=wanted
            else:
                delta=((t-z@W)@W.T)/(W.square().sum(1)+.01)
            delta=delta-delta.mean(0)-z*(z*delta).mean(0)
            q=s*delta/h
            target=q.asinh().clamp(-1.,1.)
            if tag=='response':u=h
            elif tag=='square':u=h.square()
            else:u=h.square()*torch.where(q==0,1.,q/target)
            u=(u/u.mean(0)).T
            xm=(u@x)/len(x)
            M=x.T@(u[:,:,None]*x)-len(x)*xm[:,:,None]*xm[:,None,:]+eye
            rhs=(u*target.T)@x-(u*target.T).sum(1,keepdim=True)*xm
            dp=8.*torch.linalg.solve(M,rhs.unsqueeze(-1)).squeeze(-1)
            new=(P+step*dp).clamp(-1.,1.)
            reject=((new-P)*rhs).sum(2)<=0.
            diagonal=(P+step*8.*rhs/M.diagonal(dim1=-2,dim2=-1)).clamp(-1.,1.)
            points=torch.where(reject.unsqueeze(-1),diagonal,new)
            counts+=reject.sum(1)
            batch=prof(x,points,t)
            cost=torch.cat([f.view(1),batch[-1]])
            j=int(cost.argmin())
            if j:prev=tuple(b[j-1] for b in batch)
            picked.append(j)
            if it in [1,5,20,50]:
                lapse+=clock()-start
                record(tag+str(it),prev,lapse)
                start=clock()
        choices[tag]=picked
        fallbacks[tag]=counts.tolist()
        assert models[tag+'50'][2]<=models[tag+'20'][2]<=models[tag+'5'][2]<=models[tag+'1'][2]<=models['direct'][2]
    return dict(seed=seed,start=int(index[0]),n=len(index),init_ns=setup,center_sha=sha(raw.tobytes()),models=models,choices=choices,fallbacks=fallbacks)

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
    indices=np.array_split(np.arange(len(X)),5)
    trial(X,Y,indices[0],9301,False)
    for j,seed in enumerate((271,577,911)):
        for k,idx in enumerate(indices):
            res['folds'].append(trial(X,Y,idx,seed,(j+k)%2))
    res['passed']=len(res['folds'])==15 and all(len(z['models'])==17 for z in res['folds'])
if __name__=='__main__':
    result=dict(schema='hepta.optical.r19',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):run(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r19.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
