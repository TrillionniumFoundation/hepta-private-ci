"""Directed and defective four-state boundary edits with independent joint PDE solves."""
import json

import numpy as np
from scipy.linalg import schur
from scipy.optimize import brentq
from scipy.special import erfcx, ndtr

from chain_response import coupled_grid
from finite_edit import evaluate, solve


def gain_function(n=4096):
    r, q, delta, sig, par, coupon, tax, alpha, m = .08, .09, .02, .23, 61.68, 6.39, .27, .60, 1.
    v = sig * sig
    mu = r - delta - v / 2
    theta = (np.arange(n) + .5) * (np.pi / (2 * n))
    t, rem = m * np.sin(theta)**2, m * np.cos(theta)**2
    w = m * np.sin(theta) * np.cos(theta) * np.pi / n
    def integral(s):
        u = np.sqrt(mu * mu + 2 * v * s) * np.sqrt(t) / sig
        return (sig * np.exp(-mu * mu * t / (2*v)) / np.sqrt(2*np.pi*t)
                * (1 - np.sqrt(np.pi/2) * u * erfcx(u / np.sqrt(2))))
    beta = (np.sqrt(mu*mu + 2*v*r) - mu) / v
    first = integral(r)
    fbar, gbar = w @ first, w @ (np.exp(-q*t)*first)
    p, c = par / m, coupon / m
    static_den = delta/(beta-1) + alpha*gbar/m
    constant = (c/q-(1-tax)*coupon-p)/beta + np.exp(-q*m)*(p-c/q)*(1/beta-fbar)-c/q*gbar
    wall = -constant / static_den
    recovery = alpha * wall / m
    curv = -2*(delta*wall-(1-tax)*coupon+recovery-p)/v
    a, zq = mu/v, np.sqrt(mu*mu + 2*v*q)/v
    scale = sig * np.sqrt(rem)
    pdf = lambda x: np.exp(-x*x/2) / np.sqrt(2*np.pi)
    fx = -2*pdf(a*scale)/scale - 2*a*ndtr(a*scale)
    gx = -a + zq*(1-2*ndtr(zq*scale)) - 2*pdf(zq*scale)/scale
    slope = -np.exp(-q*rem)*(p-c/q)*fx + (recovery-c/q)*gx
    h = recovery - slope
    def gain(lam):
        s = r + lam
        ds = curv + 2/v * (w @ (np.exp(-(q+lam)*t) * integral(s) * h))
        return wall * (2 / (np.sqrt(mu*mu+2*v*s) - mu)) / ds
    return gain


def taylor(gain, point, radius=.13, n=48):
    phase = np.exp(2j*np.pi*np.arange(n)/n)
    vals = np.asarray([gain(point+radius*z) for z in phase])
    return np.real_if_close([(vals * phase**-k).mean()/radius**k for k in range(3)]).real


def directed_cases(f):
    eye = np.eye(4)
    pi = np.ones((4, 4)) / 4
    cycle = 1.1*(np.roll(eye,1,axis=1)-eye)
    triangular, modes = schur(-cycle, output="complex")
    assert np.max(np.abs(triangular-np.diag(np.diag(triangular)))) < 1.e-12
    cycle_map = np.real_if_close((modes*[f(z) for z in np.diag(triangular)]) @ modes.conj().T).real
    u = np.array([1,-1,0,0])/np.sqrt(2)
    v = np.array([1,1,-2,0])/np.sqrt(6)
    w = np.array([1,1,1,-3])/np.sqrt(12)
    nil = np.outer(u,v)+np.outer(v,w)
    rate, eta = 1.1, .165
    defective = rate*(pi-eye)+eta*nil
    coef = taylor(f, rate)
    defective_map = f(0)*pi+coef[0]*(eye-pi)-eta*coef[1]*nil+eta**2*coef[2]*(nil@nil)
    assert np.linalg.matrix_rank(nil) == 2 and np.linalg.norm(nil@nil)>0.99 and np.linalg.norm(nil@nil@nil)<1e-14
    return {"cycle":(cycle,cycle_map),"defective":(defective,defective_map)}, nil, coef


def main():
    f = gain_function()
    cases, nil, coef = directed_cases(f)
    target = np.array([.10,-.05,.04,-.08])
    result = dict(static_gain=f(0), jordan_taylor_coefficients=coef.tolist(), target=target.tolist(), cases={})
    for name, (q, model) in cases.items():
        assert np.min(model) >= 0 and np.max(np.abs(model.sum(axis=1)-f(0)))<1e-10
        edit = np.linalg.solve(model,target)
        measured=[]
        for nx,nt in ((300,300),(600,1000),(900,2000)):
            numerical = coupled_grid(q,nx,nt)
            measured.append(dict(nx=nx,nt=nt,maximum_matrix_error=float(np.max(np.abs(numerical-model))),
                                 maximum_edit_error=float(np.max(np.abs(numerical@edit-target)))))
        if measured[-1]["maximum_matrix_error"] > 5.e-4:
            raise ValueError(measured)
        r=dict(generator=q.tolist(),response=model.tolist(),cost_edit=edit.tolist(),coupled_pde=measured,
               condition_infinity=float(np.linalg.cond(model,np.inf)),nonsymmetry_fro=float(np.linalg.norm(model-model.T)))
        if name=="defective":
            projection = np.ones((4,4))/4
            no_generalized = f(0)*projection + coef[0]*(np.eye(4)-projection)
            wrong_edit = np.linalg.solve(no_generalized,target)
            r["omit_jordan_derivatives"] = dict(
                maximum_matrix_error=float(np.max(np.abs(no_generalized-model))),
                maximum_edit_error=float(np.max(np.abs(numerical@wrong_edit-target))))
            # The generator family and its generalized directions are specified.
            # Infer both rate and nonnormal coupling from independently solved four-probe data.
            avg_transient = (np.trace(numerical)-f(0))/3
            rate_hat = brentq(lambda x:f(x)-avg_transient, .4, 2.)
            eta_hat = -np.sum(numerical*nil)/(taylor(f,rate_hat)[1]*np.sum(nil**2))
            r["recovered"] = dict(rate=float(rate_hat), eta=float(eta_hat))
            finite=[]
            for nx,nt in ((350,450),(650,900)):
                plus, high = solve(edit,q,nx,nt)
                minus, low = solve(-edit,q,nx,nt)
                baseline = brentq(lambda b:evaluate(np.full(4,b),np.zeros(4),q,nx,nt)[0],65,70)
                one = plus-baseline
                finite.append(dict(nx=nx,nt=nt,positive_displacement=one.tolist(),
                                   maximum_positive_edit_error=float(np.max(np.abs(one-target))),
                                   maximum_central_error=float(np.max(np.abs((plus-minus)/2-target))),
                                   positive_obstacle=high,negative_obstacle=low))
            r["nonlinear_obstacle"]=finite
            if (abs(rate_hat-1.1)>2.e-4 or abs(eta_hat-.165)>5.e-5
                    or finite[-1]["maximum_positive_edit_error"]>.001):
                raise ValueError(r)
        result["cases"][name]=r
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
