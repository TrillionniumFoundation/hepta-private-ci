"""Layerwise fit with no model gradients. Run as python -m reset_pursuit.fit DATA DEST."""
from pathlib import Path
import hashlib,itertools,json,sys,time
import numpy as np
from scipy.special import logsumexp
from reset_review.ten import run as ten
from label_audit.audit import raw_data
old=ten.old
here=Path(__file__).resolve().parent
clock=time.perf_counter
lam=.001
modes=['survey','bp','wide','random','linear','tanh','control','exact']
def digest(x):return hashlib.sha256(x).hexdigest()

def bank(x,y,seed,mode):
    gen=np.random.default_rng(seed)
    if mode=='random':
        w=gen.normal(size=(16,75))
        w*=3./np.std(x@w,axis=0)
        return np.vstack((w,-x.mean(0)@w))
    means=(y.T@x)/y.sum(0)[:,None]
    resid=x-y@means
    gram=resid.T@resid/len(x)+.01*np.eye(x.shape[1])
    labels=y.argmax(1)
    pairs=list(itertools.combinations(means,2))
    pairs.extend((means[j],x[labels!=j].mean(0)) for j in range(10))
    for j in range(10):
        z=x[labels==j]
        p=z[gen.choice(len(z),2,replace=False)]
        for _ in range(8):
            groups=((z[:,None]-p[None])**2).sum(2).argmin(1)
            p=np.array([z[groups==i].mean(0) if (groups==i).any() else p[i] for i in (0,1)])
        for u in p:
            d=((means-u)**2).sum(1)
            d[j]=np.inf
            pairs.append((u,means[d.argmin()]))
    a,b=np.array(pairs).transpose(1,0,2)
    w=np.linalg.solve(gram,(a-b).T)
    w*=2./np.sum((a-b)*w.T,1)
    h=np.vstack((w,-np.sum((a+b)*w.T,1)/2))
    return np.column_stack((3*h,h,9*h)) if mode=='wide' else 3*h

def true(z,bits=0):
    b=old.emit(z)[0]
    return old.event_layer(ten.cast(b,bits),None,0.)[0]

def activate(z,mode,approx=False):
    if mode=='control':return 2.*np.tanh(.5*z)
    if approx:
        grid=np.linspace(-20,20,16385)
        table=true(grid)
        u=(np.clip(z,-20,20)+20)*(16384./40)
        i=np.minimum(u.astype(int),16383)
        return table[i]+(u-i)*(table[i+1]-table[i])
    return true(z)

def ridge(H,T):
    h=H-H.mean(0)
    t=T-T.mean(0)
    A=h.T@h/len(t)+lam*np.eye(h.shape[1])
    B=h.T@t/len(t)
    V=np.linalg.solve(A,B)
    r=h@V-t
    cost=(r*r).sum()/len(t)+lam*np.sum(V*V)
    return np.vstack((V,T.mean(0)-H.mean(0)@V)),float(cost),float(np.max(abs(A@V-B)))

def select(h,T):
    n=len(T)
    z=h-h.mean(0)
    t=T-T.mean(0)
    A=z.T@z/n+lam*np.eye(h.shape[1])
    B=z.T@t/n
    chosen=[];dec=[];gap=[]
    schur=A.copy()
    cross=B.copy()
    for _ in range(16):
        rem=np.diag(schur).copy()
        rem[chosen]=np.inf
        gain=(cross*cross).sum(1)/rem
        gain[chosen]=-np.inf
        i=int(np.argmax(gain))
        chosen.append(i)
        dec.append(float(gain[i]))
        gap.append(float(gain[i]-np.partition(gain,-2)[-2]))
        v=schur[:,i].copy()
        assert rem[i]>=lam-1e-9
        schur-=np.outer(v,v)/rem[i]
        cross-=np.outer(v,cross[i])/rem[i]
    return chosen,dec,gap,float((t*t).sum()/n-sum(dec))

