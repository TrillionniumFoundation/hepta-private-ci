"""Small subset couplings for a stochastic *extension* of frozen G4 drives.

No stochastic weights or sampling in the actual G4 forward model. A deployable
one-step selector uses online(h, remaining) then theta_rates(table, a, theta, v).
Bits are little-endian, column zero denotes no physical jump and remains zero.
"""
from functools import lru_cache
from itertools import combinations, product
import math
import numpy as np
from scipy.linalg import expm

if __package__:
    from . import multi_coupling as mc
else:
    import multi_coupling as mc

DT = .525
K = .75
CELLS = 8
WIDTH = DT / CELLS


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def roles(n):
    return np.array([[1.] + [-1./(n-1)]*(n-1), [1./n]*n])


@lru_cache(None)
def geometry(n):
    check(n in (3,4), "only n=3,4 in frozen protocol")
    ns = 1 << n
    bits = ((np.arange(ns)[:,None] >> np.arange(n)) & 1).astype(float)
    masks = np.array(list(combinations(range(1,ns),n)), int)
    cols = bits[masks].transpose(0,2,1)
    invertible = np.abs(np.linalg.det(cols)) > .5  # integer determinants
    inv = np.linalg.inv(cols[invertible])
    masks = masks[invertible]
    deltas = (1-2*bits)[:,None,:]*bits[None,:,:]
    return bits, masks, inv, deltas, np.bitwise_xor.outer(np.arange(ns),np.arange(ns))


def hazards(h):
    bits = geometry(len(h))[0]
    return .5 + bits*(np.asarray(h)-.5)


def rate_error(table, h):
    table = np.asarray(table)
    check(np.isfinite(table).all() and table.min() >= 0 and np.max(table[...,0]) == 0,
          "invalid event intensities")
    check(table.shape[-2:] == (1<<len(h),)*2, "state and mask axes")
    return float(np.max(abs(table @ geometry(len(h))[0] - hazards(h))))


class Basis:
    def __init__(self, h):
        self.h = np.asarray(h)
        n = len(h)
        ns = 1 << n
        bits, masks, inv, self.delta, self.dest = geometry(n)
        self.W = roles(n)
        self.active = np.arange(ns)
        self.c = K*self.h/4.
        self.nu = .5 + self.h
        rows = []
        for q in hazards(h):
            # A lower-dimensional vertex has a zero-padded n-column basis,
            # because singleton columns span the whole marginal space.
            rates = inv @ q
            keep = rates.min(axis=1) >= -5e-14
            support = masks[keep]
            values = np.maximum(rates[keep],0.)
            dense = np.zeros((len(values),ns))
            dense[np.arange(len(values))[:,None],support] = values
            check(len(dense) > 0 and np.max(abs(dense@bits-q)) < 1.e-12, "basis residue")
            rows.append(np.unique(dense,axis=0))
        max_len = max(map(len,rows))
        self.actions = np.stack([r[np.arange(max_len)%len(r)] for r in rows])

    def scores(self, x):
        r, v = x[:len(self.h)], x[len(self.h):]
        jumps = (self.delta*r) @ self.W.T
        cost = (jumps*jumps).sum(axis=-1)
        return cost, cost + v[self.dest]-v[:,None]

    def rhs(self,s,x):
        drift = self.c*math.exp(-K*s) - self.nu*x[:len(self.h)]
        val = (self.actions @ self.scores(x)[1][:,:,None]).min(axis=1)
        return np.concatenate((drift, val[:,0]))

    def select(self, x):
        return tuple(self.actions[self.active,(self.actions @ costs[:,:,None])[:,:,0].argmin(axis=1)]
                     for costs in self.scores(x))

    def advance(self,s,x):
        step = WIDTH/2
        k1 = self.rhs(s,x)
        k2 = self.rhs(s+step/2,x+step*k1/2)
        k3 = self.rhs(s+step/2,x+step*k2/2)
        k4 = self.rhs(s+step,x+step*k3)
        return x + (step/6)*(k1+2*k2+2*k3+k4)

    def segment(self, x, later):
        greedy, feedback = [], []
        for j in range(CELLS):
            s = later*DT + j*WIDTH
            mid = self.advance(s,x)
            u,v = self.select(mid)
            greedy.append(u)
            feedback.append(v)
            x = self.advance(s+WIDTH/2,mid)
        return x,np.stack(greedy[::-1]),np.stack(feedback[::-1])


@lru_cache(maxsize=64)
def basis(h):
    return Basis(h)


@lru_cache(maxsize=128)
def _current(h, remaining):
    check(1 <= remaining <= 8, "invalid remaining horizon")
    x = (np.zeros(len(h) + (1<<len(h))) if remaining == 1
         else _current(h, remaining-1)[0])
    data = basis(h).segment(x, remaining-1)
    for a in data:
        a.flags.writeable = False
    return data


def online(h, remaining):
    """One stimulus only, known remaining step count including the current one."""
    h = tuple(map(float,h))
    check(all(0 <= x <= 1 for x in h) and type(remaining) is int, "invalid forecast")
    return _current(h,remaining)[2]


def online_sequence(seq):
    return [online(h,len(seq)-i) for i,h in enumerate(seq)]


def theta_rates(table, state, theta, speed):
    """Read a local θ-clock rate vector. Restart local θ at each stimulus.

    For a current speed v>0 the uniformization clock has rate n/v. Any change
    in physical speed can also be handled by passing v times elapsed physical
    time as theta. The original schedule uses one constant speed per stimulus.
    """
    check(np.isfinite(speed) and speed > 0, "positive external speed required")
    state, theta = np.asarray(state), np.asarray(theta)
    check(np.issubdtype(state.dtype,np.integer) and np.all((state >= 0) & (state < table.shape[1])),
          "invalid mask")
    check(np.all((theta >= 0) & (theta < DT*speed)), "θ outside this stimulus")
    boundaries = np.arange(1,CELLS)*WIDTH*speed
    return table[np.searchsorted(boundaries, theta, side="right"),state]/speed


