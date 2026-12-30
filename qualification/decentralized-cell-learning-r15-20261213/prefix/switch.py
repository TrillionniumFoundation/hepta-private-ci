"""Exploratory one-switch grid from calibration only. No planning or evaluation tasks."""
from itertools import product
import sys
import numpy as np
from tree import source, streams, masks, DOMAINS, STEPS


def best(x,m,y,b):
    ans = 0
    for j in range(4):
        repeated = np.maximum.accumulate(x[:,j,1:]==x[:,j,:-1],axis=1)
        age = np.zeros_like(m[:,j])
        for n in range(1,b+1):
            age[:,n] = (age[:,n-1]+1)*(m[:,j,n]==m[:,j,n-1])
        for wait,g,stop in product([2,3,4,5,6,7,8,10,12,14,16],[0,1,2,3,4,6],[False,True]):
            hit = (age[:,2:b+1]>=g)&(np.arange(2,b+1)[None,:]>=wait)
            if stop:
                hit &= ~repeated[:,:b-1]
            n = np.where(hit.any(axis=1),hit.argmax(axis=1)+2,b)
            ix = np.arange(len(n))
            for k in range(4):
                if k!=j:
                    ans = max(ans,int(((m[ix,j,n]|m[ix,k,b-n])==y).sum()))
    return ans


if __name__ == '__main__':
    data = []
    for domain in DOMAINS:
        _,env,starts = source(sys.argv[1],domain)
        data.extend(masks(streams(domain,r,starts,env)) for r in range(1,65))
    x,t,y = map(np.array,zip(*data,strict=True))
    print([best(x,t & y.astype(np.uint32)[:,None,None],y,b) for b in STEPS])
