"""Replay and audit of the archived PenDigits layerwise construction."""
from pathlib import Path
import hashlib,itertools,json,sys,time
import numpy as np
from scipy.special import logsumexp,softmax
from reset_review.ten import run as ten
from label_audit.audit import raw_data
old=ten.old
here=Path(__file__).resolve().parent
clock=time.perf_counter
lam=.001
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
def lookup(z,tbl):
    u=(np.clip(z,-20,20)+20)*(16384./40)
    i=np.minimum(u.astype(np.int32),16383)
    return tbl[i]+(u-i)*(tbl[i+1]-tbl[i])
def ridge(H,T):
    h=H-H.mean(0)
    t=T-T.mean(0)
    A=h.T@h/len(t)+lam*np.eye(h.shape[1])
    B=h.T@t/len(t)
    V=np.linalg.solve(A,B)
    r=h@V-t
    cost=(r*r).sum()/len(t)+lam*np.sum(V*V)
    return np.vstack((V,T.mean(0)-H.mean(0)@V)),float(cost),float(np.max(abs(A@V-B)))
def select(h,T,d=16):
    n=len(T);z=h-h.mean(0);t=T-T.mean(0)
    A=z.T@z/n+lam*np.eye(h.shape[1]);B=z.T@t/n
    chosen=[];dec=[];schur=A.copy();cross=B.copy()
    for _ in range(d):
        rem=np.diag(schur).copy()
        rem[chosen]=np.inf
        gain=(cross*cross).sum(1)/rem
        gain[chosen]=-np.inf
        i=int(np.argmax(gain));chosen.append(i);dec.append(float(gain[i]))
        v=schur[:,i].copy()
        assert rem[i]>=lam-1e-9
        schur-=np.outer(v,v)/rem[i]
        cross-=np.outer(v,cross[i])/rem[i]
    return chosen,dec,float((t*t).sum()/n-sum(dec))
def heads(H,Y):
    T=6*Y-3
    V,f,e=ridge(H,T)
    h=np.c_[H,np.ones(len(Y))]
    p=np.eye(h.shape[1])*lam
    p[-1,-1]=0.
    scale=np.linalg.inv(.5*(h.T@h/len(Y))+p)
    w=np.zeros_like(V)
    for k in range(20):w-=scale@(h.T@(softmax(h@w,axis=1)-Y)/len(Y)+p@w)
    return {'ridge':V,'mm':w},dict(ridge=f,normal=e)
def score(v,X,Y,s):
    pred=v.argmax(1)
    scores={}
    for ix,k in enumerate(['train','calibration','public']):
        b=s==ix
        scores[k]=[int((pred[b]==Y[b].argmax(1)).sum()),float((logsumexp(v[b],axis=1)-(Y[b]*v[b]).sum(1)).mean()),
                   digest(pred[b].astype('u1').tobytes())]
    return scores
def data(root):
    ten.pin()
    raw,y,s=raw_data(root/'inputs')
    return np.c_[raw.astype(float)/50-1,np.ones(len(y))],np.eye(10)[y],s
def swaps(H,T,q):
    z=H-H.mean(0);t=T-T.mean(0);n=len(z)
    A=z.T@z/n+lam*np.eye(H.shape[1]);B=z.T@t/n
    p=q.copy();actions=[]
    for i in range(10):
        changed=False
        for j in range(16):
            sub=p[:j]+p[j+1:]
            S=A[:,sub];v=np.linalg.solve(S[sub],S.T)
            den=np.diag(A)-(S*v.T).sum(1)
            gain=((B-v.T@B[sub])**2).sum(1)/np.maximum(lam/2,den)
            gain[sub]=-np.inf
            k=int(gain.argmax())
            delta=float(gain[k]-gain[p[j]])
            if delta>1e-10:
                c=ridge(H[:,p],T)[1]
                actions.append((i,p[j],k,delta))
                p[j]=k;changed=True
                assert abs(c-ridge(H[:,p],T)[1]-delta)<1.e-10
        if not changed:break
    # Test all strict pairs of deletions and additions by the exact 2x2 inverse.
    o=sorted(set(range(H.shape[1]))-set(p))
    u,v=np.triu_indices(len(o),1)
    count=0;minimum=np.inf
    for a,b in itertools.combinations(p,2):
        sub=[j for j in p if j!=a and j!=b]
        S=A[:,sub];L=np.linalg.solve(S[sub],S.T)
        D=A-S@L;C=B-L.T@B[sub];K=C@C.T
        def gain(i,j):
            return (D[j,j]*K[i,i]+D[i,i]*K[j,j]-2*D[i,j]*K[i,j])/(D[i,i]*D[j,j]-D[i,j]**2)
        incr=gain(a,b)-gain(np.array(o)[u],np.array(o)[v])
        count+=len(incr);minimum=min(minimum,incr.min())
    return p,dict(actions=actions,strict_double_candidates=count,min_increase=float(minimum))
def replay(root,dest):
    X,Y,s=data(root);x=X[s==0];a=Y[s==0];T=6*a-3
    f=np.load(here/'FITS.npz');ref=np.load(here/'DECISIONS.npz');p=np.load(here/'CROSSED.npz')
    out={};events={};cases={};err=0.
    for k,w in f.items():
        name=k.split('_')[0]
        if name=='linear':v=old.output_layer(old.emit(X@w.reshape(17,10))[0])[0]
        else:v=ten.evaluate(X,Y,w,{'tanh':'tanh','control':'scaled_tanh'}.get(name,'expected'),None)[1]
        out[k]=score(v,X,Y,s)
        assert np.array_equal(v[s==2].argmax(1),ref[k]),k
    for seed in (147,258,369):
        W=bank(x[:,:16],a,seed,'wide')
        H=true(x@W);q=select(H,T,128)[0]
        k=str(seed)
        z,events[k]=swaps(H,T,q[:16])
        assert np.max(abs(W[:,z]-p['swap_ridge_'+k+'_u']))<1.e-10
        for name in ['survey','exact','wide','random','control']:
            U=bank(x[:,:16],a,seed,name)
            h=x@U
            if name=='control':g=2*np.tanh(.5*h)
            elif name=='exact':g=true(h)
            else:g=lookup(h,true(np.linspace(-20,20,16385)))
            idx,_,pred=select(g,T)
            assert abs(pred-ridge(g[:,idx],T)[1])<1e-9
            selected=U[:,idx]
            J=true(x@selected) if name!='control' else 2*np.tanh(.5*(x@selected))
            w=np.r_[selected.ravel(),ridge(J,T)[0].ravel()]
            err=max(err,float(abs(w-f[name+'_'+k]).max()))
        for m in ['linear','bp','swap','16','32','64','128','all']:
            U=p[m+'_ridge_'+k+'_u']
            if m.isdigit():assert abs(U-W[:,q[:int(m)]]).max()<1e-10
            G=X[:,:16] if m=='linear' else true(X@U)
            V=heads(G[s==0],a)[0]
            if m=='bp':V['joint']=f['bp_'+k][272:].reshape(17,10)
            for tag,v in V.items():
                key=m+'_'+tag+'_'+k
                err=max(err,float(abs(v-p[key+'_v']).max()))
                logits=old.output_layer(old.emit(G@v[:-1]+v[-1])[0])[0]
                cases[key]=score(logits,X,Y,s)
    assert err<1e-8,err
    dest.write_text(json.dumps(dict(runs=out,cross=cases,max_weight_error=err,swaps=events),allow_nan=False))
if __name__=='__main__':replay(*map(Path,sys.argv[1:]))

