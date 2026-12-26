"""Exact contrast design for a final down-projection, keeping the preceding features fixed."""
from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np

from open_decoder import require

RIDGE = 4.


def rms(r,eps):
    return np.sqrt(np.mean(r*r,axis=1,keepdims=True)+eps)


def clean(x):
    v = np.asarray(x,dtype=np.float64)
    require(v.ndim==2 and np.isfinite(v).all(),"finite matrix")
    return v


@dataclass(frozen=True)
class Plane:
    c:np.ndarray
    right:np.ndarray
    scale:float
    eps:float
    width:int

    @classmethod
    def from_initial(cls,letters,norm,eps,h,r):
        b,n = clean(letters),np.asarray(norm,np.float64)
        a,z = clean(h),clean(r)
        require(b.shape==(5,z.shape[1]) and n.shape==(b.shape[1],) and np.isfinite(n).all()
                and len(a)==len(z)>0 and eps>0,"shape")
        c = (b[:-1]-b[-1])*n
        right = np.linalg.solve(c@c.T,c).T
        require(np.max(np.abs(c@right-np.eye(4)))<1e-9,"contrast rank")
        scale = float(np.sqrt(np.mean(np.sum((a/rms(z,eps))**2,axis=1)))/4)
        require(np.isfinite(scale) and scale>0,"activation scale")
        return cls(c,right,scale,eps,a.shape[1])

    def project(self,h,r):
        a,z = clean(h),clean(r)
        require(len(a)==len(z) and a.shape[1]==self.width and z.shape[1]==self.c.shape[1],"features")
        den = rms(z,self.eps)
        return a/(den*self.scale),(z/den)@self.c.T,(z/den)@self.right

    def delta(self,t):
        t = clean(t)
        require(t.shape==(self.width,4),"basis")
        return (self.right@t.T)/self.scale

    def normalized(self,y,inner,shift):
        # inner = (r/s) R. Reduce the denominator exactly without a d-wide residual each step.
        cross = shift@(self.right.T@self.right)
        ratio2 = 1+(shift*(2*inner+cross)).sum(axis=1,keepdims=True)/self.c.shape[1]
        require(np.isfinite(ratio2).all() and np.all(ratio2>0),"normalization")
        den = np.sqrt(ratio2)
        log = (y+shift)/den
        return log,den,inner+cross


def contrasts(action):
    a = np.asarray(action)
    require(a.ndim==1 and np.issubdtype(a.dtype,np.integer) and np.all((0<=a)&(a<=4)),"action")
    v = np.eye(5)[a]
    return 4*(v[:,:4]-v[:,4:])


def augment(log):
    return np.column_stack((log,np.zeros(len(log))))


def probabilities(scores):
    w = np.exp(scores-scores.max(axis=1,keepdims=True))
    return w/w.sum(axis=1,keepdims=True)


def batch(x,desired):
    n = len(x)
    return x.T@np.linalg.solve(x@x.T+RIDGE*np.eye(n),desired)


def sequential(x,desired,verify=False):
    n,d = x.shape
    mat = np.zeros((n,n))
    t = np.zeros((d,4))
    peak = 0.
    for i,u in enumerate(x):
        k = x[:i]@u
        p = mat[:i,:i]@k
        vec = u-x[:i].T@p
        gap = RIDGE+u@vec
        require(gap>=RIDGE-1e-7,"positive pivot")
        t += np.outer(vec,(desired[i]-u@t)/gap)
        mat[:i,:i] += np.outer(p,p)/gap
        mat[:i,i] = mat[i,:i] = -p/gap
        mat[i,i] = 1/gap
        if verify:
            alt = batch(x[:i+1],desired[:i+1])
            peak = max(peak,float(np.max(np.abs(alt-t))))
    return t,peak


def gradient(x,desired):
    t = np.zeros((x.shape[1],4))
    if len(x):
        step = 1./(RIDGE+np.linalg.eigvalsh(x@x.T)[-1])
        for _ in range(80):
            t -= step*(x.T@(x@t-desired)+RIDGE*t)
    return t


