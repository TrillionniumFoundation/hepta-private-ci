"""Bounded exact algebra for LR/pathwise cotangent composition.

This module does NOT evaluate exp/log/tanh/cubic, certify a supplied forward
jet, differentiate IEEE operations, or differentiate a hard codec.
Fractions denote exact algebraic inputs. Transcendental primal consistency
and correspondence to an actual live graph remain explicit caller duties.
"""
from fractions import Fraction as F

MAX_SUPPORT = 16
MAX_VECTOR = 16255
MAX_BITS = 4096

def q(x):
    if type(x) is int:
        x = F(x)
    if type(x) is not F:
        raise TypeError("Exact integer/Fraction algebra only; no implicit float")
    if max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise OverflowError("Fixed exact-algebra bit limit")
    return x

def add(a,b): return q(q(a)+q(b))
def sub(a,b): return q(q(a)-q(b))
def mul(a,b): return q(q(a)*q(b))
def div(a,b):
    if q(b)==0: raise ZeroDivisionError("Nonzero exact divisor")
    return q(q(a)/q(b))
def total(xs):
    result=F(0)
    for x in xs: result=add(result,x)
    return result
def vector(xs, n=None):
    if type(xs) is not tuple or not 1<=len(xs)<=MAX_VECTOR:
        raise ValueError("Explicit bounded tuple")
    if n is not None and len(xs)!=n: raise ValueError("Exact vector length")
    return tuple(q(x) for x in xs)
def dot(a,b):
    a=vector(a);b=vector(b,len(a))
    return total(mul(x,y) for x,y in zip(a,b))
def simplex(xs):
    xs=vector(xs)
    if len(xs)>MAX_SUPPORT or min(xs)<=0 or total(xs)!=1:
        raise ValueError("Fixed finite strictly positive normalized support")
    return xs

def ce_mass_vjp(weights, exponential_values, eta, *, seed=F(1), normalized=True):
    """t_i=exp(-eta*v_i) is a caller-bound positive primal, not recomputed here.

    Returned payoff and log-weight bars are derivatives of normalized CE or
    raw log CE as selected. Weight bars are with respect to positive raw w.
    This is exact positive-mass algebra, not an exp/log forward evaluator.
    """
    w=vector(weights);t=vector(exponential_values,len(w))
    eta=q(eta);seed=q(seed)
    if len(w)>MAX_SUPPORT or min(w)<=0 or min(t)<=0 or eta<=0:
        raise ValueError("Interior positive mass and eta")
    if type(normalized) is not bool: raise TypeError("Explicit CE semantics")
    W=total(w);N=total(mul(a,b) for a,b in zip(w,t))
    prior=tuple(div(x,W) for x in w)
    posterior=tuple(div(mul(a,b),N) for a,b in zip(w,t))
    log_bar=tuple(div(mul(seed,sub(a if normalized else 0,b)),eta)
                  for a,b in zip(prior,posterior))
    weight_bar=tuple(div(b,a) for b,a in zip(log_bar,w))
    return {"weight_mass":W,"exponential_mass":N,"prior":prior,"posterior":posterior,
            "payoff_bar":tuple(mul(seed,x) for x in posterior),
            "log_weight_bar":log_bar,"raw_weight_bar":weight_bar,
            "eta":eta,"seed":seed,"normalized":normalized,
            "primal_exponential_relation_checked":False,
            "actual_graph_identity_checked":False}

def ce_eta_vjp(values, posterior, eta, ce_value, *, seed=F(1)):
    """Fixed-log-weight eta partial. Add logit/value eta paths separately.

    Exact consistency of ce_value, values and posterior belongs to forward.
    With normalized CE this is -KL(posterior||prior)/eta**2.
    """
    posterior=simplex(posterior);values=vector(values,len(posterior))
    eta=q(eta)
    if eta<=0: raise ValueError("Positive eta")
    return div(mul(q(seed),sub(dot(posterior,values),q(ce_value))),eta)

def normalized_log_pullback(probability, log_probability_bar):
    """ell -> log softmax(ell); sum both numerator and denominator paths."""
    p=simplex(probability);bar=vector(log_probability_bar,len(p))
    mass=total(bar)
    return tuple(sub(b,mul(a,mass)) for a,b in zip(p,bar))

def shared_value_vjp(cell, alpha):
    """Only if the ACTUAL same q feeds payoff and logits=alpha*q."""
    if cell["normalized"] is not True: raise ValueError("Normalized shared-q rule")
    a=q(alpha)
    return tuple(add(v,mul(a,l)) for v,l in
                 zip(cell["payoff_bar"],cell["log_weight_bar"]))

