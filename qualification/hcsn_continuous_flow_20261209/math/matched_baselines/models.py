"""Ordered 8-point PenDigits classifiers and explicit reverse-mode rules."""
import numpy as np
from scipy.special import expit

MODELS = ("Transformer", "LIF", "GRU", "MLP")
COUNTS = dict(zip(MODELS, [3642, 3690, 3644, 3682]))


def initialize(name, seed):
    rng = np.random.default_rng(seed)

    def xavier(i, o):
        return rng.normal(size=(i, o)) * np.sqrt(2. / (i+o))

    if name == "MLP":
        p = dict(w=xavier(16, 136), b=np.zeros(136))
        width = 136
    elif name == "Transformer":
        p = dict(embed=rng.normal(size=(2, 16))*.50,
                 pos=rng.normal(size=(8, 16))*.25,
                 qkv=np.column_stack([xavier(16, 16) for _ in range(3)]),
                 proj=xavier(16, 16), up=xavier(16, 32),
                 c=np.zeros(32), down=xavier(32, 16), b=np.zeros(16))
        for k in ("1", "2", "3"):
            p["gain"+k] = np.ones(16)
            p["shift"+k] = np.zeros(16)
        width = 8*16
    elif name == "GRU":
        p = dict(ingate=np.column_stack([xavier(2, 23) for _ in range(3)]),
                 bias=np.zeros(69),
                 recurrent=np.column_stack([xavier(23, 23) for _ in range(2)]),
                 candidate=xavier(23, 23))
        width = 8*23
    elif name == "LIF":
        p = dict(w=rng.normal(size=(2, 32))*.60,
                 b=np.full(32, .5), rec=xavier(32, 32)*.5)
        width = 8*32
    else:
        raise ValueError(name)
    p["out"] = xavier(width, 10)
    p["intercept"] = np.zeros(10)
    assert sum(x.size for x in p.values()) == COUNTS[name]
    return p


def head(h, p):
    flat = h.reshape(len(h), -1)
    y = flat@p["out"] + p["intercept"]

    def backward(dy):
        g = dict(out=flat.T@dy, intercept=dy.sum(0))
        dh = (dy@p["out"].T).reshape(h.shape)
        return dh, g
    return y, backward


def mlp(x, p):
    flat = x.reshape(len(x), -1)
    a = np.tanh(flat@p["w"] + p["b"])
    y, pull = head(a, p)

    def backward(dy):
        da, g = pull(dy)
        du = da*(1.-a*a)
        g.update(w=flat.T@du, b=du.sum(0))
        return g
    return y, backward, None


def norm(x, p, k):
    a = x-x.mean(1, keepdims=True)
    inv = ((a*a).mean(1, keepdims=True)+1e-5)**-.5
    n = a*inv
    y = n*p["gain"+k]+p["shift"+k]

    def backward(dy, g):
        g["gain"+k] = (dy*n).sum(0)
        g["shift"+k] = dy.sum(0)
        u = dy*p["gain"+k]
        return (u-u.mean(1, keepdims=True)-n*(u*n).mean(1, keepdims=True))*inv
    return y, backward


def transformer(x, p):
    n = len(x)
    X = x.reshape(-1, 2)
    a = (X@p["embed"]).reshape(n, 8, 16)+p["pos"]
    a = a.reshape(-1, 16)
    z, pull1 = norm(a, p, "1")
    q, k, v = (z@p["qkv"]).reshape(n, 8, 3, 2, 8).transpose(2, 0, 3, 1, 4)
    factor = 1./np.sqrt(8.)
    weights = (q@k.swapaxes(-1,-2))*factor
    attn = np.exp(weights - weights.max(-1, keepdims=True))
    attn /= attn.sum(-1, keepdims=True)
    output = (attn@v).transpose(0, 2, 1, 3).reshape(-1, 16)
    res = a+output@p["proj"]
    h, pull2 = norm(res, p, "2")
    u = h@p["up"]+p["c"]
    sigmoid = expit(u)
    silu = u*sigmoid
    t, pull3 = norm(res+silu@p["down"]+p["b"], p, "3")
    logits, pullout = head(t.reshape(n, 8, 16), p)

    def backward(dy):
        dt, g = pullout(dy)
        d = pull3(dt.reshape(-1, 16), g)
        g.update(b=d.sum(0), down=silu.T@d)
        du = (d@p["down"].T)*(sigmoid+silu*(1.-sigmoid))
        g.update(c=du.sum(0), up=h.T@du)
        dres = d+pull2(du@p["up"].T, g)
        g["proj"] = output.T@dres
        dout = (dres@p["proj"].T).reshape(n, 8, 2, 8).transpose(0, 2, 1, 3)
        dv = attn.swapaxes(-1,-2)@dout
        da = dout@v.swapaxes(-1,-2)
        ds = factor*attn*(da-(da*attn).sum(-1, keepdims=True))
        dq = ds@k
        dk = ds.swapaxes(-1,-2)@q
        dqkv = np.stack([dq, dk, dv], 2).transpose(0, 3, 2, 1, 4).reshape(-1, 48)
        g["qkv"] = z.T@dqkv
        dx = dres+pull1(dqkv@p["qkv"].T, g)
        g.update(pos=dx.reshape(n, 8, 16).sum(0), embed=X.T@dx)
        return g
    return logits, backward, None


