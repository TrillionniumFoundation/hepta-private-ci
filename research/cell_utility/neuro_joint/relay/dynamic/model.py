"""Eight scalar votes, one selected ring and finite actual message payloads."""
import numpy as np

from ..model import BASE, BYTES, check, initialize, sigmoid


VOTE_BYTES = 8*4
SLOTS = 1959


def votes(seed,dtype=np.float32):
    rng = np.random.default_rng([seed,19])
    return dict(routing=(rng.normal(size=(8,40))/np.sqrt(320)).astype(dtype),
                intercept=np.zeros(1,dtype=dtype))


def weights(seed,stage,name,dtype=np.float32):
    if name=="large":
        rng = np.random.default_rng([seed,stage,1])
        def draw(shape,fan):
            return (rng.normal(size=shape)/np.sqrt(fan)).astype(dtype)
        return dict(w=draw((320,6),320),u=draw((6,4),6),r=draw((4,),4),
                    b=np.zeros(6,dtype=dtype),c=np.zeros(4,dtype=dtype),o=np.zeros(1,dtype=dtype))
    p = initialize(seed,stage,name=="mlp",dtype)
    if name!="plain":
        p["context"] = np.zeros(4,dtype=dtype)
    return p


def features(x):
    return x.reshape(-1,40,8).transpose(2,0,1).copy()


def uplink(row,gate):
    scalars = np.einsum("nbi,ni->nb",row,gate["routing"])
    payload = scalars.astype("<f4",copy=False).tobytes()
    check(len(payload)==row.shape[1]*VOTE_BYTES,"vote charge")
    return payload


def controller(payload,n,intercept):
    # The only arguments available to this reducer are the fixed-width
    # incoming votes, public batch length and the trained scalar intercept.
    check(len(payload)==n*VOTE_BYTES and n>0,"invalid vote length")
    incoming = np.frombuffer(payload,dtype="<f4").reshape(8,n)
    check(np.isfinite(incoming).all() and np.isfinite(intercept).all(),"invalid vote")
    probability = sigmoid(incoming.sum(axis=0)+intercept)
    return np.tile(probability.astype("<f4",copy=False),(8,1)).tobytes()


def broadcast(payload,n):
    check(len(payload)==n*VOTE_BYTES and n>0,"broadcast size")
    matrix = np.frombuffer(payload,dtype="<f4").reshape(8,n)
    check((matrix==matrix[:1]).all() and (matrix>=0.).all() and
          (matrix<=1.).all(),"inconsistent or invalid broadcast")
    return matrix


def gate_values(row,gate,wire):
    if wire:
        n = row.shape[1]
        return broadcast(controller(uplink(row,gate),n,gate["intercept"]),n)
    # Real-arithmetic reference only for gradient checks.
    q = sigmoid(np.einsum("nbi,ni->nb",row,gate["routing"]).sum(axis=0)+gate["intercept"])
    return np.broadcast_to(q,(8,len(q)))


def direction(policy,p,u,rate):
    if policy=="sample":
        return u<p
    if policy=="random":
        return u<rate
    if policy=="forward":
        return np.zeros(len(p),dtype=bool)
    if policy=="reverse":
        return np.ones(len(p),dtype=bool)
    if policy=="invert":
        return p<.5
    check(policy in ("dynamic","parallel"),"unregistered policy")
    return p>=.5


def send(h,graph,wire):
    value = h[graph,np.arange(h.shape[1])]
    if wire:
        payload = value.astype("<f4",copy=False).tobytes()
        check(2*len(payload)==h.shape[1]*BYTES,"selected message size")
        value = np.frombuffer(payload,dtype="<f4").reshape(value.shape)
    return value


def forward(p,gate,x,policy,u=None,rate=None,wire=True):
    local = features(x)
    probabilities = gate_values(local,gate,wire)
    prob = probabilities[0]
    ctx = 2*probabilities-1
    if policy=="mlp":
        a = np.tanh(x @ p["w"]+p["b"])
        h = np.tanh(a @ p["u"]+p["c"]+ctx[0,:,None]*p["context"])
        return h @ p["r"]+p["o"],(x,a,h,ctx[0])
    rev = direction(policy,prob,u,rate)
    step = np.where(rev,1,-1)
    graph = (BASE[:,None]+step)%8
    parallel = policy=="parallel"
    a = np.tanh(local @ p["w"]+p["b"])
    first = send(a,graph,wire)
    if parallel:
        second = send(a,(graph+step)%8,wire)
    offset = a*p["s"]+p["c"]+ctx[:,:,None]*p["context"]
    h = np.tanh(a @ p["u"]+first @ p["v"]+offset)
    if not parallel:
        second = send(h,graph,wire)
    z = np.tanh(h @ p["u"]+second @ p["v"]+offset)
    logits = np.einsum("nbi,ni->b",z,p["r"])+p["o"]
    return logits,(local,a,first,h,second,z,step,parallel,ctx,prob,rev)


def gradient(p,tape,logits,y,baseline=None,mass=1.):
    g = (sigmoid(logits)-y)*(mass/len(y))
    d = dict(o=g.sum(keepdims=True))
    if "s" not in p:
        x,a,h,ctx = tape
        d["r"] = h.T @ g
        dh = g[:,None]*p["r"]*(1-h*h)
        d["u"] = a.T @ dh
        d["c"] = dh.sum(axis=0)
        d["context"] = ctx @ dh
        da = (dh @ p["u"].T)*(1-a*a)
        d["w"] = x.T @ da
        d["b"] = da.sum(axis=0)
        return d,None
    local,a,first,h,second,z,step,parallel,ctx,prob,rev = tape
    transpose = lambda v:v.transpose(0,2,1)
    inv = (BASE[:,None]-step)%8
    d["r"] = np.einsum("nbi,b->ni",z,g)
    last = g[None,:,None]*p["r"][:,None,:]*(1-z*z)
    via = send(last @ transpose(p["v"]),inv,False)
    dh = last @ transpose(p["u"])
    if not parallel:
        dh += via
    middle = dh*(1-h*h)
    d["u"] = transpose(a) @ middle+transpose(h) @ last
    d["v"] = transpose(first) @ middle+transpose(second) @ last
    d["c"] = (middle+last).sum(axis=1,keepdims=True)
    d["s"] = np.array([(a*(middle+last)).sum()])
    d["context"] = np.einsum("nb,nbi->i",ctx,middle+last)
    da = middle @ transpose(p["u"])+send(middle @ transpose(p["v"]),inv,False)
    if parallel:
        da += send(via,inv,False)
    da += (middle+last)*p["s"]
    da *= 1-a*a
    d["w"] = transpose(local) @ da
    d["b"] = da.sum(axis=1,keepdims=True)
    dv = None
    if baseline is not None:
        loss = np.logaddexp(0.,logits)-y*logits
        advantage = (loss-baseline)*(rev-prob)*(mass/len(y))
        smooth = 2*prob*(1-prob)*((middle+last).sum(axis=0) @ p["context"])
        delta = smooth+advantage
        dv = dict(routing=np.einsum("nbi,b->ni",local,delta),
                  intercept=delta.sum(keepdims=True))
    return d,dv
