"""Closed-form, locally writable four-row heads on HCSN/physical time/ordinary controls."""
import numpy as np
from grid_stem import front,run,calibration,ticks

def temporal(z,dt,bank='cos5',rates=None):
    n,t,d=z.shape
    if t!=12 or np.any(dt<=0):raise ValueError('ticks')
    if bank=='terminal':return z[:,-1]
    if bank=='theta':
        # Right-continuous samples held constant for each physical interval.
        # The terminal state divides by the response to one throughout this interval.
        if rates is None or len(rates)!=15:raise ValueError('theta')
        r=rates[7:13]
        step=-r[None,:]*dt[:,None]/t
        decay=np.exp(step)
        gain=-np.expm1(step)
        v=np.zeros((n,len(r),d))
        for j in range(t):v=v*decay[:,:,None]+gain[:,:,None]*z[:,j,None,:]
        return (v/(-np.expm1(t*step))[:,:,None]).reshape(n,-1)
    if bank not in ('cos3','cos5','cos8','cos12'):raise ValueError('unknown bank')
    k=int(bank[3:])
    c=np.cos(np.arange(k)[:,None]*np.pi/t*(np.arange(t)+.5)[None,:])/t
    return (c@z).reshape(n,-1)

def write_head(x,y,reserve):
    # One equal-prior affine discriminant per class. No iterative weight updates.
    x=np.asarray(x,dtype=float)
    if x.ndim!=2 or x.shape[0]!=len(y)or not 0.<reserve<=10.:raise ValueError('arguments')
    if not np.isfinite(x).all()or set(y.tolist())!={0,1,2,3}:raise ValueError('development labels')
    m=x.mean(0);s=np.maximum(1.e-6,x.std(0))
    q=(x-m)/s
    center=np.stack([q[y==j].mean(0)for j in range(4)])
    e=q-center[y]
    c=e.T@e/len(x)
    c.flat[::len(c)+1]+=reserve
    a=np.linalg.solve(c,center.T)
    coef=a/s[:,None]
    bias=-.5*np.sum(center.T*a,axis=0)-m@coef
    return np.column_stack((coef.T,bias)).astype('<f4')
def response(w,x):
    s=x.astype(float)@w[:,:-1].T+w[:,-1]
    if not np.isfinite(s).all():raise ValueError('nonfinite')
    return s
def hit(scores,y):
    return (np.argmax(scores,1)==y)&((scores==scores.max(1,keepdims=True)).sum(1)==1)
def signal(core,raw,dt,norm,arm):
    if arm=='plain':return raw.astype(float)
    if arm=='input':return front(raw,*norm)[:,:,1:]
    z=ticks(core,raw,norm,dt,arm=='reset')
    if arm=='stem' or arm=='reset':return z
    if arm=='hidden':return z[:,:,:64]
    if arm=='skip':return np.concatenate((raw.astype(float),z),axis=2)
    raise ValueError('tap')

def panel(core,raw,dt,y,speakers,arms,banks,reserves):
    # Inputs come from development only. Three non-overlapping speaker folds.
    k=speakers%5
    assert set(k.tolist())=={2,3,4}and raw.shape==(len(y),12,31)
    results={}
    for j in (2,3,4):
        fit=(k!=j);test=(k==j)
        norm=calibration(raw[fit])
        for arm in arms:
            z=signal(core,raw,dt,norm,arm)
            for bank in banks:
                u=temporal(z,dt,bank,core['rates'])
                for reg in reserves:
                    key=(arm,bank,reg)
                    w=write_head(u[fit],y[fit],reg)
                    if key not in results:results[key]=np.zeros((len(y),4),float)
                    results[key][test]=response(w,u[test])
    return results

def ranked(results,y,speakers):
    rows=[]
    for (arm,bank,reg),scores in results.items():
        ok=hit(scores,y)
        rows.append(dict(arm=arm,bank=bank,reserve=reg,total=int(ok.sum()),
            folds=[int(ok[speakers%5==k].sum())for k in (2,3,4)]))
    return sorted(rows,key=lambda r:(-r['total'],r['arm'],r['bank'],r['reserve']))
