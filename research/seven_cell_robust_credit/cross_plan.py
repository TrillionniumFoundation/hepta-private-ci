"""Paired finite-horizon impulse planning under delayed noisy observations.

The runtime sees only each row's public stream and a common tick. It does not
receive classifier metadata, a random stream, task handles or scoring code.
"""
import numpy as np


HORIZON = 64
CHARGE = .05 * .1 / .9
STEPS = 12
A = np.array([[.9985,.093,.01],[-.015,.93,.1],[0.,0.,1.]])
B = np.array([.01,.1,0.])
DELTA = np.arange(9)


def matrices():
    transition, response = [], []
    m = np.eye(3)
    for _ in range(HORIZON):
        response.append(float(m[0] @ B))
        m = m @ A
        transition.append(m[0].copy())
    g = np.zeros((HORIZON,HORIZON))
    for j in range(HORIZON):
        g[j:,j] = response[:HORIZON-j]
    return np.array(transition), g


P, G = matrices()


def top_nine(values):
    k = values.shape[-1]
    if k < 9:
        values = np.pad(values, ((0,0),(0,0),(0,9-k)))
    order = np.argsort(-values, axis=-1, kind="stable")[:,:,:9]
    return order, np.take_along_axis(values, order, axis=2)


def shared_mass(profit, budget):
    # With b=m+f units, moving the first f units of prefix slot i
    # displaces suffix slot m-i. The remaining part displaces m-i-1.
    m = np.floor(budget).astype(int)
    f = (budget-m)[:,None]
    suffix = profit[:,1] + profit[:,2]
    j = m[:,None]-DELTA
    high = np.take_along_axis(suffix, np.clip(j,0,8), axis=1)
    low = np.take_along_axis(suffix, np.clip(j-1,0,8), axis=1)
    early = (j >= 0) & (profit[:,0] > high)
    late = (j > 0) & (profit[:,0] > low)
    return np.minimum(budget, (early*f + late*(1-f)).sum(axis=1))


def vertex(gradient, common, budget):
    n, _, k = gradient.shape
    combined = gradient.sum(axis=1,keepdims=True)
    margin = np.concatenate((np.where(common,abs(combined)-2*CHARGE,0),
                             np.where(common,0,abs(gradient)-CHARGE)),axis=1)
    order, profit = top_nine(np.maximum(0,margin))
    h = shared_mass(profit, budget)
    masses = np.stack((h,budget-h,budget-h),axis=1)
    used = np.clip(masses[:,:,None]-DELTA,0,1)*(profit > 0)
    selected = np.zeros((n,3,max(k,9)))
    np.put_along_axis(selected,order,used,axis=2)
    return -(selected[:,:1,:k]*np.sign(combined) +
             selected[:,1:,:k]*np.sign(gradient))


def plan(state, targets, prefix, remaining, iterations=STEPS):
    n, _, k = targets.shape
    response = G[:k,:k]
    nominal = (state @ P[:k].T)[:,None,:]
    common = np.arange(k)[None,None,:] < prefix[:,None,None]
    controls = np.zeros_like(targets)
    units = np.clip(9*remaining,0,9)
    for _ in range(iterations):
        x = nominal + controls @ response.T
        error = x-targets
        safety = x-np.clip(x,-1,1)
        gradient = (error+.2*safety) @ response * (2/HORIZON)
        chosen = vertex(gradient,common,units)
        change = chosen-controls
        gap = ((-gradient)*change + CHARGE*(abs(controls)-abs(chosen))).sum(axis=(1,2))
        curvature = (1.2/HORIZON)*np.square(change @ response.T).sum(axis=(1,2))
        amount = np.clip(gap/np.maximum(2*curvature,1e-30),0,1)
        controls += amount[:,None,None]*change
    if not (np.all(np.isfinite(controls)) and np.all(abs(controls)<=1+1e-12)
            and np.all(np.sum(abs(controls),axis=2) <= units[:,None]+1e-10)
            and np.all(np.where(common[:,0], controls[:,0] == controls[:,1], True))):
        raise ArithmeticError("invalid shared plan")
    return controls[:,0,0].copy()