def gru(x, p):
    n = len(x)
    X = x.reshape(-1,2)
    features = (X@p["ingate"]+p["bias"]).reshape(n,8,69)
    h = np.zeros((n,23))
    sequence = []
    states = np.empty((n,8,23))
    for j in range(8):
        zr = expit(features[:,j,:46]+h@p["recurrent"])
        z, r = zr[:,:23], zr[:,23:]
        rh = r*h
        c = np.tanh(features[:,j,46:]+rh@p["candidate"])
        sequence.append((h,z,r,rh,c))
        h = z*h+(1.-z)*c
        states[:,j] = h
    logits, pull = head(states, p)

    def backward(dy):
        dh, g = pull(dy)
        carry = np.zeros((n,23))
        dcand, drec = np.zeros((23,23)), np.zeros((23,46))
        f = np.empty_like(features)
        for j in range(7,-1,-1):
            prev,z,r,rh,c = sequence[j]
            v = dh[:,j]+carry
            dz = (prev-c)*v
            dc = (1.-z)*v*(1.-c*c)
            dcand += rh.T@dc
            drh = dc@p["candidate"].T
            q = f[:,j,:46]
            q[:,:23] = dz*z*(1.-z)
            q[:,23:] = drh*prev*r*(1.-r)
            f[:,j,46:] = dc
            drec += prev.T@q
            carry = z*v+drh*r+q@p["recurrent"].T
        a = f.reshape(-1,69)
        g.update(candidate=dcand, recurrent=drec, ingate=X.T@a, bias=a.sum(0))
        return g
    return logits, backward, None


def lif(x, p, anchor=None):
    n = len(x)
    X = x.reshape(-1,2)
    drive = (X@p["w"]+p["b"]).reshape(n,8,32)
    membrane = np.zeros((n,32))
    spike = np.zeros_like(membrane)
    spikes = np.empty_like(drive)
    margins = np.empty_like(drive)
    for j in range(8):
        membrane = .8*(membrane-spike)+drive[:,j]+spike@p["rec"]
        m = membrane-1.
        margins[:,j] = m
        if anchor is None:
            spike = (m>=0.).astype(float)
        else:
            # Only used in the synthetic gradient audit, never for training.
            base = anchor[:,j]
            spike = (base>=0.).astype(float)+(np.arctan(np.pi*m)-np.arctan(np.pi*base))/np.pi
        spikes[:,j] = spike
    logits, pull = head(spikes, p)

    def backward(dy):
        ds, g = pull(dy)
        # dm from future steps acts via both membrane and reset paths.
        derivative = 1./(1.+(np.pi*margins)**2)
        rec = np.zeros_like(p["rec"])
        carry = np.zeros((n,32))
        dm = np.empty_like(drive)
        for j in range(7,-1,-1):
            u = ds[:,j]+carry@p["rec"].T-.8*carry
            carry = .8*carry+u*derivative[:,j]
            dm[:,j] = carry
            if j>0:
                rec += spikes[:,j-1].T@carry
        a = dm.reshape(-1,32)
        g.update(w=X.T@a, b=a.sum(0), rec=rec)
        return g
    return logits, backward, margins


FORWARD = dict(zip(MODELS, (transformer,lif,gru,mlp)))


def loss(logits, targets):
    z = logits-logits.max(1,keepdims=True)
    prob = np.exp(z)
    denom = prob.sum(1)
    idx = np.arange(len(z))
    value = np.mean(np.log(denom)-z[idx,targets])
    prob /= denom[:,None]
    prob[idx,targets] -= 1.
    return value, prob/len(z)