def two_atom_regression_vjp(raw_weights, increments, children, mean_bar, z_bar):
    """Exact m=normalized w dot u, z=(u_plus-u_minus)/(x_plus-x_minus).

    This separate map is independent of how a later C0 obtains its two seeds.
    Holding x,u fixed, z is independent of the two positive raw weights.
    """
    w=vector(raw_weights,2);x=vector(increments,2);u=vector(children,2)
    if min(w)<=0 or x[1]<=x[0]:
        raise ValueError("Two positive atoms and ordered distinct increments")
    M=total(w);minus,plus=(div(a,M) for a in w)
    d=sub(x[1],x[0]);delta=sub(u[1],u[0]);z=div(delta,d)
    m=add(mul(minus,u[0]),mul(plus,u[1]))
    bm,bz=q(mean_bar),q(z_bar)
    children_bar=(sub(mul(bm,minus),div(bz,d)),
                  add(mul(bm,plus),div(bz,d)))
    pbar=mul(bm,delta)
    span_bar=mul(-bz,div(z,d))
    raw_bar=(div(mul(-plus,pbar),M),div(mul(minus,pbar),M))
    log_bar=tuple(mul(a,b) for a,b in zip(w,raw_bar))
    return {"normalized_weights":(minus,plus),"mass":M,"span":d,"mean":m,"z":z,
            "children_bar":children_bar,"probability_plus_bar_fixed_increments":pbar,
            "span_bar":span_bar,"increment_bar":(-span_bar,span_bar),
            "raw_weight_bar":raw_bar,"log_weight_bar":log_bar}

def c0_split_vjp(root, tanh_z, rho, kappa, amplitude, *, seed=F(1)):
    """Implicit C0 jet for (1+rho)y+kappa*y^3=m-A*tanh(z)^2.

    No root/tanh forward is performed. All algebra is conditional on a
    consistent bound primal y,tanh(z). Nonzero jets in general are not
    rational; retained-word conversion would be a NEW proposal semantics.
    """
    y,t,r,k,A,b=map(q,(root,tanh_z,rho,kappa,amplitude,seed))
    if r<=0 or k<0 or A<0 or not -1<=t<=1:
        raise ValueError("Monotone cubic and bounded supplied tanh jet")
    y2=mul(y,y);t2=mul(t,t)
    D=add(add(1,r),mul(mul(3,k),y2))
    gz=mul(mul(-2,A),mul(t,sub(1,t2)))
    s=div(b,D)
    return {"D":D,"g_z":gz,"mean_bar":s,"z_bar":mul(s,gz),
            "rho_bar":-mul(s,y),"kappa_bar":-mul(s,mul(y2,y)),
            "amplitude_bar":-mul(s,t2),"outside_fee_bar":-b,
            "implicit_primal_consistency_checked":False,
            "tanh_primal_consistency_checked":False,
            "derivative_of_root_finding_program":False}

def probability_increment_chain(regression, increment_dp):
    """q=1-p plus BOTH actual increment(p) paths; no covariance=1 shortcut."""
    dx=vector(increment_dp,2)
    return add(regression["probability_plus_bar_fixed_increments"],
               dot(regression["increment_bar"],dx))

def exact_finite_score_sum(probability, exponential_values, scores, eta, *, seed=F(1)):
    """Complete enumeration of CE law contribution, not a Monte Carlo ratio.

    scores[i] is d log probability_i / d SAME owner coordinates. The zero
    score mean is checked exactly, which needs fixed normalized support.
    """
    p=simplex(probability)
    if type(scores) is not tuple or len(scores)!=len(p):
        raise ValueError("One score vector per actual supported outcome")
    sv=tuple(vector(x) for x in scores);n=len(sv[0])
    if any(len(x)!=n for x in sv): raise ValueError("Common score coordinates")
    means=tuple(total(mul(p[i],sv[i][j]) for i in range(len(p))) for j in range(n))
    if any(x!=0 for x in means): raise ValueError("Nonzero normalized score mean")
    cell=ce_mass_vjp(p,exponential_values,eta,seed=seed,normalized=True)
    bars=cell["log_weight_bar"]
    answer=tuple(total(mul(bars[i],sv[i][j]) for i in range(len(p))) for j in range(n))
    return {"gradient":answer,"normalizer":cell["exponential_mass"],
            "score_mean":means,"complete_support":True,"sampling_calls":0}

def chain_vectors(named_paths):
    """Sum named paths of one shared owner at the SAME bound forward point."""
    if type(named_paths) is not tuple or not 1<=len(named_paths)<=64:
        raise ValueError("Finite explicit shared-owner paths")
    names=[];answer=None
    for name,bar,jacobian in named_paths:
        if type(name) is not str or not name or name in names: raise ValueError("Unique path")
        names.append(name);j=vector(jacobian);b=q(bar)
        if answer is None: answer=tuple(F(0) for _ in j)
        if len(j)!=len(answer): raise ValueError("Same owner coordinates")
        answer=tuple(add(x,mul(b,y)) for x,y in zip(answer,j))
    return {"gradient":answer,"paths":tuple(names),"shared_point_identity_checked":False}