def fit(X,Y,seed,mode):
    tic=clock()
    T=6*Y-3
    if mode in ['bp','tanh']:
        w,r=ten.train(seed,'expected' if mode=='bp' else 'tanh',X,Y,NoneLookup())
        return w,dict(seconds=clock()-tic,updates=r['updates'])
    if mode=='linear':
        w,c,e=ridge(X[:,:-1],T)
        return w.ravel(),dict(seconds=clock()-tic,objective=c,normal=e)
    W=bank(X[:,:-1],Y,seed,mode)
    Z=X@W
    H=activate(Z,mode,mode!='exact')
    q,dec,gap,pred=select(H,T)
    choose_time=clock()-tic
    hidden=activate(X@W[:,q],mode)
    V,c,e=ridge(hidden,T)
    params=np.r_[W[:,q].ravel(),V.ravel()]
    elapsed=clock()-tic
    assert len(params)==442 and e<1e-11
    predicted_error=abs(ridge(H[:,q],T)[1]-pred)
    assert predicted_error<1e-10
    return params,dict(seconds=elapsed,choose_seconds=choose_time,columns=Z.shape[1],chosen=q,decrease=dec,
                       gain_margin=gap,objective=c,normal=e,actual_table_objective_error=predicted_error,
                       predicted_minus_refit=pred-c,clipped=int((np.abs(Z)>20).sum()),retained_error=float(abs(hidden-H[:,q]).max()))
class NoneLookup:
    draws=0

def score(X,Y,w,mode,bits=0):
    if mode=='linear':
        v=old.output_layer(ten.cast(old.emit(X@w.reshape(17,10))[0],bits))[0]
    else:
        m={'control':'scaled_tanh','tanh':'tanh'}.get(mode,'expected')
        v=ten.evaluate(X,Y,w,m,None,bits=bits)[1]
    pred=v.argmax(1)
    return dict(n=len(X),correct=int((pred==Y.argmax(1)).sum()),
                ce=float((logsumexp(v,axis=1)-(Y*v).sum(1)).mean()),pred=digest(pred.astype('u1').tobytes())),pred
def run(data,dest):
    ten.pin()
    raw,y,s=raw_data(data/'inputs')
    X=np.c_[raw.astype(float)/50-1,np.ones(len(y))]
    Y=np.eye(10)[y]
    x,t=X[s==0],Y[s==0]
    params={};held={};runs={}
    for i,seed in enumerate((147,258,369)):
        for m in modes[3*i:]+modes[:3*i]:
            key=m+'_'+str(seed)
            w,r=fit(x,t,seed,m)
            params[key]=w
            r.update(seed=seed,mode=m,params=len(w),sha=digest(w.astype('<f8').tobytes()))
            runs[key]=r
            print(key,r['seconds'],flush=True)
    # All training runs have finished before any held evaluation.
    for key,r in runs.items():
        w=params[key]
        m=r['mode']
        for i,name in enumerate(['train','calibration','public']):
            sub=s==i
            r[name],a=score(X[sub],Y[sub],w,m)
            if i!=2:continue
            held[key]=a.astype('u1')
            if m not in ('control','tanh','linear'):
                for bits in (8,12):
                    v,z=score(X[sub],Y[sub],w,m,bits)
                    r[str(bits)]=v
                    v['flips']=int((a!=z).sum())
    for seed in (147,258,369):
        k='survey_'+str(seed);j='exact_'+str(seed)
        runs[k]['same']=runs[k]['chosen']==runs[j]['chosen']
        runs[k]['weight_diff']=float(abs(params[k]-params[j]).max())
    with (dest/'FITS.npz').open('xb') as f:np.savez_compressed(f,**params)
    with (dest/'DECISIONS.npz').open('xb') as f:np.savez_compressed(f,**held)
    h={p.name:digest(p.read_bytes()) for p in (here/'original_fit.py',here/'PROTOCOL.md',dest/'FITS.npz',dest/'DECISIONS.npz')}
    with (dest/'RESULT.json').open('x') as f:json.dump(dict(hashes=h,runs=runs),f,allow_nan=False)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

