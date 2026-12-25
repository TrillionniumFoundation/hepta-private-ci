"""Small directed recurrent circuits and a matched single MLP, in NumPy."""
import numpy as np


SLOTS = 1634
D = 8
WIDTH = 4
BASE = np.arange(D)
BYTES = D*WIDTH*2*4


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def initialize(seed,stage,mlp=False,dtype=np.float32):
    rng = np.random.default_rng([seed,stage,1])
    def draw(shape,fan):
        return (rng.standard_normal(shape)/np.sqrt(fan)).astype(dtype)
    def bias(*shape):
        return np.zeros(shape,dtype=dtype)
    if mlp:
        p = dict(w=draw((320,5),320),b=bias(5),u=draw((5,4),5),c=bias(4),
                 r=draw((4,),4),o=bias(1))
    else:
        p = dict(w=draw((8,40,4),40),b=bias(8,1,4),u=draw((8,4,4),8),
                 v=draw((8,4,4),8),c=bias(8,1,4),s=np.ones(1,dtype=dtype),
                 r=draw((8,4),32),o=bias(1))
    check(sum(v.size for v in p.values())==SLOTS,"parameter mismatch")
    return p


def sigmoid(logits):
    return 1/(1+np.exp(-logits))


def bce(logits,y):
    return float(np.mean(np.logaddexp(0.,logits)-y*logits,dtype=np.float64))


def dispatch(x,predecessor,drop,serialized):
    message = x[predecessor]
    if drop is not None:
        message[predecessor==drop] = 0
    if serialized:
        payload = message.astype("<f4",copy=False).tobytes()
        check(2*len(payload)==BYTES*x.shape[1],"wrong payload")
        message = np.frombuffer(payload,dtype="<f4").reshape(message.shape)
    return message


def forward(p,x,graph=None,parallel=False,drop=None,serialized=False):
    if graph is None:
        a = np.tanh(x @ p["w"]+p["b"])
        h = np.tanh(a @ p["u"]+p["c"])
        return h @ p["r"]+p["o"],(x,a,h)
    # Endpoint, batch, 40 columns. Columns i, i+8, ..., i+312 stay at i.
    data = x.reshape(-1,40,8).transpose(2,0,1).copy()
    a = np.tanh(data @ p["w"]+p["b"])
    first = dispatch(a,graph,drop,serialized)
    if parallel:
        second = dispatch(a,graph[graph],drop,serialized)
    offset = a*p["s"]+p["c"]
    h = np.tanh(a @ p["u"]+first @ p["v"]+offset)
    if not parallel:
        second = dispatch(h,graph,drop,serialized)
    z = np.tanh(h @ p["u"]+second @ p["v"]+offset)
    score = np.einsum("nbi,ni->b",z,p["r"])+p["o"]
    return score,(data,a,first,h,second,z,graph,parallel)


def gradient(p,tape,logits,y):
    g = (sigmoid(logits)-y)/len(y)
    d = dict(o=g.sum(keepdims=True))
    if "s" not in p:
        x,a,h = tape
        d["r"] = h.T @ g
        dh = g[:,None]*p["r"]*(1-h*h)
        d["u"] = a.T @ dh
        d["c"] = dh.sum(axis=0)
        da = (dh @ p["u"].T)*(1-a*a)
        d["w"] = x.T @ da
        d["b"] = da.sum(axis=0)
        return d
    x,a,first,h,second,z,graph,parallel = tape
    inv = np.argsort(graph)
    transpose = lambda m:m.transpose(0,2,1)
    d["r"] = np.einsum("nbi,b->ni",z,g)
    last = g[None,:,None]*p["r"][:,None,:]*(1-z*z)
    via = (last @ transpose(p["v"]))[inv]
    dh = last @ transpose(p["u"])
    if not parallel:
        dh += via
    middle = dh*(1-h*h)
    d["u"] = transpose(a) @ middle+transpose(h) @ last
    d["v"] = transpose(first) @ middle+transpose(second) @ last
    d["c"] = (middle+last).sum(axis=1,keepdims=True)
    d["s"] = np.array([(a*(middle+last)).sum()])
    da = middle @ transpose(p["u"])+(middle @ transpose(p["v"]))[inv]
    if parallel:
        da += via[inv]
    da += (middle+last)*p["s"]
    da *= 1-a*a
    d["w"] = transpose(x) @ da
    d["b"] = da.sum(axis=1,keepdims=True)
    return d


class Adam:
    def __init__(self,p):
        self.first = {k:np.zeros_like(x) for k,x in p.items()}
        self.second = {k:np.zeros_like(x) for k,x in p.items()}
        self.step = 0

    def update(self,p,d):
        self.step += 1
        for k,x in p.items():
            f,v = self.first[k],self.second[k]
            f *= .9
            f += .1*d[k]
            v *= .999
            v += .001*d[k]**2
            x -= (.003/(1-.9**self.step))*f/(np.sqrt(v/(1-.999**self.step))+1e-8)
