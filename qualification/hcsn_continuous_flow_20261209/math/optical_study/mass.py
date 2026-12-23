"""R12. Independent basis reconstruction with a normalized conditional update."""
import numpy as np
from pathlib import Path
import json,sys
from scipy.special import expit,softmax,logsumexp
from scipy.optimize import brentq
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'optical_review'/'edit'))
import cpu
def pulse(x):
    def f(t):
        h=-np.expm1(-.15*np.clip(t,0.,1.))
        return h*h*(6.-4.*h+h*h)
    a=f(x);return a/(a+f(1.-x))
def masks(scores,pair):
    v=scores[:,pair]
    outside=np.delete(scores,pair,axis=1)
    loghalf=logsumexp(v,axis=1)-np.log(2.)
    narrow=pulse((loghalf[:,None]-outside)/.05).prod(1)
    hit=pulse((v[:,:,None]-outside[:,None,:])/.05).prod(2)
    weak=1.-(1.-hit).prod(1)
    return np.array([narrow,weak,np.ones(len(v))])
def optimize(g,d,label):
    def grad(x):return float(d@(expit(g+x*d)-label))
    def val(x):
        a=g+x*d
        return float(np.sum(np.logaddexp(0.,a)-label*a))
    if grad(0.)>=0.:t=0.
    elif grad(1.)<=0.:t=1.
    else:t=brentq(grad,0.,1.,xtol=2e-14)
    dec=val(0.)-val(t)
    assert dec>-1e-10
    return t,dec,grad(0.),grad(.5),grad(1.)
def fix(margin,previous):
    tot=np.logaddexp(previous[:,0],previous[:,1])
    return np.stack((tot-np.logaddexp(0.,-margin),tot-np.logaddexp(0.,margin)),axis=-1)
def loss(v,y):
    return float((logsumexp(v,axis=1)-v[np.arange(len(y)),y]).sum())
def greedy(v,y):
    m=np.stack([v[y==k].mean(0) for k in range(10)])
    todo=list(range(10));pairs=[]
    while todo:
        _,i,j=min((-(m[i,j]+m[j,i]),i,j) for i in todo for j in todo if j>i)
        todo.remove(i);todo.remove(j);pairs.append([i,j])
    return pairs
def test(X,Y,ids,seed,table):
    train=np.setdiff1d(np.arange(len(Y)),ids)
    old=train[np.arange(len(train))%5!=0];incoming=train[::5]
    y=Y[ids]
    P=cpu.centers(X[old],Y[old],seed,range(10),True)
    H=cpu.design(X,P,table,True)
    P2=cpu.centers(X[np.r_[old,incoming]],Y[np.r_[old,incoming]],seed,range(10),True)
    H2=cpu.design(X,P2,table,True)
    for l,arm in enumerate(cpu.ARMS):
        _,_,v=cpu.regress(H[l,old],Y[old],H[l],True)
        V=v[ids]
        best=V.argmax(1)
        for policy,pairs in enumerate([[[i,i+1] for i in range(0,10,2)],greedy(v[old],Y[old])]):
            S=[V.copy() for _ in range(3)]
            records=[]
            for i,j in pairs:
                pair=[i,j]
                mask=np.isin(Y,pair)
                sel=np.r_[old[mask[old]],incoming[mask[incoming]]]
                h=H[l].copy()
                for k in pair:h[:,5*k:5*k+5]=H2[l,:,5*k:5*k+5]
                _,_,A=cpu.regress(h[sel],Y[sel],h,True)
                g=v[:,i]-v[:,j]
                d=A[:,i]-A[:,j]-g
                external=~mask[ids]
                columns=np.delete(np.arange(10),pair)
                results=[]
                for mode,b in enumerate(masks(v,pair)):
                    t,dec,left,mid,right=optimize(g[sel],(b*d)[sel],(Y[sel]==i).astype(float))
                    z=S[mode]
                    was=z.argmax(1)
                    before=softmax(z,axis=1)
                    target=fix(g[ids]+t*(b*d)[ids],V[:,pair])
                    keep=t*b[ids]==0.
                    target[keep]=V[keep][:,pair]
                    z[:,pair]=target
                    change=np.max(abs((softmax(z,axis=1)-before)[:,columns]))
                    now=z.argmax(1)
                    dropped=(was==y)&(now!=y)
                    gained=(was!=y)&(now==y)
                    error=int(((np.isin(now,pair)!=np.isin(was,pair))).sum())
                    assert change<2e-13
                    if mode<2:assert not np.any(external&dropped)
                    if mode==0:assert not error
                    results.append([t,dec,left,mid,right,float(change),int(dropped.sum()),int(gained.sum()),int((external&dropped).sum()),int((external&gained).sum()),error])
                records.append(results)
            yield [int(ids[0]),seed,arm,policy,pairs,int((best==y).sum()),loss(V,y),[[int((s.argmax(1)==y).sum()),loss(s,y)] for s in S],records]
def main(out):
    X,Y=cpu.load_digits(return_X_y=True)
    assert cpu.sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==cpu.INPUT
    table,ref=cpu.price()
    runs=[]
    for seed in cpu.SEEDS:
        for ids in np.array_split(np.arange(len(Y)),5):
            runs.extend(test(X/8.-1.,Y,ids,seed,table))
    assert len(runs)==90
    res=dict(version=12,source=cpu.sha(Path(__file__).read_bytes()),basis_check=ref,records=runs,summary={})
    for a in cpu.ARMS:
        for p in range(2):
            subset=[r for r in runs if r[2]==a and r[3]==p]
            c=sum(r[5] for r in subset)
            s=sum(r[6] for r in subset)/5391
            t=np.sum([r[7] for r in subset],axis=0)
            raw=np.array([r[8] for r in subset]).reshape(-1,3,11)
            info=dict(base=[c,s],correct=t[:,0].astype(int).tolist(),nll=(t[:,1]/5391).tolist(),
                      max_outside=raw[:,:,5].max(0).tolist(),transitions=raw[:,:,6:].sum(0).astype(int).tolist(),
                      no_op=(raw[:,:,0]==0).sum(0).tolist(),train_decrease=raw[:,:,1].sum(0).tolist())
            print(a,p,info)
            res['summary'][a+str(p)]=info
    out.write_text(json.dumps(res,allow_nan=False))
if __name__=='__main__':main(Path(sys.argv[1]))
