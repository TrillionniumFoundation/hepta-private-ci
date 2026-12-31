import numpy as np
from r2_vec import initial,draw,trace,families
def probe():
    bank,decays=initial()
    rng=np.random.default_rng(8369342)
    co=[(r,f,s)for r in [-2,-1,-.5,0,.5,1,1.5,2,3,4,6,8]for f in [.25,.375,.5,.625,.75] for s in [-4,-2,0,2,4,6]]
    M=np.array([(1+r,r,f*(1+s),f*s)for r,f,s in co]).T
    info=[]
    for law in families:
        x,y=draw(rng,24576,law)
        h,e=trace(x,bank,decays)
        def test(v):
            a=v*y[:,None]
            return (a@M>0).mean(0)-(a[:,0]>0).mean()
        info.append([test(h),test(e)])
    V=np.array(info).transpose(1,2,0)
    margin=V-np.asarray([.05,-.02,-.02,.05,-.02,-.02])
    for r in [0,1]:
        for j in np.argsort(margin[r].min(1))[-6:]:
            print(r,co[j],np.round(V[r,j],5).tolist())
        for c in [(0,.375,0),(0,.5,0),(.5,.5,2),(0,.5,2)]:
            print(r,c,np.round(V[r,co.index(c)],5).tolist())
