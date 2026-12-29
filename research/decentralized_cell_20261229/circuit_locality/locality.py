"""Finite-phase CTMC reference and graphical-coupling bounds for local Cell circuits."""
from dataclasses import dataclass
import math
import numpy as np
from scipy.linalg import expm
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import expm_multiply
from scipy.special import gammainc
from scipy.optimize import brentq

TOL = 2e-11

@dataclass(frozen=True)
class Network:
    base: np.ndarray
    coefficients: np.ndarray
    recovery: np.ndarray

    def validate(self):
        n = len(self.base)
        if not 1 <= n <= 10 or self.coefficients.shape != (n, n) or self.recovery.shape != (n,):
            raise ValueError("unsupported finite phase shape")
        if not all(np.isfinite(x).all() for x in (self.base, self.coefficients, self.recovery)):
            raise ValueError("nonfinite parameters")
        if np.any(np.diag(self.coefficients) != 0) or np.any(self.recovery <= 0):
            raise ValueError("self dependence or nonpositive recovery")
        lo = self.base + np.minimum(self.coefficients, 0).sum(axis=1)
        hi = self.base + np.maximum(self.coefficients, 0).sum(axis=1)
        if np.any(lo < 0) or np.any(hi > 1):
            raise ValueError("hazard outside [0,1]")
        return n

def checked_eta_time(eta, time):
    if isinstance(eta,(bool,np.bool_)) or isinstance(time,(bool,np.bool_)):
        raise ValueError("boolean eta/time")
    if not math.isfinite(eta) or eta <= 0 or not math.isfinite(time) or time < 0:
        raise ValueError("finite positive eta and finite nonnegative time required")

def checked_indices(indices, target, n):
    u=list(indices)
    if (not u or any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer))
                     or not 0<=i<n for i in u) or len(set(u))!=len(u) or target not in u):
        raise ValueError("unique in-range local indices including target required")
    return u

def neighborhood(net, target, radius):
    n = net.validate()
    if (isinstance(radius,(bool,np.bool_)) or not isinstance(radius,(int,np.integer))
            or not 0 <= target < n or radius < 0):
        raise ValueError("target/radius")
    seen = {target}
    frontier = {target}
    for _ in range(radius):
        nxt = {j for i in frontier for j in range(n) if net.coefficients[i,j] != 0}
        frontier = nxt - seen
        seen |= nxt
    return sorted(seen)

def restrict_zero_boundary(net, indices):
    u = np.asarray(indices, dtype=int)
    return Network(net.base[u].copy(), net.coefficients[np.ix_(u,u)].copy(), net.recovery[u].copy())

def tilted_generator(net, target, eta, power):
    n = net.validate()
    checked_eta_time(eta,0.)
    if not 0 <= target < n or power not in (0,1,2):
        raise ValueError("PGF argument")
    rows, cols, vals = [], [], []
    for phase in range(1 << n):
        bits = np.array([(phase >> i) & 1 for i in range(n)], dtype=float)
        hazards = net.base + net.coefficients @ bits
        leaving = 0.
        for i in range(n):
            if bits[i]:
                rate = float(hazards[i])
                other = phase & ~(1 << i)
                weight = math.exp(-eta * power) if i == target else 1.
            else:
                rate = float(net.recovery[i])
                other = phase | (1 << i)
                weight = 1.
            leaving += rate
            rows.append(other); cols.append(phase); vals.append(rate*weight)
        rows.append(phase); cols.append(phase); vals.append(-leaving)
    return coo_matrix((vals,(rows,cols)),shape=(1<<n,1<<n)).tocsr()

