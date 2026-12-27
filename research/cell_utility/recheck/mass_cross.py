"""Cross the edit solver with an independently imposed support rule."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from .mass_clock import unit
from .mass_direct import best
from .mass_inputs import N,D,admit,code,data,need,read_array
from .mass_menu import inputs,features,PINS
from .mass_score import decision

DIGEST = {
    "t":"4435b35e877f056168c54bdcd41535dbacb23593ed129f1dc3d07e778e0d5f1a",
    "f":"415c2709d141cde15dc4fd17b740a7de41514c7ba9c023462970dfe125fa5edb"}
STRENGTH = dict(Q=0,H=np.inf,S1=1,S16=16,S256=256,S4096=4096)
METHODS = ["P","R","B",*STRENGTH,"spectral","reverse"]
REGIMES = ("old","one","two","three","four")


def extension(root,key):
    raw = (Path(root)/("massive_"+key+".json")).read_bytes()
    need(sha256(raw).hexdigest()==DIGEST[key],"panel")
    d = json.loads(raw)
    need(d["prior"]==PINS["v"],"parent")
    n = 2130 if key=="t" else 1990
    x = read_array(root,key,"features",d,(n,63)).astype(float)
    need(np.max(abs(x))<=124,"range")
    return np.column_stack([x/31,np.ones(n)]),d["third" if key=="t" else "fourth"]


def archive(root):
    x,p,ix,y,*_ = inputs(root)
    _,labels,lang,_,flags,_ = data(root)
    e,_ = features(root,"e")
    v,_ = features(root,"v")
    q = (x[N:],e[D:],v[:2200],extension(root,"t")[0],extension(root,"f")[0])
    need([len(z) for z in q]==[472,2320,2200,2130,1990],"lengths")
    supports = {j:admit(labels,lang,flags,15,j) for j in range(1,8)}
    supports[0] = (ix[:0],y[:0])
    need(np.array_equal(supports[7][0],ix) and np.array_equal(supports[7][1],y),"union")
    return x,p,supports,q


def anchor(old,k):
    if k=="Q":
        return None
    if k=="spectral":
        a = unit(old)
        lam,r = np.linalg.eigh((a@a.T)**2)
        use = lam>lam[-1]*1e-11
        need(int(use.sum())==468,"reference rank")
        return a,(r[:,use]/lam[use])@r[:,use].T
    # Keep duplicate multiplicity in the finite penalty, collapse equal rows for the hard constraint.
    a,m = np.unique(old,axis=0,return_counts=True)
    a = unit(a)
    gram = (a@a.T)**2
    strength = STRENGTH.get(k,np.inf)
    penalty = np.diag(1/(strength*m))
    return a,np.linalg.solve(gram+penalty,np.eye(len(a)))


def basis(x,cache):
    u = unit(x)
    gram = (u@u.T)**2
    if cache is None:
        return u,gram,None
    a,inv = cache
    cross = (u@a.T)**2
    alpha = cross@inv
    gram = gram-alpha@cross.T
    return np.vstack((u,a)),(gram+gram.T)*.5,alpha


def reverse(gram,d):
    # Feature coordinates on the span of this support. L L^T = K.
    l = np.linalg.cholesky(gram)
    z = np.zeros_like(d)
    g = l.T@(l@z-d)+z
    z -= np.linalg.solve(l.T@l+np.eye(len(l)),g)
    return np.linalg.solve(l.T,z)


def quadratic(x,d,cache,back=False):
    u,k,a = basis(x,cache)
    c = reverse(k,d) if back else np.linalg.solve(k+np.eye(len(k)),d)
    if a is not None:
        c = np.vstack((c,-a.T@c))
    return u,c


def residual_bp(x,y,p):
    rng = np.random.default_rng(9300)
    a = rng.standard_normal((64,32))/8
    b = np.zeros((32,60))
    c = np.zeros(60)
    values = (a,b,c)
    m,v = [[np.zeros_like(z) for z in values] for _ in range(2)]
    target = np.eye(60)[y]
    initial = x@(64*p)
    for t in range(1,17):
        h = np.tanh(x@a)
        logits = initial+h@b+c
        s = np.exp(logits-logits.max(axis=1,keepdims=True))
        err = (s/s.sum(axis=1,keepdims=True)-target)/len(y)
        grads = (x.T@((err@b.T)*(1-h*h)),h.T@err,err.sum(0))
        for j,(r,g) in enumerate(zip(values,grads,strict=True)):
            m[j] = .9*m[j]+.1*g
            v[j] = .999*v[j]+.001*g*g
            r -= .02*(m[j]/(1-.9**t))/(np.sqrt(v[j]/(1-.999**t))+1e-8)
    return values


def build(k,x,y,p,old,prepared=False,cache=None):
    parent = 2*p
    if k=="P" or len(x)==0:
        return ("linear",parent)
    if k=="B":
        return ("bp",64*p,*residual_bp(x,y,p))
    d = np.eye(60)[y]-x@parent
    if k=="R":
        return ("linear",parent+np.linalg.solve(x.T@x+64*np.eye(64),x.T@d))
    need(k in METHODS,"algorithm")
    if not prepared:
        cache = anchor(old,k)
    return ("quadratic",parent,*quadratic(x,d,cache,k=="reverse"))


def scores(model,x):
    kind,p,*other = model
    if kind=="linear":
        return x@p
    if kind=="bp":
        a,b,c = other
        return x@p+np.tanh(x@a)@b+c
    u,coef = other
    return x@p+((unit(x)@u.T)**2)@coef


def guarded(pick,parent,y):
    active = np.bincount(y,minlength=60)>0
    return np.where(active[pick]&active[parent],pick,parent)


def make(root):
    x,p,sets,q = archive(root)
    query = np.vstack(q)
    cuts = np.cumsum([len(z) for z in q])[:-1]
    old = q[0]
    parent = query@(2*p)
    before = best(parent)
    stamps,decisions,drift,equiv = {},{},{},{}
    def record(k,model,y):
        s = scores(model,query)
        pick = best(s)
        safe = guarded(pick,before,y)
        for name,a in [(k,pick),(k+"+",safe)]:
            parts = np.split(a,cuts)
            stamps[name] = [decision(z) for z in parts]
            decisions[name] = parts
        delta = s[:len(old)]-parent[:len(old)]
        drift[k] = [float(abs(delta).max()),int((pick[:len(old)]!=before[:len(old)]).sum())]
        return s
    rows,y = sets[7]
    for k in METHODS:
        s = record(k,build(k,x[rows],y,p,old),y)
        if k=="H":
            ref = s
        if k in ("reverse","spectral"):
            equiv[k] = float(abs(s-ref).max())
            need(equiv[k]<1e-8 and stamps[k]==stamps["H"],"protected scores")
    for j,(rows,y) in sets.items():
        k = "mask"+str(j)
        model = build("H",x[rows],y,p,old)
        s = record(k,model,y)
        need(drift[k][0]<1e-8 and not drift[k][1],"preservation")
        if j in (0,7):
            key = "H" if j else "P"
            need(stamps[k]==stamps[key] and stamps[k+"+"]==stamps[key+"+"],"endpoint")
    return dict(stamps=stamps,drift=drift,equiv=equiv,
                sizes=[len(sets[j][0]) for j in range(8)]),decisions


if __name__=="__main__":
    print(code(make(sys.argv[1])[0]))
