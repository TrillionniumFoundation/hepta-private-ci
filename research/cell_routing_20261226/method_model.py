"""The same per-action score operates across catalogs of different sizes."""
import numpy as np
from scipy.special import softmax

from method_data import Q,WIDTH,WORDS,PAST,FIELDS,join,relation,sha
from prefix import require

RIDGES = (0.1,1,10,100,1000)
EPOCHS = (1,2,4,8,16)
DIRECT = ("direct","no_action","no_overlap")
MODELS = (*DIRECT,"lexical","bp","softmax")
CLIP = 1<<30
SEED = 52830
PENALTY = 0.0001


def as_design(data):
    return join(data.base,relation(data.catalog),data.prev)


def sufficient(raw,y):
    n,m,d = raw.shape
    require(raw.dtype==np.uint16 and raw.max()<=Q and np.all((0<=y)&(y<m)) and len(y)==n,
            "training range")
    require(n*m*m*Q**2<2**53,"exact double summation")
    g = np.zeros((d,d),float)
    b = np.zeros(d,float)
    for start in range(0,n,512):
        rows = raw[start:start+512].astype(float)
        flat = rows.reshape(-1,d)
        sums = rows.sum(axis=1)
        selected = rows[np.arange(len(rows)),y[start:start+len(rows)]]
        g += m*(flat.T@flat)-sums.T@sums
        b += m*selected.sum(axis=0)-sums.sum(axis=0)
    require(np.array_equal(g,g.T) and g.max()<2**53,"gram")
    return g.astype(np.int64),b.astype(np.int64)


def ridge(g,b,m,penalty,name):
    keep = np.ones(WIDTH,bool)
    if name=="no_action":
        from method_data import HISTORY
        keep[-HISTORY:] = False
    elif name=="no_overlap":
        keep[:WORDS] = False
    else:
        require(name=="direct","linear fit")
    a = g[np.ix_(keep,keep)]/(m*Q*Q)+penalty*np.eye(keep.sum())
    w = np.zeros(WIDTH)
    w[keep] = np.linalg.solve(a,b[keep]/(m*Q))
    return [w]


def lexical():
    w = np.zeros(WIDTH)
    for j,u in enumerate((4,2,2,1)):
        w[j*2*FIELDS:(j*2+1)*FIELDS] = u
    return [w]


def forward(flat,p):
    if len(p)==1:
        return flat@p[0],None
    w,u,v = p
    h = np.tanh(flat@u)
    return flat@w+h@v,h


def score(raw,p):
    a = raw.reshape(-1,raw.shape[-1]).astype(float)/Q
    s,_ = forward(a,p)
    require(np.isfinite(s).all() and np.max(np.abs(s))<1e6,"finite scores")
    return np.rint(s*CLIP).astype(np.int64).reshape(raw.shape[:2])


def losses(x,y,p,name):
    n,m,d = x.shape
    flat = x.reshape(-1,d)
    f,h = forward(flat,p)
    scores = f.reshape(n,m)
    target = np.eye(m)[y]
    if name=="softmax":
        prob = softmax(scores,axis=1)
        errs = prob-target
        loss = -np.log(prob[np.arange(n),y]).mean()
    else:
        require(name=="bp","loss")
        errs = scores-target
        errs -= errs.mean(axis=1,keepdims=True)
        loss = np.sum(errs**2)/(2*n)
    r = errs.reshape(-1)/n
    gradients = [flat.T@r]
    if h is not None:
        gradients.extend((flat.T@((r[:,None]*p[2])*(1-h*h)),h.T@r))
    for q,g in zip(p,gradients,strict=True):
        loss += 0.5*PENALTY*np.sum(q*q)
        g += PENALTY*q
    return loss,gradients


def steps(raw,y,name):
    seed = np.random.default_rng(SEED)
    p = [np.zeros(WIDTH)]
    if name=="bp":
        u = np.random.default_rng(SEED+1).normal(0,0.15,(WIDTH,16))
        p += [u,np.zeros(16)]
    state = [(np.zeros_like(a),np.zeros_like(a)) for a in p]
    t = 0
    for epoch in range(1,max(EPOCHS)+1):
        ids = seed.permutation(len(y))
        eta = (0.004 if name=="bp" else 0.04)/(1+0.1*(epoch-1))
        for start in range(0,len(y),256):
            t += 1
            here = ids[start:start+256]
            _,g = losses(raw[here].astype(float)/Q,y[here],p,name)
            for (m,v),a,b in zip(state,p,g,strict=True):
                m *= 0.9
                v *= 0.999
                m += 0.1*b
                v += 0.001*b*b
                a -= eta*(m/(1-0.9**t))/(np.sqrt(v/(1-0.999**t))+1e-8)
        if epoch in EPOCHS:
            yield epoch,p


def assess(raw,y,params):
    pred = np.concatenate([score(raw[i:i+512],params) for i in range(0,len(y),512)])
    ties = (pred==pred.max(axis=1,keepdims=True)).sum(axis=1)
    return dict(correct=int(np.sum(pred.argmax(axis=1)==y)),ties=int((ties>1).sum()),
                n=len(y),scores=sha(pred),parameters=[sha(a) for a in params])
