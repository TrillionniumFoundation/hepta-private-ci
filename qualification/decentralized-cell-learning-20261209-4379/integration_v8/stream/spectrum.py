"""Check the single-feature formula and conditional eigenspectrum on the measured panels."""
from generalize import *
def spectrum(G,H,idx):
    L=la.cholesky(G[:192,:192]+30*np.eye(192),lower=True)
    V=la.solve_triangular(L,G[:192,idx],lower=True)
    U=la.solve_triangular(L,H[:192],lower=True)
    C=G[np.ix_(idx,idx)]+30*np.eye(len(idx))-V.T@V
    B=H[idx]-V.T@U
    D=np.diag(C);a=np.sqrt(D)
    normalized=C/a[None,:]/a[:,None]
    x=la.eigvalsh(normalized)
    assert x[0]>0
    proxy=float(((B*B).sum(1)/D).sum());real=float((B*la.solve(C,B,assume_a='pos')).sum())
    J=np.r_[np.arange(192),idx]
    gain=float((H[J]*direct(G[np.ix_(J,J)],H[J],30)).sum()-(U*U).sum())
    err=abs(real-gain)
    assert err<1.e-7 and proxy/x[-1]-1.e-9<=real<=proxy/x[0]+1.e-9
    single=[]
    for i in (0,1,7,19,len(idx)-1):
        k=np.r_[np.arange(192),idx[i]]
        h=H[k];v=(h*direct(G[np.ix_(k,k)],h,30)).sum()-(U*U).sum()
        single.append(abs(v-B[i]@B[i]/D[i]))
    assert max(single)<1.e-7
    return dict(proxy=proxy,old_gain=real,full_gap=err,low=x[0],high=x[-1],ratio=real/proxy,single_max=max(single))
def run():
    d=run_data();G,H=prior(d)
    out={}
    def test(G,H):
        return {k:spectrum(G,H,order(G,H,k)[:192])for k in ['energy','conditional','gain','random']}
    out['telecom-m']=test(G,H);del d
    for spec in sources():
        _,_,G,H=prepare(*spec)
        out[spec[0]+'-'+spec[1]]=test(G,H)
    write0('spectrum',out)
    print(len(out),out['telecom-m']['gain'])
if __name__=='__main__':run()
