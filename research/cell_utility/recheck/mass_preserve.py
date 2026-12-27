"""Match old logit constraints across a trained BP residual and direct fits."""
import json
import sys
from pathlib import Path
import numpy as np
from .mass_clock import unit
from .mass_cross import archive,anchor,build,scores,guarded
from .mass_direct import best
from .mass_inputs import need,code
from .mass_score import decision

ROUTES = ("H","reverse","spectral","R","Q","B","Hfix","Rfix","Qfix","S1fix","Bfix","train")
LOCKED = ("H","reverse","spectral","Hfix","Rfix","Qfix","S1fix","Bfix","train")


def transforms(x,old,p,values):
    # Last hidden coordinate includes the bias transformation.
    a,b,c = values
    h = np.tanh(x@a)
    h0 = np.tanh(old@a)
    d = h-p@h0
    q = (1-p.sum(1))[:,None]
    return d@b+q*c,(h,h0,d,q)


def gradient(x,old,interp,initial,y,values):
    a,b,c = values
    res,(h,h0,d,q) = transforms(x,old,interp,values)
    s = initial+res
    s -= s.max(1,keepdims=True)
    e = np.exp(s)
    norm = e.sum(1,keepdims=True)
    err = (e/norm-np.eye(len(c))[y])/len(y)
    loss = np.mean(np.log(norm[:,0])-s[np.arange(len(y)),y])
    hidden = err@b.T
    gx = x.T@(hidden*(1-h**2))
    ga = old.T@((interp.T@hidden)*(1-h0**2))
    return loss,(gx-ga,d.T@err,(q.T@err)[0])


def train(x,y,ref,p,cache):
    z,inv = cache
    interp = ((unit(x)@z.T)**2)@inv
    rng = np.random.default_rng(9300)
    values = (rng.standard_normal((64,32))/8,np.zeros((32,60)),np.zeros(60))
    m,v = [[np.zeros_like(w) for w in values] for _ in range(2)]
    initial = x@(64*p)
    for i in range(1,17):
        _,grad = gradient(x,ref,interp,initial,y,values)
        for j,(w,g) in enumerate(zip(values,grad,strict=True)):
            m[j] = .9*m[j]+.1*g
            v[j] = .999*v[j]+.001*g*g
            w -= .02*(m[j]/(1-.9**i))/(np.sqrt(v[j]/(1-.999**i))+1e-8)
    return ("bp",64*p,*values)


def prepare(kind,old):
    if kind in ("B","Q","R"):
        return {}
    if kind=="spectral":
        return dict(spectral=anchor(old,"spectral"))
    raw = np.unique(old,axis=0)
    cache = dict(old=raw,H=anchor(old,"H"))
    if kind=="S1fix":
        cache["S1"] = anchor(old,"S1")
    return cache


def fit(kind,x,y,p,old,cache):
    fix = kind.endswith("fix")
    k = kind.removesuffix("fix")
    if k=="train":
        model = train(x,y,cache["old"],p,cache["H"])
    else:
        tag = "H" if k=="reverse" else k
        model = build(k,x,y,p,old,True,cache.get(tag))
    if not fix and k!="train":
        return model,None
    ref = cache["old"]
    z,inv = cache["H"]
    parent = (64 if k in ("B","train") else 2)*p
    correction = inv@(ref@parent-scores(model,ref))
    return model,(z,correction)


def infer(ready,x):
    model,correction = ready
    s = scores(model,x)
    if correction is not None:
        z,c = correction
        s += ((unit(x)@z.T)**2)@c
    return s


def retained(ready):
    m,c = ready
    return sum(a.nbytes for a in m[1:])+sum(a.nbytes for a in (c or ()))


def test_gradient():
    rng = np.random.default_rng(5626)
    x = rng.standard_normal((8,7))
    a = rng.standard_normal((13,7))
    m = rng.normal(size=(8,13))*.08
    base = rng.normal(size=(8,6))
    w = [rng.normal(size=s) for s in ((7,4),(4,6),6)]
    y = rng.integers(0,6,len(x))
    def f(v):
        return gradient(x,a,m,base,y,v)
    _,g = f(w)
    errors = []
    for j in range(3):
        for i in range(10):
            d = rng.normal(size=g[j].shape)
            h = 1e-5/np.linalg.norm(d)
            def along(t):
                var = list(w)
                var[j] = w[j]+t*d
                return f(var)[0]
            errors.append(abs((along(h)-along(-h))/(2*h)-np.sum(g[j]*d)))
    need(max(errors)<1e-7,"derivative")
    return float(max(errors))


def make(root):
    locks = json.loads(Path(__file__).with_name("mass_cross.json").read_bytes())
    x,p,support,chunks = archive(root)
    ids,y = support[7]
    old = chunks[0]
    q = np.vstack(chunks)
    cut = np.cumsum([len(t) for t in chunks])[:-1]
    parent = best(q@(2*p))
    need(np.array_equal(parent,best(q@(64*p))),"initial ranking")
    acts,stamps,structure = {},{},{}
    for kind in ROUTES:
        cache = prepare(kind,old)
        model = fit(kind,x[ids],y,p,old,cache)
        output = infer(model,q)
        raw = best(output)
        plus = guarded(raw,parent,y)
        ratio = 64 if kind in ("B","Bfix","train") else 2
        error = float(np.abs(output[:len(old)]-old@(ratio*p)).max())
        move = int((raw[:len(old)]!=parent[:len(old)]).sum())
        if kind in LOCKED:
            need(error<1e-8 and not move,"old scores")
        if kind=="train":
            a,b,c = model[0][2:]
            u = cache["old"]
            alpha = ((unit(q)@unit(u).T)**2)@cache["H"][1]
            residual,_ = transforms(q,u,alpha,(a,b,c))
            eq = float(abs(output-q@(64*p)-residual).max())
            need(eq<1e-8,"compilation")
        structure[kind] = [retained(model),error,move]
        for name,array in ((kind,raw),(kind+"+",plus)):
            acts[name] = np.split(array,cut)
            stamps[name] = [decision(part) for part in acts[name]]
            if name in locks["stamps"]:
                need(stamps[name]==locks["stamps"][name],"identity")
    need(stamps["H"]==stamps["Hfix"],"fixed point")
    return dict(stamps=stamps,structure=structure,compiled_error=eq,
                gradient_error=test_gradient()),acts


if __name__=="__main__":
    print(code(make(sys.argv[1])[0]))
