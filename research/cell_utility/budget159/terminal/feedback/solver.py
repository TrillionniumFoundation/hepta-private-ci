"""Synchronous edits around one frozen logit. The simulator is not imported here."""
import numpy as np

RIDGE = 4.
STEPS = (1,16,128)


def check(ok, why="invalid terminal learner input"):
    if not ok:
        raise ValueError(why)


def probability(z):
    return .5 + .5*np.tanh(.5*z)


def validate(part):
    x,z,y = part
    check(x.ndim==2 and min(x.shape)>0 and z.shape==y.shape==(len(x),))
    check(np.isfinite(x).all() and np.isfinite(z).all() and np.all((y==0)|(y==1)))


def statistics(part):
    validate(part)
    x,z,y = part
    p = probability(z)
    h = x.T@((p*(1-p))[:,None]*x)
    return np.r_[h[np.triu_indices(x.shape[1])],x.T@(y-p)]


def combine(frames):
    check(len(frames)>0 and all(np.isfinite(f).all() and f.shape==frames[0].shape for f in frames))
    return np.sum(frames,axis=0)


def solve(frame,d):
    check(type(d) is int and d>0 and frame.shape==(d*(d+3)//2,) and np.isfinite(frame).all())
    h = np.zeros((d,d))
    i,j = np.triu_indices(d)
    h[i,j] = h[j,i] = frame[:-d]
    return np.linalg.solve(h+RIDGE*np.eye(d),frame[-d:])


def direct(parts):
    frames = [statistics(p) for p in parts]
    return solve(combine(frames),parts[0][0].shape[1]),frames


def update(parts,previous):
    check(len(parts)==len(previous))
    frames = [s+statistics(p) for s,p in zip(previous,parts,strict=True)]
    return solve(combine(frames),parts[0][0].shape[1]),frames


def grad(x,z,y,w):
    return x.T@(probability(z+x@w)-y)+RIDGE*w


def loss(x,z,y,w):
    t = z+x@w
    return float(np.logaddexp(0,(1-2*y)*t).sum()+RIDGE*(w@w)/2)


def bounds(part,w):
    g = grad(*part,w)
    val = loss(*part,w)
    return dict(value=val,gap_upper=float(g@g/(2*RIDGE)))


def reference(part):
    x,z,y = part
    w = np.zeros(x.shape[1])
    for i in range(32):
        g = grad(x,z,y,w)
        if g@g < 1.e-14:
            break
        p = probability(z+x@w)
        h = x.T@((p*(1-p))[:,None]*x)+RIDGE*np.eye(len(w))
        delta = np.linalg.solve(h,g)
        alpha = 1.
        while loss(*part,w-alpha*delta)>loss(*part,w)-1.e-4*alpha*(g@delta)+1.e-10:
            alpha *= .5
            check(alpha>1.e-10,"line search")
        w -= alpha*delta
    check(bounds(part,w)["gap_upper"]<1.e-9,"Newton residual")
    return w


def backward(part):
    """Centralized full-batch reverse derivative through the additive logit."""
    validate(part)
    x,z,y = part
    lip = RIDGE + .25*np.linalg.eigvalsh(x.T@x)[-1]
    beta = (np.sqrt(lip)-np.sqrt(RIDGE))/(np.sqrt(lip)+np.sqrt(RIDGE))
    current = look = np.zeros(x.shape[1])
    for i in range(1,STEPS[-1]+1):
        nxt = look-grad(x,z,y,look)/lip
        look = nxt+beta*(nxt-current)
        current = nxt
        if i in STEPS:
            yield i,nxt,lip


def stack(parts):
    return tuple(np.concatenate(items) for items in zip(*parts,strict=True))


def audit(parts,frames,w):
    x,z,y = stack(parts)
    validate((x,z,y))
    d = x.shape[1]
    prob = 1/(1+np.exp(-z))
    a = x*np.sqrt(prob*(1-prob))[:,None]
    ref = np.linalg.solve(a.T@a+RIDGE*np.eye(d),x.T@(y-prob))
    err = float(np.max(np.abs(ref-w)))
    check(err<1.e-9,"direct mismatch")
    total = combine(frames)
    worst = 0.
    for i,v in enumerate(frames):
        fresh,_ = direct(parts[:i]+parts[i+1:])
        worst = max(worst,float(np.max(np.abs(fresh-solve(total-v,d)))))
    check(worst<1.e-9,"withdrawal mismatch")
    return dict(removed=len(frames),max_removed=worst,alternative=err)


def choose(old,z,x,w):
    check(old in (4,5))
    t = float(z+x@w)
    check(np.isfinite(t))
    return 5 if t>0 else 4 if t<0 else old
