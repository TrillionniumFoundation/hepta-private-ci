"""Outward evaluation of explicit same-forward envelope constants."""
from .arithmetic import Interval, SCALE, maximum, minimum
from .transcendental import exp_interval

def bounds(state, work):
    length, kappa, price = state["length"], state["kappa"], state["price"]
    a, b, c, beta = state["a"], state["b"], state["c"], state["beta"]
    probabilities, margins = state["probabilities"], state["margins"]
    zero, one = Interval(0, 0, work), Interval(SCALE, SCALE, work)
    ep, em = exp_interval(kappa), exp_interval(-kappa)
    state_slopes = [ep/horizon for horizon in length]
    alpha_slopes = [horizon/4 for horizon in length]
    gradient_squared = sum((s.square()+t.square()
                            for s, t in zip(state_slopes, alpha_slopes)), zero)
    G = 2*gradient_squared.sqrt()
    block_bounds = []
    for horizon, s, t in zip(length, state_slopes, alpha_slopes):
        u = 2*s.square()+2*kappa*ep/horizon.square()
        v = 2*s*t+2*ep
        w = 2*t.square()+horizon.square()/2
        block_bounds.append(maximum([u+v, w+v]))
    B = maximum(block_bounds)
    D = sum((cost.square() for cost in price), zero).sqrt()
    sqrt_two, sqrt_three = (2*one).sqrt(), (3*one).sqrt()
    G_D, B_D = sqrt_two*G, 2*B
    J = sqrt_three*G+D
    G_L = J/c
    B_L = 3*B/c+b*J.square()/(c*c*c)
    P_D, P_L = sum(probabilities[:4], zero), sum(probabilities[4:], zero)
    P = maximum([G_D, G_L])+D
    Q_2 = beta*(P_D*G_D.square()+P_L*G_L.square())+maximum([B_D, B_L])
    mixed = Q_2/c+b*P.square()/(c*c*c)
    k = minimum([em*(2*em-1)/horizon.square() for horizon in length])
    A = sum((probabilities[j]*margins[j] for j in range(4)), zero)
    B_j = [probabilities[j+4]*margins[j+4]/a for j in range(4)]
    if min([k.lo, A.lo, c.lo]+[v.lo for v in B_j]) <= 0:
        raise ValueError("strict strong-concavity lower bound unavailable")
    R = 5/A+sum((1/v for v in B_j), zero)
    mu = k/(a*R)
    if mu.lo <= 0:
        raise ValueError("strong-concavity interval includes zero")
    radius = (state["gap"]/(2*mu)).sqrt()
    gradient_error = mixed*radius+state["error_z"]
    return {"kappa": kappa.wire(), "G": G.wire(), "B": B.wire(),
            "mixed_hessian_bound": mixed.wire(), "mu_F": mu.wire(),
            "full_control_distance_upper": radius.wire(),
            "saved_initial_envelope_gradient_error_upper": gradient_error.wire(),
            "normalization": "Hessian_q V <= -2 mu_F I; gap >= 2 mu_F distance^2",
            "alpha_comparison": "alpha partial interval is new; no saved floating alpha partial was supplied",
            "all_constants_from_declared_profile": True}
