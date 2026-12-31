"""Search dyadic protective terms by direct inequalities, using only new development streams."""
import numpy as np
from r2_loss import sample,report
def designs():
    # p = f+r carries the disparity of the fast pair. q = s+t analogously.
    # Restrict old-fast override to the range in which the slow discrepancy is informative.
    for u in [-.5,-.25,0.,.25]:
        for w in [.3125,.375,.4375,.5]:
            for k in [-.75,-1.,-1.25,-1.5,-1.75,-2.]:
                for v in [0,16,32,64,128]:
                    for z in [0,512,2048,8192,32768]:
                        yield (u,w,k,v,z)
def test(samples,options):
    # condition on signed f; keep only rows for which *any* change is possible
    scores=[]
    for a in samples:
        f,r,s,t=a.T
        p=f+r;q=s+t
        sub=np.abs(f)<=.5*np.abs(p)+.5*np.abs(s)+2*np.abs(q)
        raw=np.stack((f,p,s,q,f*s*s,f*p*p),axis=1)[sub].copy()
        old=raw[:,0]>0
        out=[]
        for i in range(0,len(options),128):
            w=np.array([(1,*c)for c in options[i:i+128]])
            good=raw@w.T>0
            oldgood=good[old].sum(axis=0)
            loss=old.sum()-oldgood
            gain=good.sum(axis=0)-old.sum()
            out.append(np.array([gain,loss])/len(a))
        scores.append(np.concatenate(out,axis=1))
    g,l=np.stack(scores).transpose(1,0,2)
    margin=np.minimum(.02-l.max(0),g[[0,3]].min(0)-.05)
    for j in np.argsort(margin)[-5:]:
        print(round(float(margin[j]),6),options[j],np.round(g[:,j],5),np.round(l[:,j],5),flush=True)
    return margin
def search():
    params=list(designs())
    a=sample(65536,38603648)
    m=test(a,params)
    frac=np.argsort(m)[-40:]
    opts=[params[x]for x in frac]
    b=sample(262144,38066233)
    test(b,opts)
