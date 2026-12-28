"""Second-order integration and an exponential minorant for continuous, unrestricted recourse."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
from signal_dyadic import B, HALF, ONE, ZERO, BITS, cdf, density, exponential, q, require
from signal_exact import (D, FIRST, J, K, PAIRS, R, S, SECOND, SIGMA, Y, dot, inverse, portfolio,
                          point, tail)
from signal_table import COUNT, ROOT, read

H = q(9, COUNT)
WIDTH = q(2)*H
TRUNC = H*H*H/q(3)
CENTERED = B(-H.h, H.h)


def penalty(g, weights, lower):
    """Remove the equality multiplier and nonnegative dual components on unused coordinates."""
    require(lower.l > 0)
    level = dot(g, weights)
    v = ZERO
    for gi, a in zip(g, weights):
        d = gi-level
        if a.h == 0:
            d = B(min(0, d.l), min(0, d.h))
        v = v+d.square()
    return v/(q(2)*lower)


def derivatives(x, u, b):
    """Enclose second derivatives of density-weighted loss/first gradient and the last gradient slope."""
    y = Y+dot(u, FIRST)-HALF*K*dot(u, u)+dot(b, SECOND)-HALF*J*dot(b, b)
    a, h = dot(S, u), dot(R, b)
    cb = tuple(r*h+s.square()*w for r, s, w in zip(R, SIGMA, b))
    variance = dot(b, cb)
    mass, curvature, gu, gb = ZERO, ZERO, [ZERO]*4, [ZERO]*4
    rho = density(x)
    for sign, t in PAIRS:
        omega = sign/D
        z = omega*(x-t*h)
        exponent = exponential(-t*(y+x*a)+HALF*t.square()*variance)
        l, w = exponent*cdf(z), exponent*density(z)
        mass = mass+l
        theta = -t*a-x
        d1 = rho*(theta*l+omega*w)
        d2 = rho*((theta.square()-ONE)*l+(q(2)*theta*omega-z*omega.square())*w)
        curvature = curvature+d2/t
        # Here only the last gradient is conditional, without the normal density in x.
        slope = -t*a*l+omega*w
        dw = w*(-t*a-omega*z)
        for j in range(4):
            gu[j] = gu[j]+d2*(K*u[j]-FIRST[j]-x*S[j])-q(2)*S[j]*d1
            gb[j] = gb[j]+slope*(J*b[j]-SECOND[j]+t*cb[j])-R[j]*omega*dw
    return curvature, gu, gb, mass, rho


def cell(idx, u, b):
    mid = q(9*(2*idx+1-COUNT), COUNT)
    x = mid+CENTERED
    value, du, db = point(mid, u, b)
    dc, gu, gb, mass, rho = derivatives(x, u, b)
    scale = WIDTH*density(mid)
    loss = scale*value+TRUNC*dc
    first = [scale*z+TRUNC*g for z, g in zip(du, gu)]
    last = [z+CENTERED*g for z, g in zip(db, gb)]
    weight = WIDTH*rho
    return loss, first, weight*mass, weight*penalty(last, b, J*mass), weight


def chunk(start):
    u = portfolio(TABLE[0])
    loss = mass = cost = prob = ZERO
    grad = [ZERO]*4
    for i in range(start, start+1024):
        v, gu, w, gap, p = cell(i, u, portfolio(TABLE[i+1]))
        loss, mass, cost, prob = loss+v, mass+w, cost+gap, prob+p
        grad = [x+y for x, y in zip(grad, gu)]
    return loss, grad, mass, cost, prob


def run():
    global TABLE
    TABLE = read()["dynamic"]
    loss = mass = cost = prob = ZERO
    grad = [ZERO]*4
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for i, (v, gu, w, gap, p) in enumerate(pool.map(chunk, range(0, COUNT, 1024))):
            loss, mass, cost, prob = loss+v, mass+w, cost+gap, prob+p
            grad = [x+y for x, y in zip(grad, gu)]
            if i % 8 == 7:
                print(i+1, flush=True)
    first = penalty(grad, portfolio(TABLE[0]), K*mass)
    require(ONE.subset(prob+q(2)*cdf(q(-9))))
    act = loss+tail()
    opt = B((loss-first-cost).l, act.h)
    ce, upper = inverse(act), inverse(opt)
    prior = json.loads((ROOT/"signal-exact.json").read_bytes())["results"]
    require(prior["dynamic"]["ce"][0] <= ce[0] <= ce[1] <= prior["dynamic"]["ce"][1]
            and ce[1] <= upper[1] <= prior["dynamic"]["optimal_ce"][1])
    return dict(scale=10**14, bins=COUNT, precision=BITS, ce=ce, optimal_ce=upper,
                regret=upper[1]-ce[0], loss=act.report(), first=first.report(), recourse=cost.report(),
                gain=ce[0]-prior["commit"]["optimal_ce"][1],
                sources={k: hashlib.sha256((ROOT/k).read_bytes()).hexdigest() for k in
                    ("signal_quadratic.py", "signal-exact.json", "signal_exact.py", "signal_dyadic.py",
                     "signal_table.py", "signal-table.json", "spread-results.json")})


if __name__ == "__main__":
    result = run()
    Path("signal-quadratic.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(result["ce"], result["optimal_ce"], result["regret"])
