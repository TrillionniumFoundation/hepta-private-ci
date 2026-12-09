"""Batched backward expectation over a fixed task's finite 200-symbol transitions."""
import numpy as np

from ops import DENSE,PROPOSAL,STATE,STARTS,mapped

def matrices():
    result=np.zeros((25,25,25),dtype=np.int64)
    for e in range(25):
        for x in range(25):
            for a in range(10):
                for b in range(10):
                    for s in range(2):
                        result[e,x,mapped(e,x,(a,b,s))]+=1
    assert (result.sum(axis=2)==200).all()
    return result

def evaluate(table,proposals,editor,policies):
    a=np.asarray([v[0] for v in table],dtype=float)
    f=np.asarray([v[1] for v in table],dtype=float)
    loss=np.asarray([v[2] for v in table])+DENSE*(a+f)
    mse=np.asarray([v[3] for v in table])
    short=np.asarray([v[4] for v in table],dtype=int)
    prob=proposals[editor].astype(float)/200
    accept=loss[np.newaxis,:]<loss[:,np.newaxis]
    acc=prob*accept
    refused=(prob*(~accept)).sum(axis=1)
    # Four additive coordinates: protected MSE, dense MAC, lookups, proposal mappings.
    count=len(policies)
    end=np.zeros((25,count,4));end[:,:,0]=mse[:,None]
    later=[end,end]
    wants_dynamic=np.array([t=="dynamic" for t,v in policies])
    for depth in (2,1,0):
        follow=(acc@later[1].reshape(25,-1)).reshape(25,count,4)+refused[:,None,None]*later[0]
        follow[:,:,1]+=(prob@(a+f))[:,None]
        if depth==0:follow[:,:,1]+=f[:,None]
        follow[:,:,3]+=1
        now=[]
        for bit in (0,1):
            go=np.array([depth<n if t=="fixed" else bool(n & 1<<(2*depth+bit)) for t,n in policies])
            v=np.where(go[None,:,None],follow,end)
            v[:,:,2]+=wants_dynamic[None,:]
            now.append(v)
        later=now
    answer=np.stack([later[short[s]][s] for s in STARTS])
    answer[:,:,1]+=a[STARTS,None]
    return answer

def J(array):
    return array[...,0]+DENSE*array[...,1]+STATE*array[...,2]+PROPOSAL*array[...,3]
