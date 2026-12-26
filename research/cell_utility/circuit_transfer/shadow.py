"""Service and shadow choices. Update only from signed, paired differences."""
import numpy as np

from observed import require,G

V = range(4)
SPECS = (("quarter",4,4),("all",1,4),("half",2,4),("eighth",8,4),
         ("slow",4,1),("leader",4,0))
SEED = int("079f3c8e2b48d7f4",16)
# Indexed by service graph, sender and independent binary draw.
ALT = np.array([[[k for k in V if k!=i and k!=g[i]] for i in V] for g in G])
INCIDENCE = (np.arange(4)[None,:,None]==G.T[:,None,:]).astype(float)
AGENT = np.arange(4)


def distribution(score,rate):
    if not rate:
        top = score==score.max(-1,keepdims=True)
        return top/top.sum(-1,keepdims=True)
    x = rate*score
    c = np.sort(x,axis=-1)[...,::-1].cumsum(-1)
    cut = ((c-1)/np.arange(1,10)).max(-1,keepdims=True)
    p = np.maximum(x-cut,0.)
    require(np.allclose(p.sum(-1),1,rtol=0,atol=1e-9))
    return p/p.sum(axis=-1,keepdims=True)


def choices(p,u):
    require(u.ndim==2 and u.shape==p.shape[:2] and (u>=0).all() and (u<1).all())
    c = p.cumsum(-1)
    c[...,-1] = 1.
    return (c<=u[...,None]).sum(-1)


def targets(graph,coin):
    require(coin.shape==graph.shape+(4,) and coin.dtype.kind in "iu"
            and (coin>=0).all() and (coin<2).all())
    return ALT[graph[...,None],AGENT,coin]


def valid_delta(n,values,d):
    require(n.dtype.kind in "iu" and values.dtype.kind=="i"
            and n.ndim==2 and n.shape[1]==4 and values.shape==(4,)+n.shape and d in (1,2,4,8))
    require((n>0).all() and (n<=127).all() and (values>=-127).all() and (values<=127).all())
    require((np.abs(values.astype(np.int64)).sum(0)<=(n.astype(np.int64)+d-1)//d).all())


def encode(n,values,d):
    valid_delta(n,values,d)
    data = np.empty(n.shape+(5,),np.int8)
    data[:,:,0] = n
    data[:,:,1:] = values.transpose(1,2,0)
    return data.tobytes()


def decode(payload,count,d):
    require(type(payload) is bytes and len(payload)==count*20)
    a = np.frombuffer(payload,np.int8).astype(np.int64).reshape(count,4,5)
    n = a[:,:,0]
    diff = a[:,:,1:].transpose(2,0,1)
    valid_delta(n,diff,d)
    return n,diff


def gradient(mates,diff,n,d):
    # For each graph, credit the sender whose shadow agrees with its edge.
    z = np.zeros(mates.shape[:2]+(9,))
    for i in V:
        delta = (diff[:,:,i]/n[:,i])*(d/2)
        z += delta[...,None]*INCIDENCE[i,mates[:,:,i]]
    return z-z.mean(-1,keepdims=True)


class Observer:
    def __init__(self,n,d,rate):
        require(type(n) is int and n>0 and type(d) is int and type(rate) is int
                and d in (1,2,4,8) and rate in (0,1,4))
        self.n,self.d,self.rate = n,d,rate
        self.scores = np.zeros((4,n,9))
        self.norm = np.zeros(n)
        self.step = 0
        self.mates = None

    def choose(self,u,coin):
        require(self.step<64 and self.mates is None)
        g = choices(distribution(self.scores,self.rate),u)
        alt = targets(g,coin)
        self.mates = alt.copy()
        return g,alt

    def learn(self,step,frame):
        require(type(step) is int and step==self.step and self.mates is not None)
        n,diff = decode(frame,self.n,self.d)
        z = gradient(self.mates,diff,n,self.d)
        self.scores += z
        self.norm += np.einsum("irj,irj->r",z,z)
        self.mates = None
        self.step += 1
