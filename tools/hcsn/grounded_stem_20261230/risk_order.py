"""Independent deterministic checks for a two-channel latent HCSN coupling.
No Monte Carlo, model parameters, learned coefficients, or transition matrix exponential.
"""
import itertools
import json
import math

import numpy as np
import scipy
from scipy.integrate import solve_ivp


K, H, T, CUT = .75, .5, .5, .30
AMP = H/4
SAME, OPPOSITE = (1., 0., 0., 1.), (0., 1., 1., 0.)


def ranking(panels=16384):
    """A1=1,A2=0 at zero. Identical h=dynamics, d offsets equal. T fixed."""
    if type(panels) is not int or panels < 2:
        raise ValueError("panels")
    lag = AMP*math.expm1(K*CUT)
    mean = math.exp(-K*T)*(-lag + AMP*K*(-math.expm1(-(1-K)*T))/(1-K))
    same = math.exp(-CUT)
    p0 = math.exp(-H*T)
    switch = math.log((math.exp(K*T)+math.exp(K*CUT))/2)/K
    # With one opposite simultaneous flip, correctness requires t1 > switch.
    p1_win = H*p0*(T-switch)
    # With two flips, t2-t1 must be less than log(1+c exp(-kt1))/k.
    c = (math.exp(K*T)-math.exp(K*CUT))/2
    u = np.linspace(0., T, panels+1)
    width = np.minimum(T-u, np.log1p(c*np.exp(-K*u))/K)
    if np.any(np.diff(width)>0) or np.any(width<0):
        raise ArithmeticError("monotone slices")
    factor = H**2*p0*T/panels
    low2 = float(factor*width[1:].sum())
    high2 = float(factor*width[:-1].sum())
    tail = 1-p0*(1+H*T+(H*T)**2/2)
    lo, hi = p0+p1_win+low2, p0+p1_win+high2+tail
    if not (mean>0 and same<p0<lo<hi<1):
        raise ArithmeticError("strict ranking reversal")
    return dict(initial_B2_minus_B1=lag, fixed_mean_difference=mean,
                same_success=same, opposite_no_flip=p0, opposite_one_flip_success_mass=p1_win,
                opposite_two_flip_success_mass_interval=[low2,high2],
                opposite_three_or_more_mass=tail, opposite_success_interval=[lo,hi], panels=panels)


def stopped(rate, amplitude):
    """First effective bit flip capped at T. Continuous B has not jumped at the stop."""
    def laplace(p):
        return (rate+p*math.exp(-(rate+p)*T))/(rate+p)
    return dict(rate=rate, mean=amplitude*(1-laplace(K)),
                variance=amplitude**2*(laplace(2*K)-laplace(K)**2))


def stopping():
    # With a common d=0 here, the sum example is the raw sum. For d>0 start
    # both at d and subtract 2d from the sum, leaving the same variance.
    diff = dict(same=stopped(1., AMP), opposite=stopped(.5, AMP))
    total = dict(same=stopped(.5, 2*AMP), opposite=stopped(1., 2*AMP))
    if (diff["same"]["variance"]<=diff["opposite"]["variance"] or
            total["opposite"]["variance"]<=total["same"]["variance"]):
        raise ArithmeticError("missing stopping reversal")
    return dict(initial_10_difference=diff, initial_11_centered_sum=total)


def hazards(t):
    v = np.array([.4+.06*np.sin(2*t), .8+.1*np.cos(3*t)])
    h = np.array([.25+.05*np.sin(3*t), .70+.05*np.cos(2*t)])
    return .5*v, h*v, K*v, K*v*h/4


def clocks(nodes=96):
    """Two different smooth deterministic clocks. Propagate only a1,a2 and m.
    Boundary second moments are evaluated by time-domain quadrature.
    """
    final = 2.
    choices = list(itertools.product((0., .5, 1.), repeat=4))
    policies = np.asarray(choices)

    def prob_rhs(t, z):
        r, h, _, _ = hazards(t)
        p,q = z[:2]
        m = z[2:]
        mass = np.stack([1-p-q+m, q-m, p-m, m],axis=1)
        cap = np.minimum([r[0],r[0],h[0],h[0]], [r[1],h[1],r[1],h[1]])
        corr = (mass*policies) @ (cap*np.array([1.,-1.,-1.,1.]))
        return np.r_[r-(r+h)*z[:2], r[0]*q+r[1]*p-(r+h).sum()*m+corr]

    def kernel_rhs(t,z):
        r,h,k,c = hazards(t)
        return np.r_[k*z[:2],(r+h)*z[2:]-c*z[:2]]

    opts = dict(method="DOP853",rtol=2e-13,atol=2e-15,dense_output=True)
    forward = solve_ivp(prob_rhs,(0,final),np.r_[.35,.65,np.full(len(choices),.25)],**opts)
    backward = solve_ivp(kernel_rhs,(final,0),np.array([1.,1.,0.,0.]),**opts)
    if not (forward.success and backward.success):
        raise ArithmeticError("solver")
    x,w = np.polynomial.legendre.leggauss(nodes)
    t,w = (x+1)*final/2,w*final/2
    prob = forward.sol(t)
    kern = backward.sol(t)
    a,m = prob[:2],prob[2:]
    weight,tail = hazards(t)[3]*kern[:2],kern[2:]
    cov = (m-a[0]*a[1]) @ (w*(weight[0]*tail[1]+weight[1]*tail[0]))
    var = (2*weight*tail*a*(1-a)) @ w
    lo,hi = choices.index(OPPOSITE),choices.index(SAME)
    independent = choices.index((0.,0.,0.,0.))
    if (m.min()<-1e-12 or np.any(m>np.minimum(*a)+1e-12)
            or np.any(1-a.sum(0)+m < -1e-12)
            or np.any(m<m[lo]-1e-12) or np.any(m>m[hi]+1e-12)
            or cov.argmin()!=lo or cov.argmax()!=hi or np.any(tail<0)):
        raise ArithmeticError("coupling order")

    def stats(i):
        return dict(covariance=float(cov[i]),var_diff=float(var.sum()-2*cov[i]),
                    var_sum=float(var.sum()+2*cov[i]))
    return dict(nodes=nodes,policies=len(choices),marginal_variances=var.tolist(),same=stats(hi),
                independent_jumps=stats(independent),opposite=stats(lo),
                second_best_cov_gap=float(cov[hi]-np.partition(cov,-2)[-2]),
                second_lowest_cov_gap=float(np.partition(cov,1)[1]-cov[lo]))


