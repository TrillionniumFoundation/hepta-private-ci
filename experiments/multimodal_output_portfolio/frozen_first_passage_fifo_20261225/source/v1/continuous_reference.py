"""Unconditioned continuous first-hit transforms, kept separate from the grid."""
from common import D, L, RESET, TAU, dec, exact

def continuous(b, nu, s, work):
    b, nu, s = exact(b), exact(nu), exact(s)
    if s <= 0:
        raise ValueError("positive Laplace argument required")
    x = dec(RESET-b)
    length, diffusion, drift, discount = map(dec, (L, D, nu, s))
    if not 0 < x < length:
        raise ValueError("strict interior initial point")
    work.snapshot("continuous_transform",{"b":b,"nu":nu,"s":s})
    work.hit("continuous_transform_calls")
    omega = work.sqrt(drift*drift+4*diffusion*discount)
    k = omega/(2*diffusion)
    mu = drift/(2*diffusion)
    denominator = work.sinh(k*length)
    left_scale = work.exp(-mu*x)/denominator
    right_scale = work.exp(mu*(length-x))/denominator
    left_sinh, left_cosh = work.sinh(k*(length-x)), work.cosh(k*(length-x))
    right_sinh, right_cosh = work.sinh(k*x), work.cosh(k*x)
    H0 = left_scale*left_sinh
    HL = right_scale*right_sinh
    H0_b = left_scale*(mu*left_sinh+k*left_cosh)
    HL_b = right_scale*(mu*right_sinh-k*right_cosh)
    alpha = work.exp(-discount*dec(TAU))
    denominator_r = 1-alpha*H0
    return {"H0":H0, "HL":HL, "H0_b":H0_b, "HL_b":HL_b,
            "alpha":alpha, "S":H0/denominator_r,
            "S_b":H0_b/denominator_r**2,
            "S0":H0/(1-H0),
            "strict_bias":H0**2*(1-alpha)/((1-H0)*denominator_r)}

def leading_coefficient(b, nu, s, work):
    """Analytic coefficient G and dG/dx, not a fit to grid observations."""
    work.snapshot("leading_coefficient",{"b":b,"nu":nu,"s":s})
    work.hit("analytic_leading_coefficient_calls")
    diffusion, drift, discount, length = map(dec, (D, nu, s, L))
    x = dec(RESET-b)
    omega = work.sqrt(drift*drift+4*diffusion*discount)
    ap, am = (-drift+omega)/(2*diffusion), (-drift-omega)/(2*diffusion)
    Ep, Em = work.exp(ap*length), work.exp(am*length)
    delta = Ep-Em
    A, B = -Em/delta, Ep/delta
    cA = length*Ep*Em/delta**2
    rp = -(diffusion*ap**4/12+drift*ap**3/6-dec(5)*discount**2/2)/(2*diffusion*ap+drift)
    rm = -(diffusion*am**4/12+drift*am**3/6-dec(5)*discount**2/2)/(2*diffusion*am+drift)
    gp = ap**2/8+drift*ap/(4*diffusion)
    gm = am**2/8+drift*am/(4*diffusion)
    ep, em = work.exp(ap*x), work.exp(am*x)
    V = (rp-rm)*cA*(ep-em) + A*ep*(rp*x-gp) + B*em*(rm*x-gm)
    Vx = ((rp-rm)*cA*(ap*ep-am*em)
          +A*ep*(rp*(1+ap*x)-gp*ap)
          +B*em*(rm*(1+am*x)-gm*am))
    Hxx, Hxxx = A*ap**2*ep+B*am**2*em, A*ap**3*ep+B*am**3*em
    return {"G":V+Hxx/6, "G_x":Vx+Hxxx/6,
            "rho_plus":rp,"rho_minus":rm,"g_plus":gp,"g_minus":gm}