def loss_grad(plane,x,y,inner,action,t):
    logits,den,projected = plane.normalized(y,inner,x@t)
    full = augment(logits)
    p = probabilities(full)
    loss = float(-np.log(p[np.arange(len(x)),action]).mean()+.001*np.sum(t*t))
    p[np.arange(len(x)),action] -= 1
    g = p[:,:4]/len(x)
    shift_gradient = g/den-projected*((g*logits).sum(axis=1,keepdims=True)/
                                     (plane.c.shape[1]*den*den))
    return loss,x.T@shift_gradient+.002*t


def entropy(plane,x,y,inner,action):
    t = np.zeros((x.shape[1],4))
    m = np.zeros_like(t)
    v = np.zeros_like(t)
    if len(x):
        for step in range(1,81):
            _,g = loss_grad(plane,x,y,inner,action,t)
            m = .9*m+.1*g
            v = .999*v+.001*g*g
            t -= .01*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
    return t


def guard(x,anchor):
    z = clean(anchor)
    require(z.shape[1]==x.shape[1] and len(z)>0,"anchor")
    _,s,vt = np.linalg.svd(z,full_matrices=False)
    q = vt[s>s[0]*1e-12]
    require(len(q)>0,"subspace")
    return x-(x@q.T)@q


def train_metrics(plane,x,y,inner,action,t):
    residual = contrasts(action)-y
    shift = x@t
    logits,den,_ = plane.normalized(y,inner,shift)
    official = augment(logits)
    raw = augment(y+shift)
    require(np.array_equal(official.argmax(axis=1),raw.argmax(axis=1)),"argmax invariance")
    objective = float(np.sum((shift-residual)**2)+RIDGE*np.sum(t**2))
    return dict(rows=len(x),correct=int((official.argmax(axis=1)==action).sum()),quadratic=objective,
                probability_gap=float(np.max(np.abs(probabilities(raw)-probabilities(official)),initial=0)),
                denominator_gap=float(np.max(np.abs(den-1),initial=0)),
                norm=float(np.linalg.norm(t)),cross_entropy=loss_grad(plane,x,y,inner,action,t)[0]
                if len(x) else None)


def solve(plane,h,r,action,anchor,full,clock=True):
    x,y,inner = plane.project(h,r)
    a = np.asarray(action,dtype=np.int64)
    desired = contrasts(a)-y
    require(a.shape==(len(x),),"label count")
    jobs = dict(direct=lambda:batch(x,desired),stream=lambda:sequential(x,desired)[0])
    if full:
        jobs.update(guarded=lambda:batch(guard(x,anchor),desired),
                    quadratic=lambda:gradient(x,desired),entropy=lambda:entropy(plane,x,y,inner,a))
    values = {k:job() for k,job in jobs.items()}
    times = {k:[] for k in jobs}
    keys = list(jobs)
    if clock:
        for i in range(5):
            j = i%len(keys)
            for k in keys[j:]+keys[:j]:
                start = perf_counter_ns()
                current = jobs[k]()
                elapsed = perf_counter_ns()-start
                require(np.array_equal(current,values[k]),"stable fit")
                times[k].append(elapsed)
    _,peak = sequential(x,desired,True)
    require(peak<1e-7 and np.max(np.abs(values["direct"]-values["stream"]))<1e-7,"prefix")
    metrics = {k:train_metrics(plane,x,y,inner,a,t) for k,t in values.items()}
    require(all(v["quadratic"]>=metrics["direct"]["quadratic"]-1e-7 for v in metrics.values()),
            "minimum")
    if full:
        require(np.max(np.abs(anchor@values["guarded"]))<1e-7,"protected")
    del values["stream"]
    return values,dict(training=metrics,ns={k:sorted(v)[2] for k,v in times.items() if v},
                       prefix_error=peak)