def transitions(step, same):
    # State order 00,01,10,11. The two rows available at state s are precisely
    # the endpoints of the admissible simultaneous-flip segment.
    p = np.eye(4)
    for s in range(4):
        both = H if (s in (0,3)) == same else 0.
        p[s,s^2] += step*(H-both)
        p[s,s^1] += step*(H-both)
        p[s,s^3] += step*both
        p[s,s] -= step*(2*H-both)
    if p.min()<0 or np.max(np.abs(p.sum(1)-1))>1e-14:
        raise ValueError("probability step")
    return p


def bellman(n, refinements=4):
    """Discretized adaptive challenger, restricted to a symmetric test channel.
    Y=(B1-B2)/AMP. Drift exact for the current A over one slot. One explicit
    jump transition at slot end. Piecewise linear continuation on a Y grid.
    """
    if type(n) is not int or n<2:
        raise ValueError("step count")
    step = T/n
    cells = 2*n*refinements
    grid = np.linspace(-1.,1.,cells+1)
    target = np.array([0.,-1.,1.,0.])
    y = math.exp(-K*step)*grid+(1-math.exp(-K*step))*target[:,None]
    # Grid-linear continuation. Strictly pin the top endpoint.
    z = np.clip((y+1)*(cells/2),0.,cells)
    left = np.minimum(z.astype(np.int64),cells-1)
    frac = z-left
    ps,po = transitions(step,True), transitions(step,False)
    losses = np.array([grid**2, np.maximum(.15-grid,0.), (grid<=0).astype(float)])
    # Dimensions are fixed same, fixed opposite, adaptive min, adaptive max;
    # loss; current A; current Y. A policy may depend on the time and Y.
    value = np.broadcast_to(losses[None,:,None,:], (4,3,4,cells+1)).copy()

    def advance(p):
        w = p @ value
        l = np.take_along_axis(w,left[None,None],axis=-1)
        r = np.take_along_axis(w,(left+1)[None,None],axis=-1)
        return l+frac*(r-l)
    low_gap, high_gap = 0., 0.
    for _ in range(n):
        fixed_same, fixed_opp = advance(ps), advance(po)
        value[0] = fixed_same[0]
        value[1] = fixed_opp[1]
        value[2] = np.minimum(fixed_same[2],fixed_opp[2])
        value[3] = np.maximum(fixed_same[3],fixed_opp[3])
        low_gap = max(low_gap,float(np.max(abs(value[0,:2]-value[2,:2]))))
        high_gap = max(high_gap,float(np.max(abs(value[1,:2]-value[3,:2]))))
    if max(low_gap,high_gap)>1e-10:
        raise ArithmeticError("discrete convex order")
    y0 = -math.expm1(K*CUT)
    def at_start(cost):
        return {key:float(np.interp(y0,grid,value[i,cost,2]))
                for i,key in enumerate(("same","opposite","adaptive_min","adaptive_max"))}
    return dict(time_steps=n,grid_cells=cells,convex_lower_max_error=low_gap,
                convex_upper_max_error=high_gap,quadratic=at_start(0),hinge=at_start(1),
                classification_error=at_start(2))


def main():
    c = clocks()
    d = clocks(48)
    drift = max(abs(c[name]["covariance"]-d[name]["covariance"])
                for name in ("same","independent_jumps","opposite"))
    if drift>=1e-12:
        raise ArithmeticError("quadrature refinement")
    report = dict(numpy=np.__version__,scipy=scipy.__version__,ranking=ranking(),stopping=stopping(),
                  unequal_clocks=c,quadrature_48_96_max_cov_diff=drift,
                  finite_bellman=[bellman(n) for n in (32,64,128,256)])
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
