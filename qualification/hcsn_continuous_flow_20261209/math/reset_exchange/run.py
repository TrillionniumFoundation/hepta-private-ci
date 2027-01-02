"""Exact conditional scores with finite response secants."""
import time,json,sys
import numpy as np
from pathlib import Path
from scipy.special import logsumexp
from scipy.linalg import eigh
from reset_pursuit.fit import raw_data,old,true,ten,lam,digest,ridge
from reset_pursuit.attrib import heads

def table(grid):
    z=(np.clip(grid,-20,20)+20)*(16384./40)
    i=np.minimum(z.astype(np.int32),16383)
    return tbl[i]+(z-i)*(tbl[i+1]-tbl[i])
def centered(u):return u-u.mean(0)
def perform(X,Y,U0,seed,tag):
    global tbl
    tic=time.perf_counter()
    U=U0.copy()
    rng=np.random.default_rng(seed)
    T=6*Y-3;t=centered(T);n=len(t)
    tbl=true(np.linspace(-20,20,16385))
    A=X.T@X/n+1e-4*np.eye(17)
    B0=np.linalg.inv(np.linalg.cholesky(A).T)
    H=true(X@U)
    _,start,_=ridge(H,T)
    cost=start
    track=[];saved={};charge=0;diag=[]
    for s in range(6):
        B=B0 if tag!='rotate' else B0@np.linalg.qr(rng.normal(size=(17,17)))[0]
        D=X@B
        for j in range(16):
            z=X@U[:,j:j+1]
            a=.4*max(1.,float(np.std(z)))
            pair=np.column_stack([z+a*D,z-a*D])
            responses=centered(table(pair))
            Z=centered(np.delete(H,j,axis=1))
            gram=Z.T@Z/n+lam*np.eye(15)
            Q=np.linalg.solve(gram,Z.T@t/n)
            R=t-Z@Q
            def gain(v):
                cross=Z.T@v/n
                den=(v*v).mean(0)+lam-(cross*np.linalg.solve(gram,cross)).sum(0)
                return ((v.T@R/n)**2).sum(1)/den
            scores=gain(responses)
            best=int(scores.argmax())
            d0=a*B[:,best%17]*(1 if best<17 else -1)
            delta=d0[:,None]
            note=[s,j,best]
            if tag!='axis':
                M=np.column_stack([centered(H[:,j]),.5*(responses[:,:17]-responses[:,17:])])
                C=Z.T@M/n
                G=M.T@M/n-C.T@np.linalg.solve(gram,C)
                G[0,0]+=lam
                J=M.T@R/n
                try:
                    eig,vec=eigh(J@J.T,G,subset_by_index=[17,17])
                    v=vec[:,-1]
                    note.extend([float(eig[-1]),float(abs(v[0]))])
                    if abs(v[0])>1.e-10*np.linalg.norm(v) and np.linalg.norm(v[1:])>0:
                        coef=v[1:]/v[0]
                        delta1=a*B@coef*min(1.,2/np.linalg.norm(coef))
                        delta=np.column_stack([d0,delta1,delta1*.5,delta1*.25])
                except np.linalg.LinAlgError:note.append('singular')
            cand=U[:,j:j+1]+delta
            v=true(X@cand)
            vals=gain(centered(v))
            win=int(vals.argmax())
            before=gain(centered(H[:,j:j+1]))[0]
            change=float(vals[win]-before)
            keep=change>1.e-10
            if keep:
                U[:,j]=cand[:,win]
                H[:,j]=v[:,win]
                c=ridge(H,T)[1]
                assert c<cost and abs(c-cost+change)<1e-9
                cost=c
            diag.append([note,win,change,keep])
        if s in (0,2,5):
            V,c,err=ridge(H,T)
            elapsed=time.perf_counter()-tic-charge
            assert err<1.e-10 and abs(c-cost)<1.e-9 and np.max(abs(H-true(X@U)))<1e-11
            saved[s+1]=U.copy()
            track.append(dict(steps=s+1,seconds=elapsed,value=c,accept=sum(z[-1] for z in diag),
                     combined=sum(z[-1] and z[1]>0 for z in diag)))
    return saved,dict(start=start,track=track,proposals=diag)
def main(data,initial,dest):
    ten.pin()
    raw,y,s=raw_data(data/'inputs')
    X=np.c_[raw.astype(float)/50-1,np.ones(len(y))]
    Y=np.eye(10)[y];x=X[s==0];a=Y[s==0]
    ufile=initial/'CROSSED.npz'
    assert digest(ufile.read_bytes())==json.loads((initial/'ATTRIBUTION.json').read_text())['model']
    source=np.load(ufile)
    models={};cases={};arms=['axis','span','rotate']
    for pos,seed in enumerate((147,258,369)):
        U=source['swap_ridge_'+str(seed)+'_u']
        for arm in arms[pos:]+arms[:pos]:
            k=arm+'_'+str(seed)
            h,info=perform(x,a,U,seed,arm)
            cases[k]=info
            h[0]=U
            print(k,[round(z['value'],4) for z in info['track']],flush=True)
            for j,u in h.items():
                heads1,_=heads(true(x@u),a)
                for alg,v in heads1.items():
                    models[k+'_'+str(j)+'_'+alg]=np.r_[u.ravel(),v.ravel()]
    # Freeze before scoring any held outcomes.
    with (dest/'PARAMETERS.npz').open('xb') as f:np.savez_compressed(f,**models)
    rows={}
    for k,w in models.items():
        f=ten.evaluate(X,Y,w,'expected',None)[1];scores={}
        for ix,label in enumerate(['train','calibration','public']):
            l=f[s==ix]
            pred=l.argmax(1)
            scores[label]=[int((pred==y[s==ix]).sum()),float(np.mean(logsumexp(l,axis=1)-(Y[s==ix]*l).sum(1))),
                          digest(pred.astype('u1').tobytes())]
        rows[k]=scores
    with (dest/'RESULT.json').open('x') as f:
        json.dump(dict(model=digest((dest/'PARAMETERS.npz').read_bytes()),cases=cases,rows=rows),f,allow_nan=False)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

