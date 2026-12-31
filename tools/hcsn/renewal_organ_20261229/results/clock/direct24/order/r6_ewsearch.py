from pathlib import Path
import sys,numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_cmp as c
import r5_tight as t
import r5_frontier as f
import r5_abs as a
def search(X):
    for eps in (0,.00005,.0001,.00025,.0005):
        try:a.suggest(X,.81,eps,strict=True)
        except AssertionError:print('no')
    B,O,K=f.features(X)
    b=np.array(B,dtype=float)/t.r.DEN
    p=np.array([v for v,w in K],dtype=float)/t.r.DEN
    cand=[]
    for coeff in range(336,341):
        for pen in range(99,128):
            for fast in range(54,62):
                v=[coeff*100000,10**9,1020123,fast*100000,0,0,0,pen*100000]
                m=np.array(v)@b>0
                q=b@m
                if p[0]+q[0]<.810001 or min(q[1:4])<0 or max(-q[4:]/p)>.009999:continue
                cand.append((p[1]+q[1],v))
    for x,v in sorted(cand,reverse=True)[:3]:
        print(x,v,c.write(X,v)['profile'],flush=True)
if __name__=='__main__':search(t.compute(.664,10))
