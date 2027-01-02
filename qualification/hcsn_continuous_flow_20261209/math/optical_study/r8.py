"""No external data transfer. Full reruns use the bundled 8 by 8 benchmark."""
import time,json,hashlib,traceback,math
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits
import torch
EQ=[4.776111570778305,4.84084163334262,.6562804186525892,-.02224510850323204,.00025316601443255843,6.928323689493532e-06,-9.009754681830634e-08,-6.5641287708162365e-09,1.0173629957884894e-10,4.373584280053281e-12,-8.985851701106686e-14,-1.1121529268475708e-14,-1.107415866771818e-14,-1.1028751283773103e-14,-1.3653045100259505e-14,-1.22327472931353e-14,-1.3748569244038692e-14]
arms=['RBF','Sigmoid','CountGate','CountExact','SmoothGate','SmoothExact','LastSmooth','MLP']
def sha(x):return hashlib.sha256(x).hexdigest()
def clock():
    if device=='cuda':torch.cuda.synchronize()
    return time.perf_counter_ns()
def tbl():
    d=torch.linspace(0.,4.,16385,device=device)
    z=2-6*d
    v=torch.sigmoid(-z)
    x=.03+.1*v
    e0=torch.as_tensor(np.polynomial.chebyshev.chebval(2*v.cpu().numpy()-1,EQ),device=device)
    def value(c,smooth):
        a=torch.exp(.5*c)
        eta=math.exp(-.309375)
        Z=(124.78092455642847*(a**5-1)+2*157.1181169481838*(a**7-1))/1.5
        K=22.082536520544306+(-2.5*124.78092455642847*(a**2-1)-3.5*157.1181169481838*(a**4-1))/1.5+eta*Z
        E=.13738605990489974*(e0+torch.exp(-1.5*x)*Z)
        b=torch.exp(-1.5*(x-c))
        N=-1.25*(4*b-b**4)/3 if smooth else -.3366584110285876*b/(1-eta*a**3)
        return K-23.088991992716107-3.073292719238651*torch.sigmoid(z+.25*(E+N))
    out=[]
    err=0.
    for smooth in (False,True):
        l=torch.full_like(d,-.016001);h=torch.full_like(d,-.003999)
        for _ in range(48):
            c=(l+h)/2
            pos=value(c,smooth)>0
            l=torch.where(pos,c,l);h=torch.where(pos,h,c)
        err=max(err,float(abs(value(c,smooth)).max()))
        g=x-c
        t=.25*math.sqrt(.2)
        f=.5*(torch.erfc((g-.1/64)/t)+torch.exp(.5*g)*torch.erfc((g+.1/64)/t))
        out.append(torch.stack([(-.01-c)/.006,f],dim=1))
    assert err<1e-9
    return torch.stack(out),err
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
def design(a,X,P):
    diff=(X[:,None,:]-P[None,:,:]).square()
    if a in ('RBF','Sigmoid'):
        d=diff.mean(-1)
        return torch.exp(-1.5*d) if a=='RBF' else torch.tanh(1-3*d)
    d=diff.reshape(len(X),50,8,8).mean(-1).cumsum(2)/torch.arange(1,9,device=device)
    t=table[int('Smooth' in a)]
    j=d*4096
    i=j.long().clamp(0,16383)
    val=t[i]+(j-i)[...,None]*(t[i+1]-t[i])
    if a=='LastSmooth':return val[:,:,-1,0]
    p=h=q=0.
    for yz in val.unbind(2):
        y=yz[:,:,0];f=yz[:,:,1]
        p=f*(1-p)
        if a.endswith('Exact'):
            h=h+f*(q-h)+p*y
            q=p*y
        else:h=h+p*(y-h)
    return h
def ridge(h,t):
    m=h.mean(0)
    s=h.std(0,unbiased=False)
    z=(h-m)/s
    w=torch.linalg.solve(z.T@z+.001*len(h)*torch.eye(50,device=device),z.T@(t-t.mean(0)))/s[:,None]
    return w,t.mean(0)-m@w
def trainbp(x,y,seed):
    torch.manual_seed(seed)
    t0=clock()
    model=torch.nn.Sequential(torch.nn.Linear(64,49),torch.nn.Tanh(),torch.nn.Linear(49,10)).to(device)
    opt=torch.optim.Adam(model.parameters(),lr=.01)
    out=[]
    used=0
    for step in range(1,201):
        opt.zero_grad(set_to_none=True)
        loss=torch.nn.functional.cross_entropy(model(x),y)
        loss.backward()
        opt.step()
        if step in [10,50,200]:
            used+=clock()-t0
            out.append((step,used,[(p.detach().clone()) for p in model.parameters()]))
            t0=clock()
    return out
def score(a,t,z,target):
    pred=z.argmax(1)
    return [int((pred==target).sum()),int(t),sha(pred.cpu().numpy().astype('u1').tobytes())]
def trial(X,Y,index,seed,flip):
    fit=np.ones(len(X),bool);fit[index]=False
    raw=X[fit];labels=Y[fit]
    x,y,xv,yv=[torch.as_tensor(v,device=device) for v in [raw,labels,X[index],Y[index]]]
    target=2.*torch.nn.functional.one_hot(y,num_classes=10)-1.
    start=clock()
    P=centers(raw,labels,seed)
    center=clock()-start
    r={}
    for a in (arms[::-1] if flip else arms):
        if a=='MLP':
            for step,used,(w,b,h,c) in trainbp(x,y,seed):
                z=torch.tanh(xv@w.T+b)@h.T+c
                r['MLP'+str(step)]=score(a,used,z,yv)
        else:
            start=clock()
            proto=torch.as_tensor(P,device=device)
            h=design(a,x,proto)
            w,b=ridge(h,target)
            used=clock()-start+center
            z=design(a,xv,proto)@w+b
            assert bool(torch.isfinite(z).all())
            r[a]=score(a,used,z,yv)
    return dict(seed=seed,start=int(index[0]),n=len(index),center_ns=center,center_sha=sha(P.tobytes()),models=r)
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
    table,err=tbl()
    res.update(input_sha=h,setup_ns=clock()-start,root_error=err,arms=arms)
    indices=np.array_split(np.arange(len(X)),5)
    trial(X,Y,indices[0],9301,False)
    for j,seed in enumerate((271,577,911)):
        for k,idx in enumerate(indices):
            res['folds'].append(trial(X,Y,idx,seed,(j+k)%2))
    res['passed']=len(res['folds'])==15 and all(len(z['models'])==10 for z in res['folds'])
if __name__=='__main__':
    result=dict(schema='hepta.optical.r8',torch=str(torch.__version__),passed=False,folds=[])
    try:
        with threadpool_limits(1):run(result)
    except Exception:
        result['error']=traceback.format_exc()[-1400:]
    Path('image_r8.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