def exact_moments(net, target, eta, time, initial_ready=.4):
    n = net.validate()
    checked_eta_time(eta,time)
    if not math.isfinite(initial_ready) or not 0 <= initial_ready <= 1:
        raise ValueError("time/initial law")
    initial = np.array([initial_ready**s.bit_count() * (1-initial_ready)**(n-s.bit_count()) for s in range(1<<n)])
    tilted=[]
    for power in range(3):
        with np.errstate(over="raise",invalid="raise",divide="raise"):
            scaled=tilted_generator(net,target,eta,power)*time
            if not np.isfinite(scaled.data).all():
                raise FloatingPointError("nonfinite scaled PGF generator")
            value=expm_multiply(scaled,initial)
        if not np.isfinite(value).all():
            raise FloatingPointError("nonfinite PGF propagation")
        tilted.append(value)
    totals = [float(x.sum()) for x in tilted]
    mean = 1-totals[1]
    second = 1-2*totals[1]+totals[2]
    raw_var = second-mean*mean
    if abs(totals[0]-1)>TOL or min(float(x.min()) for x in tilted)<-TOL:
        raise ArithmeticError("phase mass or positivity")
    if not -TOL <= mean <= 1+TOL or not -TOL <= second <= mean+TOL or raw_var < -TOL:
        raise ArithmeticError("moment invariant")
    ready = float(sum(tilted[0][s] for s in range(1<<n) if (s>>target)&1))
    return {"mean":mean,"second":second,"variance":max(0.,raw_var),"raw_variance":raw_var,
            "ready":ready,"phase_states":1<<n,"pgf_mass":totals,
            "variance_roundoff_clamped":raw_var<0}

def coupling_bound(net, indices, target, eta, time):
    n=net.validate(); checked_eta_time(eta,time)
    u=checked_indices(indices,target,n); position=u.index(target)
    outside=[j for j in range(n) if j not in u]
    c=np.abs(net.coefficients); cu=c[np.ix_(u,u)]
    b=c[np.ix_(u,outside)].sum(axis=1) if outside else np.zeros(len(u))
    gamma=net.recovery[u]; m=len(u)
    a=cu-np.diag(gamma)
    augmented=np.zeros((2*m+1,2*m+1))
    augmented[:m,:m]=a; augmented[:m,-1]=b
    augmented[m:2*m,:m]=np.eye(m)
    initial=np.zeros(2*m+1); initial[-1]=1
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        scaled=augmented*time
        if not np.isfinite(scaled).all():
            raise FloatingPointError("nonfinite scaled comparison generator")
        result=expm(scaled)@initial
    if not np.isfinite(result).all():
        raise FloatingPointError("nonfinite comparison propagation")
    d=result[:m]; integrated=result[m:2*m]
    if d.min() < -TOL or integrated.min() < -TOL:
        raise ArithmeticError("comparison positivity")
    hi=net.base+np.maximum(net.coefficients,0).sum(axis=1)
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        event_integral=d[position]+(hi[target]+net.recovery[target])*integrated[position]
        raw_epsilon=-math.expm1(-eta)*max(0.,float(event_integral))
    if not math.isfinite(event_integral) or not math.isfinite(raw_epsilon) or event_integral < -TOL:
        raise FloatingPointError("nonfinite or negative integrated event bound")
    epsilon=min(1.,raw_epsilon)
    return {"epsilon":epsilon,"phase_bound":min(1.,max(0.,float(d[position]))),
            "d":d.tolist(),"integrated_d":integrated.tolist(),"boundary":b.tolist(),
            "unmatched_count_bound":float(event_integral)}

def radius_bound(net, target, radius, eta, time):
    net.validate(); checked_eta_time(eta,time)
    if (isinstance(radius,(bool,np.bool_)) or not isinstance(radius,(int,np.integer))
            or radius<0 or not 0<=target<len(net.base)):
        raise ValueError("target/radius")
    c=float(np.abs(net.coefficients).sum(axis=1).max())
    if c==0:
        return 0.
    x=c*time
    if not math.isfinite(x):raise FloatingPointError("nonfinite radius exponent")
    if x>700:return 1.  # Conservative saturated bound; no exponential evaluated.
    def tail(k):
        return math.exp(x)*float(gammainc(k,x))
    hi=float((net.base+np.maximum(net.coefficients,0).sum(axis=1))[target])
    raw=-math.expm1(-eta)*(tail(radius+1)+(hi/c)*tail(radius+2))
    if not math.isfinite(raw) or raw<0:
        raise FloatingPointError("nonfinite or negative radius bound")
    return min(1.,raw)

def ndu(moment):
    mean=moment["mean"]; variance=moment["variance"]
    dt,rho,kappa,beta=.5,.6,.2,.4
    rhs=mean-beta*variance/(math.sqrt(1+variance/dt)+1)
    def equation(u):
        a=abs(u)
        logcosh=a+math.log1p(math.exp(-2*a))-math.log(2)
        return (1+dt*rho)*u+dt*kappa*logcosh-rhs
    value=brentq(equation,-1.,2.,xtol=5e-15,rtol=9e-16)
    return {"value":value,"residual":abs(equation(value)),"inverse_lipschitz":1/1.2}
