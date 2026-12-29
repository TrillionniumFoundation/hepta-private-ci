"""Direct sums on the published two-context experiment. No gradient updates."""
import math

import numpy as np


def distribution(h, theta=.4):
    # Direct binomial powers. No tilted logits or log-gamma approximation.
    def sigmoid(z):
        return 1/(1+math.exp(-z))
    rows = []
    for x, mass in ((-.8, .3), (.6, .7)):
        p = sigmoid(x+theta)
        s, t = sigmoid(theta+.3+.2*x), sigmoid(-theta-.7+.1*x)
        for k in range(h+1):
            f = k/h
            q = mass*math.comb(h, k)*p**k*(1-p)**(h-k)
            cost = .4*s*(1-f)+(.5+.5*t)*f
            direct = .4*s*(1-s)*(1-f)-.5*t*(1-t)*f
            rows.append((q, math.exp(1.5*cost), direct, (k-h*p)/1.5))
    q, w, d, s = np.array(rows).T
    if abs(q.sum()-1) > 1e-12:
        raise ValueError('binomial mass')
    return q/q.sum(), w, d, s


def table(h):
    q, w, d, s = distribution(h)
    v = d+s
    u = w*v
    z = q@w
    g = (q@u)/z
    joint = np.outer(q, q)
    pair = np.add.outer(u, u)/np.add.outer(w, w)
    eg1, eg2 = q@v, (joint*pair).sum()
    diff = 1e-5
    def root(theta):
        weights, mapped, _, _ = distribution(h, theta)
        return math.log(weights@mapped)/1.5
    return dict(h=h, partition=z, root_loss=math.log(z)/1.5, root_gradient=g,
                partition_gradient=1.5*(q@u), omitted_score=(q@(w*d))/z,
                omitted_path=(q@(w*s))/z, one=eg1, two=eg2,
                one_wrong_sign=q[v*g < 0].sum(), two_wrong_sign=joint[pair*g < 0].sum(),
                finite_difference=(root(.4+diff)-root(.4-diff))/(2*diff))


def roulette():
    q, w, d, s = distribution(64)
    c = math.exp(1.5)
    rho = (1+(1-1/c)**2)/2
    a, b = q@(1-w/c), q@((1-w/c)**2)
    u = w*(d+s)
    m = q@u
    g = m/(q@w)
    cap = 0
    while abs(g)*a**(cap+1) > 1.e-6:
        cap += 1
    out = []
    for n, k in [(1, None), (8, None), (8, 2), (8, cap)]:
        # Conditioning on survival gives T_K = 1+B*U*T_(K-1)/rho.
        if k is None:
            first = 1/(1-a)
            second = (1+2*a*first)/(1-b/rho)
            work = rho/(1-rho)
        else:
            first = second = 1.
            work = 0.
            for _ in range(k):
                second = 1+2*a*first+(b/rho)*second
                first = 1+a*first
                work = rho*(1+work)
        mean = m*first/c
        m2 = (m**2+(q@((u-m)**2))/n)*second/c**2
        out.append(dict(n=n, cap=k, expected_draws=work+n, expected_gradient=mean,
                        bias=mean-g, sd=math.sqrt(m2-mean**2),
                        truncated_chance=None if k is None else rho**(k+1)))
    return dict(a=a, b=b, rho=rho, min_cap_abs_bias_1e_6=cap, cases=out)
