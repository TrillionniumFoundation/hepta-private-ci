"""Input stress, moment-based restoration and quantized transport of B only."""
from models import arc, np, DOMAINS
from scipy.special import log_softmax

# Each row specifies erased consecutive frames, maximum jitter in frames, iid noise SD.
CASES = dict(drop1=(1,0.,0.),drop2=(2,0.,0.),
             jitter25=(0,.25,0.),jitter50=(0,.50,0.),
             noise25=(0,0.,.25),noise65=(0,0.,.65),
             joint=(1,.45,.45))
DRAWS = 6
BITS = (1,2,3,4,8)


def wire(x,p,mode):
    """Inference-only recurrence. Keep the training coefficients, omit derivative tapes."""
    n,t,_ = x.shape
    h = len(p["b"])
    y = np.full((n,h),.32)
    a = np.zeros_like(y)
    m = np.zeros_like(y)
    trajectory = np.empty((n,t,h))
    pre = x@p["win"]+p["b"]
    for j in range(t):
        v = np.tanh(pre[:,j] + m@p["w"])
        if mode=="arc":
            z = np.maximum(y,0.)
            if not np.all(z<=5.):
                raise FloatingPointError("lookup outside support")
            lo,hi,r = np.moveaxis(arc.table(z),-1,0)
            equity = arc.mix(lo,hi,m)
            c = equity/(arc.B0+arc.DB*m+equity)
        elif mode=="tangent":
            c = arc.C0+arc.CX*(y-.32)+arc.CM*m
            r = arc.P0+arc.PX*(y-.32)
        elif mode=="leak":
            c,r = arc.C0,arc.P0
        else:
            raise ValueError(mode)
        regen = .65*(r-arc.P0)
        y = y+.38*(-(y-.32)-.8*(c-arc.C0)-regen+a+.45*v)
        a += .152*(regen-a)
        m = .35*m+.65*np.tanh(4*(y-.32))
        trajectory[:,j] = m
    return trajectory


def channels(x,p,mode,domain):
    lower = {k:p[domain+"_"+k] for k in ("win","b","w")}
    m = wire(x,lower,mode)
    return arc.B0+arc.DB*m


def upper(barrier,p,mode):
    decoded = (barrier-arc.B0)/arc.DB
    if not (np.max(abs(decoded))<=1+1e-12):
        raise ValueError("physical barrier outside contract")
    w = wire(decoded,p,mode)
    z = (arc.B0+arc.DB*w-arc.B0)/arc.DB
    return np.concatenate((z.mean(1),z[:,-1]),1) @ p["out"]+p["bias"]


def corruption(x,case,domain,repeat,panel=2):
    """Common draws across methods, modes, and seeds. Endpoints are time anchors."""
    n,t,d = x.shape
    rng = np.random.default_rng([4815,DOMAINS.index(domain),panel,repeat])
    u = rng.uniform(-1.,1.,size=(n,t,1))
    u[:,[0,-1],:] = 0.
    noise = rng.normal(size=x.shape)
    lost,r,sigma = CASES[case]
    shifted = (x + r*np.maximum(u,0)*(np.roll(x,-1,axis=1)-x)
                 + r*np.maximum(-u,0)*(np.roll(x,1,axis=1)-x) + sigma*noise)
    starts = rng.integers(0,t-lost+1,size=n) if lost else np.zeros(n,dtype=int)
    for j in range(lost):
        shifted[np.arange(n),starts+j] = 0.
    return shifted,starts