def offline(sequence):
    """Full future drives are known only to this comparison."""
    n = len(sequence[0])
    x = np.zeros(n+(1<<n))
    tables = []
    for later, h in enumerate(reversed(sequence)):
        x, _, feedback = basis(tuple(h)).segment(x,later)
        tables.append(feedback)
    return tables[::-1]


def fixed_names(n):
    names = ["independent"]
    for signs in product("+-",repeat=n-1):
        for kind in ("aligned", "cancel"):
            names.append(kind+"_+"+"".join(signs))
    return names


@lru_cache(maxsize=1024)
def fixed_table(name,h):
    n = len(h)
    matrix = np.zeros((1<<n,1<<n))
    for a,q in enumerate(hazards(h)):
        if name == "independent":
            action = mc.independent(q)
        else:
            rule, labels = name.split("_")
            z = tuple(1 if s=="+" else -1 for s in labels)
            action = {"aligned":mc.aligned,"cancel":mc.cancel}[rule](a,q,z)
        for mask, rate in action:
            matrix[a,mask] += float(rate)
    return np.broadcast_to(matrix,(CELLS,)+matrix.shape)


def schedules(seq):
    n = len(seq[0])
    seq = tuple(map(tuple,seq))
    for name in fixed_names(n):
        yield name,[fixed_table(name,h) for h in seq]
    yield "greedy",[_current(h,len(seq)-i)[1] for i,h in enumerate(seq)]
    yield "online",online_sequence(seq)
    yield "future",offline(seq)


def target(d,h):
    return np.asarray(d)[None,:]+geometry(len(h))[0]*np.asarray(h)[None,:]/4


def operator(d,h,row):
    """Forward ODE includes probabilities, joint B moments, unconditional B_i B_j."""
    n = len(h)
    ns = 1 << n
    q = row[np.arange(ns)[:,None],geometry(n)[4]].copy()
    q[np.diag_indices(ns)] = -row.sum(axis=1)
    check(abs(q.sum(axis=1)).max() < 1e-12, "invalid generator")
    drive = K*target(d,h)
    start = ns*(n+1)
    op = np.zeros((start+n*n,)*2)
    op[:ns,:ns] = q.T
    for i in range(n):
        si = slice(ns*(i+1),ns*(i+2))
        op[si,:ns] = np.diag(drive[:,i])
        op[si,si] = q.T-K*np.eye(ns)
        for j in range(n):
            row_idx = start+i*n+j
            sj = slice(ns*(j+1),ns*(j+2))
            op[row_idx,si] += drive[:,j]
            op[row_idx,sj] += drive[:,i]
            op[row_idx,row_idx] = -2*K
    return op


def initial(n):
    ns = 1 << n
    return np.r_[np.full(ns,1/ns),np.full(ns*n,.5/ns),np.full(n*n,.25)]


def moments(ds,hs,tables,speeds=None,wrong=False):
    n = len(hs[0])
    x = initial(n)
    for j,(d,h,table) in enumerate(zip(ds,hs,tables,strict=True)):
        speed = 1. if speeds is None else float(speeds[j])
        left = 0
        while left < CELLS:
            end = left+1
            while end < CELLS and np.array_equal(table[left],table[end]):
                end += 1
            op = operator(d,h,table[left])/(1. if wrong else speed)
            x = expm(op*(speed*WIDTH*(end-left))) @ x
            left = end
    return x


def read(x,n):
    ns = 1 << n
    mean = x[ns:ns*(n+1)].reshape(n,ns).sum(axis=1)
    cov = x[-n*n:].reshape(n,n) - np.outer(mean,mean)
    check(min(x[:ns]) > -1.e-12 and abs(sum(x[:ns])-1) < 1.e-11, "state simplex")
    check(np.linalg.eigvalsh(cov)[0] > -1.e-12, "invalid covariance")
    return mean,cov


def simulate(ds,hs,tables,speeds,count,seed):
    """External uniformized paths with real-time table selection at every event."""
    n = len(hs[0])
    rng = np.random.default_rng(seed)
    states = rng.integers(0,1<<n,size=count)
    b = np.full((count,n),.5)
    ticks = jumps = shared = 0
    for d,h,table,v in zip(ds,hs,tables,speeds,strict=True):
        z = target(d,h)
        theta = np.zeros(count)
        idx = np.arange(count)
        while len(idx):
            left = DT*v-theta[idx]
            wait = v*rng.exponential(1./n,len(idx))
            dt = np.minimum(left,wait)
            aim = z[states[idx]]
            b[idx] = aim + (b[idx]-aim)*np.exp(-K*dt[:,None]/v)
            theta[idx] += dt
            idx = idx[wait<left]
            if not len(idx):
                break
            rates = theta_rates(table,states[idx],theta[idx],v)
            mass = rates/(n/v)
            mass[:,0] = 1.-mass.sum(axis=1)
            check(mass.min() >= 0, "dominating clock")
            cdf = mass.cumsum(axis=1)
            cdf[:,-1] = 1.
            mask = (rng.random(len(idx))[:,None] >= cdf).sum(axis=1)
            states[idx] ^= mask
            ticks += len(idx)
            jumps += int(np.count_nonzero(mask))
            shared += int(np.count_nonzero(mask & (mask-1)))
    return states,b,dict(proposals=ticks,flips=jumps,simultaneous=shared)
