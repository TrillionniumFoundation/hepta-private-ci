"""Nonnegative fitting of a shared distance profile, deployment through a scalar boundary."""
from experiment import *
from scipy.optimize import nnls
rates=np.array([.25,.5,1.,2.,4.,8.,16.,32.])
def fit(d,y,labels):
    m=np.array([np.exp(-r*d) for r in rates])
    m-=m.mean(1,keepdims=True)
    t=(y[:,None]==labels).astype(float)
    t-=t.mean(0)
    m=m.reshape(len(rates),-1)
    G=m@m.T/t.size+1e-7*np.eye(len(m))
    h=m@t.ravel()/t.size
    candidates=[]
    for i in range(1<<len(h)):
        mask=(i&(1<<np.arange(len(h))))>0
        w=np.zeros(len(h))
        w[mask]=np.linalg.solve(G[mask][:,mask],h[mask])
        if min(w)>=0:candidates.append((w@(G@w-2*h),w))
    value,w=min(candidates,key=lambda p:p[0])
    grad=G@w-h
    diff=max(abs(w*grad))
    assert min(grad)>=-1e-12 and diff<1e-12 and w.sum()>0
    L=np.linalg.cholesky(G)
    reference=nnls(L.T,np.linalg.solve(L,h))[0]
    assert max(abs(reference-w))<1e-8
    return w/w.sum(),dict(coefficients=w.tolist(),normal=(w/w.sum()).tolist(),objective=float(value+np.mean(t*t)),
            grad_min=float(min(grad)),complementarity=float(diff),cross=float(max(abs(reference-w))))
factor=np.cosh(.9)/(np.e-eta)
lo=factor/np.cosh(.8)
hi=factor/np.cosh(.5)
def transfer(q):
    n=lo+(hi-lo)*(.05+.9*q)
    a=1-np.arccosh(factor/n)
    e,p,_,_=values(a)
    z=np.log((a-.2)/(.5-a))-3*(e-e0)+3*(p-p0)
    actual,_=fixed(z,3.,3.)
    b=wall(actual)
    assert abs(a-actual).max()<5e-15
    return b
def recover(b):
    n=np.e*factor/np.cosh(1-b)
    return ((n-lo)/(hi-lo)-.05)/.9
def rounding(b,W,c,scores,y,bits):
    a=wall(.2);d=wall(.5)
    scale=(d-a)/(2**bits-1)
    approx=a+scale*np.rint((b-a)/scale)
    x=recover(approx)
    new=x@W+c
    # tanh(v)/cosh(v) decreases for v>=acosh(sqrt(2)).
    eps=scale*.5*hi*np.tanh(1-d)/((hi-lo)*.9)
    err=abs(x-recover(b)).max()
    assert err<=eps+1e-13
    before=scores.argmax(1);now=new.argmax(1)
    diff=np.abs(W[:,:,None]-W[:,None,:]).sum(0)
    gap=scores[np.arange(len(y)),before,None]-scores-diff[before]*eps
    gap[np.arange(len(y)),before]=np.inf
    safe=gap.min(1)>1e-10
    assert (before[safe]==now[safe]).all()
    return [int((now==y).sum()),int(sum(now!=before)),int(sum(safe)),eps,err]
def main(root,out,fname):
    x,y,s=raw_data(root/'inputs')
    x=x/50.-1.
    f=s==0;test=s==2
    t=2*np.eye(10)[y[f]]-1.
    A=np.load(root/'pulse_scan/run001/bank.npz')
    B=np.load(root/'pulse_scan/compact/COMPACT.npz')
    ops={};res=dict(rates=rates.tolist(),source=sha(Path(__file__)),equations=sha(HERE/'experiment.py'),profiles={},trials={})
    for seed in [123,456,789]:
        for kind,pick in [('whole',np.arange(140)),('sparse',B[str(seed)+'_Exact_greedy_pick'].astype(int))]:
            q=str(seed)+'_'+kind
            d=dists(x,A[str(seed)+'_proto'].reshape(140,16),pick)
            mix,r=fit(d[f],y[f],(pick%140)//14)
            res['profiles'][q]=r
            for name in ['1.5','4','16','fit']:
                idx=q+'_'+name
                h=sum(v*np.exp(-k*d) for k,v in zip(rates,mix)) if name=='fit' else np.exp(-float(name)*d)
                b=transfer(h)
                physical=recover(b)
                W,c=regress(physical[f],t)
                W0,c0=regress(h[f],t)
                scores=physical@W+c
                delta=float(abs(scores-h@W0-c0).max())
                assert delta<1e-9 and np.array_equal(scores.argmax(1),(h@W0+c0).argmax(1))
                row=summary(scores,y,s)
                row.update(transfer_error=float(abs(physical-h).max()),score_error=delta,
                    bits={str(j):rounding(b[test],W,c,scores[test],y[test],j) for j in (8,12)})
                res['trials'][idx]=row
                print(idx,row['correct'],row['bits']['8'][:3],flush=True)
                ops[idx+'_W']=W;ops[idx+'_b']=c
    np.savez_compressed(fname,**ops)
    res['weights']=sha(fname)
    out.write_text(json.dumps(res,indent=2,allow_nan=False))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