class Sensor:
    """Optimal affine recovery for fitted sensor moments, with known erasure positions."""
    def __init__(self,train):
        _,self.t,self.d = train.shape
        x = train.reshape(len(train),-1)
        self.mu = x.mean(0)
        c = np.cov(x,rowvar=False,ddof=0)
        self.c = .99*c+.01*(c.trace()/len(c))*np.eye(len(c))
        self.cache = {}

    def law(self,r,sigma):
        t,d = self.t,self.d
        eye = np.eye(t*d)
        mean_shift = eye.copy()
        v = sigma**2*eye
        second = self.c + np.outer(self.mu,self.mu)
        for j in range(1,t-1):
            sl = slice(j*d,(j+1)*d)
            plus = eye[(j+1)*d:(j+2)*d] - eye[sl]
            minus = eye[(j-1)*d:j*d] - eye[sl]
            bias = r*(plus+minus)/4
            mean_shift[sl] += bias
            v[sl,sl] += (r*r/6)*(plus@second@plus.T+minus@second@minus.T)-bias@second@bias.T
        cov_xy = self.c @ mean_shift.T
        return mean_shift@self.mu, cov_xy, mean_shift@cov_xy + v

    def fit(self,profile):
        lost,r,sigma = profile
        mu,cxy,cyy = self.law(r,sigma)
        maps = {}
        for start in (range(self.t-lost+1) if lost else [0]):
            slots = np.arange(self.t*self.d)
            obs = slots[(slots//self.d<start)|(slots//self.d>=start+lost)]
            w = np.linalg.solve(cyy[np.ix_(obs,obs)],cxy[:,obs].T)
            maps[start] = (obs, w, self.mu-mu[obs]@w)
        return maps

    def restore(self,x,starts,profile):
        if profile not in self.cache:
            self.cache[profile] = self.fit(profile)
        out = np.empty_like(x).reshape(len(x),-1)
        raw = x.reshape(len(x),-1)
        for i,(idx,w,b) in self.cache[profile].items():
            mask = starts==i
            out[mask] = raw[mask][:,idx] @ w + b
        return out.reshape(x.shape)


def fill_linear(x,starts,lost):
    """Offline interpolation with endpoint hold if the gap touches an edge."""
    z=x.copy()
    for i in range(x.shape[1]-lost+1):
        mask = starts==i
        left = i-1 if i else lost
        right = i+lost if i+lost<x.shape[1] else left
        for j in range(lost):
            f=(j+1)/(lost+1)
            z[mask,i+j]=(1.-f)*x[mask,left]+f*x[mask,right]
    return z


def levels(bits,endpoint=False):
    k = 2**bits
    return np.linspace(-1.,1.,k) if endpoint else (2*np.arange(k)+1)/k-1.


def lloyd(train_barriers,bits):
    """Fit one scalar codebook shared across both tasks, weighting tasks equally."""
    xs = [(b.ravel()-arc.B0)/arc.DB for b in train_barriers]
    q = levels(bits)
    for _ in range(12):
        num,den = np.zeros_like(q),np.zeros_like(q)
        cuts = (q[1:]+q[:-1])*.5
        for x in xs:
            cell = np.searchsorted(cuts,x,side="right")
            num += np.bincount(cell,weights=x,minlength=len(q))/len(x)
            den += np.bincount(cell,minlength=len(q))/len(x)
        q = np.divide(num,den,out=q.copy(),where=den>0)
    return q


def codec(barrier, q, feedback=0., codes=False):
    """Encoder state resets per sample. The decoder receives only a scalar index."""
    z = (barrier-arc.B0)/arc.DB
    cuts = (q[1:]+q[:-1])*.5
    if not (np.all(np.diff(q)>0) and np.max(abs(q))<=1.):
        raise ValueError("invalid codebook")
    if feedback:
        residual = np.zeros_like(z[:,0])
        idx = np.empty(z.shape,dtype=np.uint8)
        for j in range(z.shape[1]):
            target = z[:,j]+feedback*residual
            idx[:,j] = np.searchsorted(cuts,target,side="right")
            residual = target-q[idx[:,j]]
    else:
        idx = np.searchsorted(cuts,z,side="right").astype(np.uint8)
    return idx if codes else arc.B0+arc.DB*q[idx]


def candidates(training,bits):
    base = levels(bits)
    adapted = lloyd(training,bits)
    # Keep candidates in range and preserve strict ordering.
    for name,centers in [("mid",base),("lloyd",adapted)]:
        for gain in (1.,.75,1.25):
            q = np.clip(gain*centers,-1.,1.)
            if np.any(np.diff(q)<=0):
                continue
            for alpha in (0.,.6,1.):
                yield f"{name}/{gain:g}/{alpha:g}",q,alpha


def calibrate(p,mode,sets,bits):
    training = [channels(sets[k][0][0],p,mode,k) for k in DOMAINS]
    teacher = [log_softmax(upper(b,p,mode),axis=1) for b in training]
    rows = {}
    for name,q,alpha in candidates(training,bits):
        errors = []
        for b,logp in zip(training,teacher):
            pred = log_softmax(upper(codec(b,q,alpha),p,mode),axis=1)
            errors.append(float(np.mean(np.sum(np.exp(logp)*(logp-pred),axis=1))))
        rows[name] = (float(np.mean(errors)),q,alpha)
    best = min(rows,key=lambda key:rows[key][0])
    val,q,alpha = rows[best]
    return (q,alpha), dict(name=best,kl=round(val,8),mid_kl=round(rows["mid/1/0"][0],8),
                      n=len(rows),levels=np.round(q,10).tolist())