def outlook(t, first, second, current, rule):
    """Use the public target grammar, with no access to the task generator."""
    k = HORIZON-t
    j = np.arange(t,HORIZON)
    result = np.broadcast_to(current[:,None,None],(len(first),2,k)).copy()
    prefix = np.full(len(first),k,dtype=int)
    # Two nonzero-start paths share their entire first half.
    high = first != 0
    if t < 32:
        prefix[high] = 32-t
        result[high,1] = current[high,None]*np.where(j < 32,1.,-1.)
    if t > 0:
        ramp = (~high) & (second != 0)
        if t < 32:
            factor = np.where(j < 32,j,j-63)/t
        else:
            factor = (63-j)/max(63-t,1)
        result[ramp] = current[ramp,None,None]*factor
        step = (~high) & (~ramp)
        if t < 16:
            prefix[step] = 16-t
            pattern = np.where(j < 16,0.,np.where(j < 32,1.,np.where(j < 48,-1.,0.)))
            result[step,0] = .45*pattern
            result[step,1] = -.45*pattern
        elif t < 32:
            result[step] = current[step,None,None]*np.where(j < 32,1.,np.where(j < 48,-1.,0.))
        else:
            result[step] = current[step,None,None]*(j < 48)
    # At t=0 for a zero start neither the sign nor the path is visible.
    # Use the common zero mean for that single update.
    if rule == "hold":
        result[:] = current[:,None,None]
    elif rule == "mean":
        result[:] = result.mean(axis=1,keepdims=True)
    elif rule != "split":
        raise ValueError("unknown rule")
    return result,prefix


class Observer:
    """Linear MMSE approximation with three delayed coordinates and a constant bias."""
    def __init__(self, u0):
        self.u0 = u0.copy()
        self.x = np.zeros((len(u0),6))
        self.cov = np.broadcast_to(np.diag([.25**2/3,.08**2/3,.03**2/3,0.,0.,0.]),
                                   (len(u0),6,6)).copy()
        self.a = np.zeros((6,6))
        self.a[:3,:3] = A
        self.a[3,0] = self.a[4,3] = self.a[5,4] = 1
        self.b = np.r_[B,0.,0.,0.]

    def read(self, signal, uncertainty):
        age = np.rint((uncertainty-self.u0)/.06).astype(int)
        if not np.all((0 <= age) & (age <= 3)):
            raise ValueError("invalid sensor age")
        i = np.arange(len(signal))
        j = np.where(age == 0,0,age+2)
        cross = self.cov[i,j,:]
        gain = cross/(self.cov[i,j,j]+(.12*self.u0)**2)[:,None]
        self.x += gain*(signal-self.x[i,j])[:,None]
        self.cov -= gain[:,:,None]*cross[:,None,:]
        self.cov = .5*(self.cov+self.cov.swapaxes(1,2))
        return self.x[:,:3]

    def advance(self, tick, applied):
        # Burst marginals, ignoring cross-time correlation and clipping.
        slots = max(0,min(45,tick)-max(18,tick-3)+1)
        variance = .02**2/3 + .2**2 * slots/28
        self.x = self.x @ self.a.T + applied[:,None]*self.b
        self.cov = self.a @ self.cov @ self.a.T + variance*np.outer(self.b,self.b)


class Controller:
    def __init__(self, base, rule):
        self.rule = rule
        self.t = 0
        self.base = base
        self.observer = None

    def propose(self, public):
        t = self.t
        if not (t < HORIZON and public.ndim == 2 and public.shape[1] == 4):
            raise ValueError("wrong stream")
        features = np.stack([self.base.field("CTRL",tuple(row)) for row in public])
        signal, _, uncertainty, budget = public.T
        target = features[:,3]+signal
        if not np.allclose(target,public[:,1],atol=1e-12,rtol=0):
            raise ValueError("unexpected innovation channel")
        if t == 0:
            self.observer = Observer(uncertainty)
            self.first = target.copy()
            self.second = target.copy()
        elif t == 1:
            self.second = target.copy()
        forecast = self.observer.read(signal, uncertainty)
        paths, prefix = outlook(t,self.first,self.second,target,self.rule)
        command = plan(forecast,paths,prefix,budget)
        self.observer.advance(t,np.clip(command,-9*budget,9*budget))
        self.t += 1
        features[:,0] = command
        return command, features
