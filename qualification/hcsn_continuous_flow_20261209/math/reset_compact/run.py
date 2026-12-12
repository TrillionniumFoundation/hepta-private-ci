"""End-to-end training using only paired forward responses as local probes."""
from reset_pursuit.fit import bank,ten,true,ridge,lookup,select,score,digest,lam,data
from pathlib import Path
import numpy as np,json,sys,time
from scipy.linalg import eigh
def center(x):return x-x.mean(0)
def edit(z,h,D,B,X,U,H,j,T,tbl):
    n=len(T)
    r=.4*max(1.,float(z.std()))
    pair=center(lookup(np.column_stack((z+r*D,z-r*D)),tbl))
    Z=np.delete(h,j,axis=1)
    G=Z.T@Z/n+lam*np.eye(15)
    R=T-Z@np.linalg.solve(G,Z.T@T/n)
    def gain(v):
        C=Z.T@v/n
        return ((v.T@R/n)**2).sum(1)/((v*v).mean(0)+lam-(C*np.linalg.solve(G,C)).sum(0))
    i=int(gain(pair).argmax())
    d0=r*B[:,i%17]*(1 if i<17 else -1)
    delta=d0[:,None]
    M=np.column_stack([h[:,j],.5*(pair[:,:17]-pair[:,17:])])
    C=Z.T@M/n
    Q=M.T@M/n-C.T@np.linalg.solve(G,C)
    Q[0,0]+=lam
    J=M.T@R/n
    bad=False
    try:
        v=eigh(J@J.T,Q,subset_by_index=[17,17])[1][:,0]
        if abs(v[0])>1.e-10*np.linalg.norm(v) and np.linalg.norm(v[1:])>0:
            coef=v[1:]/v[0]
            d=r*B@coef*min(1.,2/np.linalg.norm(coef))
            delta=np.column_stack([d0,d,d*.5,d*.25])
        else:bad=True
    except np.linalg.LinAlgError:bad=True
    cand=U[:,j:j+1]+delta
    val=lookup(X@cand,tbl)
    c=center(val)
    g=gain(c)
    win=int(np.argmax(g))
    change=float(g[win]-gain(h[:,j:j+1])[0])
    if change>1e-10:
        U[:,j]=cand[:,win];H[:,j]=val[:,win];h[:,j]=c[:,win]
    return change>1e-10,bad,win
def run(data_path,dest):
    X,Y,s=data(data_path);x=X[s==0];a=Y[s==0];n=len(x)
    modes=['bp','512','1024','2048','tanh','5995']
    records={};vectors={}
    for ix,seed in enumerate((147,258,369)):
        for tag in modes[ix*2:]+modes[:ix*2]:
            start=time.perf_counter();cpu=time.process_time()
            key=tag+'_'+str(seed)
            if tag in ('bp','tanh'):
                w,t=ten.train(seed,'expected' if tag=='bp' else 'tanh',x,a,None)
                records[key]=dict(seconds=time.perf_counter()-start,cpu=time.process_time()-cpu,updates=t['updates'])
                vectors[key]=w
                continue
            m=int(tag);gen=np.random.default_rng(80000+seed)
            tbl=true(np.linspace(-20,20,16385))
            bank1=bank(x[:,:16],a,seed,'wide')
            subset=gen.choice(n,1024,replace=False)
            init=lookup(x[subset]@bank1,tbl)
            q=select(init,6*a[subset]-3)[0]
            U=bank1[:,q].copy()
            B=np.linalg.inv(np.linalg.cholesky(x.T@x/n+.0001*np.eye(17)).T)
            accepted=singular=combined=0
            for step in range(1+(12 if m in [1024,2048] else 6)):
                if step:
                    sub=gen.choice(n,m,replace=False) if m<n else np.arange(n)
                    x1=x[sub];T=center(6*a[sub]-3)
                    D=x1@B;H=lookup(x1@U,tbl);h=center(H)
                    for j in range(16):
                        ok,bad,which=edit(x1@U[:,j:j+1],h,D,B,x1,U,H,j,T,tbl)
                        accepted+=int(ok);singular+=int(bad);combined+=int(ok and which>0)
                if step in [0,1,3,6,12]:
                    V,c,e=ridge(true(x@U),6*a-3)
                    assert e<1e-10
                    k=key+'_'+str(step)
                    vectors[k]=np.r_[U.ravel(),V.ravel()]
                    records[k]=dict(seconds=time.perf_counter()-start,cpu=time.process_time()-cpu,
                        objective=c,accepted=accepted,combined=combined,singular=singular,step=step)
            print(key,round(c,5),round(records[k]['cpu'],3),flush=True)
    with (dest/'R27.npz').open('xb') as f:np.savez_compressed(f,**vectors)
    for k,w in vectors.items():
        assert w.shape==(442,) and np.isfinite(w).all()
        mode='tanh' if k.startswith('tanh') else 'expected'
        f=ten.evaluate(X,Y,w,mode,None)[1]
        records[k]['score']=score(f,X,Y,s)
    with (dest/'R27.json').open('x') as f:
        json.dump(dict(sha=digest((dest/'R27.npz').read_bytes()),rows=records),f,allow_nan=False)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

