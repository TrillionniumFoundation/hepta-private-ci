"""Known scalar recursive-utility checks; no model/data/cloud effects.
Every run requires a fresh result path. Integrals use Simpson quadrature.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

PARAMETERS = ("x", "b", "sigma", "a", "gamma", "r", "delta", "nu")


def moment(k, T, delta):
    total, coefficient = 0.0, 1.0
    for j in range(200):
        term = coefficient * T**(k+j+1)/(k+j+1)
        total += term
        if j > 12 and abs(term) < 1e-18:
            return total
        coefficient *= -delta/(j+1)
    raise ArithmeticError("series failed")


def value(p):
    T, x, b, s, a, g, r, d, n = (p[k] for k in ("T",)+PARAMETERS)
    drift, decay = b+n*s, math.exp(-d*T)
    m = x+drift*T
    return decay*(a*m-g*(m*m+s*s*T)/2)+r*(x*moment(0,T,d)+drift*moment(1,T,d))


def direct(p):
    T, x, b, s, a, g, r, d, n = (p[k] for k in ("T",)+PARAMETERS)
    drift, decay = b+n*s, math.exp(-d*T)
    m = x+drift*T
    i0, i1, i2 = (moment(k,T,d) for k in range(3))
    db = decay*(a-g*m)*T+r*i1
    return dict(x=decay*(a-g*m)+r*i0, b=db,
        sigma=n*db-decay*g*s*T, a=decay*m,
        gamma=-decay*(m*m+s*s*T)/2, r=x*i0+drift*i1,
        delta=-T*decay*(a*m-g*(m*m+s*s*T)/2)-r*(x*i1+drift*i2), nu=s*db)


def integrate(f, T, steps):
    assert steps > 0 and steps % 2 == 0
    h = T/steps
    return h/3*(f(0)+f(T)+sum((4 if j%2 else 2)*f(j*h) for j in range(1,steps)))


def adjoint(p, steps):
    # Independent expectation of P, Q and direct driver/terminal terms.
    T, x, b, s, a, g, r, d, n = (p[k] for k in ("T",)+PARAMETERS)
    drift, decay = b+n*s, math.exp(-d*T)
    m = x+drift*T
    terminal = a*m-g*(m*m+s*s*T)/2
    def ep(t):
        h = T-t
        return math.exp(-d*t)*(math.exp(-d*h)*(a-g*(x+drift*t+drift*h))+r*moment(0,h,d))
    def eq(t):
        return -g*s*decay+n*ep(t)
    def gy(t):
        h = T-t
        return math.exp(-d*t)*(math.exp(-d*h)*terminal+r*((x+drift*t)*moment(0,h,d)+drift*moment(1,h,d)))
    I = lambda f: integrate(f,T,steps)
    return dict(x=ep(0), b=I(ep), sigma=I(eq), a=decay*m,
        gamma=-decay*(m*m+s*s*T)/2,
        r=I(lambda t: math.exp(-d*t)*(x+drift*t)), delta=-I(gy), nu=I(lambda t: s*ep(t)))


def check(p):
    expected, calculated, coarse = direct(p), adjoint(p,512), adjoint(p,256)
    finite = {}
    for name in PARAMETERS:
        h = 2e-5*max(1,abs(p[name]))
        plus, minus = dict(p), dict(p)
        plus[name] += h
        minus[name] -= h
        finite[name] = (value(plus)-value(minus))/(2*h)
    ae = max(abs(expected[k]-calculated[k]) for k in PARAMETERS)
    fe = max(abs(expected[k]-finite[k]) for k in PARAMETERS)
    assert ae < 2e-11 and fe < 2e-9
    phi, h = math.sqrt(p["x"]), 2e-5
    plus, minus = dict(p,x=(phi+h)**2), dict(p,x=(phi-h)**2)
    encoder_fd = (value(plus)-value(minus))/(2*h)
    encoder_adjoint = 2*phi*expected["x"]
    assert abs(encoder_fd-encoder_adjoint) < 2e-9
    wrong_sigma = -p["gamma"]*p["sigma"]*p["T"]*math.exp(-p["delta"]*p["T"])
    return dict(parameters=p,Y0=value(p),analytic_gradient=expected,adjoint_gradient=calculated,
        central_difference_gradient=finite,maximum_adjoint_error=ae,maximum_finite_difference_error=fe,
        quadrature_256_to_512_difference=max(abs(coarse[k]-calculated[k]) for k in PARAMETERS),
        encoder_phi_gradient=dict(adjoint=encoder_adjoint,finite_difference=encoder_fd),
        drop_nu_P_from_Q_sigma_gradient=wrong_sigma,drop_nu_P_sigma_error=abs(wrong_sigma-expected["sigma"]))


def nonlinear():
    alpha, g, T = .2,.4,.75
    den = 1-alpha*g*T
    y = lambda t: g/(1-alpha*g*(T-t))
    Gamma = lambda t: ((1-alpha*g*(T-t))/den)**2
    dg, da = den**-2,g*g*T/den**2
    da_adj = integrate(lambda t: Gamma(t)*y(t)**2,T,256)
    h = 1e-5
    fdg = ((g+h)/(1-alpha*(g+h)*T)-(g-h)/(1-alpha*(g-h)*T))/(2*h)
    fda = (g/(1-(alpha+h)*g*T)-g/(1-(alpha-h)*g*T))/(2*h)
    assert max(abs(fdg-dg),abs(fda-da),abs(da_adj-da),abs(Gamma(T)-dg)) < 1e-10
    return dict(alpha=alpha,terminal=g,T=T,Y0=g/den,maximum_Y_on_path=g/den,
        terminal_gradient=dg,alpha_gradient=da,terminal_finite_difference=fdg,
        alpha_finite_difference=fda,alpha_adjoint_integral=da_adj,
        omit_recursive_weight_terminal_gradient=1.0,omit_recursive_weight_error=dg-1,
        localization_scope="Smoothly extend outside [0,1]; actual solution remains inside.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output path")
    began = perf_counter()
    base = dict(T=.8,x=.4,b=.25,sigma=.3,a=.9,gamma=.6,r=.2,delta=.3,nu=.35)
    cases = [base,dict(base,delta=0.0,nu=-.4),
        dict(base,T=1.2,x=.7,b=-.15,sigma=.55,delta=.7,nu=.15),dict(base,sigma=0.0,r=-.1,nu=.4)]
    result = dict(schema="hepta-recursive-ndu-analytic-check-v1",
        scope="Known Gaussian BSDE and localized deterministic driver; no neural training or full HJB solver.",
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        gaussian_cases=[check(p) for p in cases],nonlinear_terminal=nonlinear(),elapsed_seconds=perf_counter()-began)
    with args.output.open("x") as f:
        f.write(json.dumps(result,indent=2)+chr(10))
    print(json.dumps(dict(output=str(args.output),cases=len(cases),gradient_coordinates=32,
        max_adjoint_error=max(x["maximum_adjoint_error"] for x in result["gaussian_cases"]),
        max_fd_error=max(x["maximum_finite_difference_error"] for x in result["gaussian_cases"]),
        elapsed_seconds=result["elapsed_seconds"]),indent=2))


if __name__ == "__main__":
    main()
