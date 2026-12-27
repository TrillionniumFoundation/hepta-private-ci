"""Integer proof replay. No numerical libraries, random sampling, optimization or model files."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
from signal_table import COUNT, ROOT, UNIT, read, quantities
from signal_dyadic import B, HALF, ONE, ZERO, PI, BITS, U, cdf, density, exponential, min_box, q, require

LOW, HIGH = q(2, 5), q(2)
PAIRS = ((-ONE, LOW), (ONE, HIGH))
D = q(5, 4).sqrt()
Y, K, J = q(65, 100), q(30, 100), q(34, 100)
FIRST, SECOND, S, R, SIGMA = [tuple(q(n, 100) for n in group) for group in (
    (20, 16, 15, 13), (22, 17, 12, 18), (21, 8, -5, -23), (26, 8, -8, -17), (18, 25, 23, 30))]


def dot(a, b):
    return sum((x*y for x, y in zip(a, b, strict=True)), ZERO)


def portfolio(cuts):
    return tuple(q(n, UNIT) for n in quantities(cuts))


def point(x, u, b, committed=False):
    """Loss and two gradients. For a fixed joint action integrate both dates in one formula."""
    y = Y+dot(u, FIRST)-HALF*K*dot(u, u)+dot(b, SECOND)-HALF*J*dot(b, b)
    a, h = dot(S, u), dot(R, b)
    cb = tuple(r*h+s.square()*w for r, s, w in zip(R, SIGMA, b))
    var = dot(b, cb)
    if committed:
        d = q(3, 2)
        var = var+a.square()
        h = h+a
    else:
        d = D
        y = y+x*a
    loss, gu, gb = ZERO, [ZERO]*4, [ZERO]*4
    for sign, t in PAIRS:
        z = sign*(x-t*h)/d
        w = exponential(-t*y+HALF*t.square()*var)
        p, hedge = w*cdf(z), sign*w*density(z)/d
        loss = loss+p/t
        for i in range(4):
            gu[i] = gu[i]+p*(K*u[i]-FIRST[i]-S[i]*x)
            if committed:
                gu[i] = gu[i]+S[i]*(p*t*a-hedge)
            gb[i] = gb[i]+p*(J*b[i]-SECOND[i]+t*cb[i])-R[i]*hedge
    return loss, gu, gb


def root_score(y):
    return HALF*(exponential(-LOW*y)/LOW+exponential(-HIGH*y)/HIGH)


def inverse(target):
    """Each strict comparison uses disjoint intervals. An overlap needs a new enclosure."""
    def endpoint(x, lower):
        l, h = 0, 2*10**14
        require(root_score(q(0)).l > x > root_score(q(2)).h)
        while h-l > 1:
            mid = (l+h)//2
            v = root_score(q(mid, 10**14))
            if x < v.l:
                l = mid
            else:
                require(x > v.h)
                h = mid
        return l if lower else h
    return [endpoint(target.h, True), endpoint(target.l, False)]


def tail():
    """Uniform on both full simplices. Covariance diagonal <= .26^2+.30^2. Base score >= .58."""
    total = ZERO
    for rate in (LOW, HIGH):
        z = rate*q(23, 100)
        exp = -rate*q(58, 100)+HALF*(rate.square()*q(1576, 10000)+z.square())
        total = total+q(2)*exponential(exp)*cdf(z-q(9))/rate
    return B(0, total.h)


def static(key, table):
    u, b = map(portfolio, table)
    loss, gu, gb = point(ZERO, u, b, True)
    first, second = dot(u, gu)-min_box(gu), dot(b, gb)-min_box(gb)
    opt = B((loss-first-second).l, loss.h)
    rec = dict(loss=loss.report(), ce=inverse(loss))
    if key == "commit":
        rec.update(optimal_ce=inverse(opt), first=first.report(), second=second.report())
    return rec


def block(indices):
    start, end = indices
    wt = ZERO
    losses = [ZERO, ZERO]
    gradient, recourse = [ZERO]*4, ZERO
    lower = q(-9*COUNT+18*start, COUNT)
    prior = cdf(lower)
    for idx in range(start, end):
        upper = q(-9*COUNT+18*(idx+1), COUNT)
        following = cdf(upper)
        prob = following-prior
        require(prob.l > 0)
        x = B(lower.l, upper.h)
        lower, prior = upper, following
        wt = wt+prob
        for k, data in enumerate(ACTIONS):
            b = portfolio(data[idx+1])
            loss, gu, gb = point(x, portfolio(data[0]), b)
            losses[k] = losses[k]+prob*loss
            if k == 0:
                gradient = [g+prob*j for g, j in zip(gradient, gu)]
                recourse = recourse+prob*(dot(gb, b)-min_box(gb))
    return wt, losses, gradient, recourse


def proof():
    global ACTIONS
    data = read()
    ACTIONS = [data[k] for k in ("dynamic", "independent")]
    require(all(len(m) == COUNT+1 for m in ACTIONS))
    report = {k: static(k, data[k]) for k in ("commit", "equal")}
    mass = recourse = ZERO
    losses, gradient = [ZERO]*2, [ZERO]*4
    jobs = [(i, i+1024) for i in range(0, COUNT, 1024)]
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for i, (wt, cost, gu, gap) in enumerate(pool.map(block, jobs)):
            mass, recourse = mass+wt, recourse+gap
            gradient = [x+y for x, y in zip(gradient, gu)]
            losses = [x+y for x, y in zip(losses, cost)]
            if i % 8 == 7:
                print(i+1, len(jobs), flush=True)
    require(ONE.subset(mass+q(2)*cdf(q(-9))))
    first = dot(gradient, portfolio(ACTIONS[0][0]))-min_box(gradient)
    overflow = tail()
    for k, z in zip(("dynamic", "independent"), losses):
        loss = z+overflow
        rec = dict(loss=loss.report(), ce=inverse(loss))
        if k == "dynamic":
            opt = B((z-first-recourse).l, loss.h)
            rec.update(optimal_ce=inverse(opt), first=first.report(), second=recourse.report())
        report[k] = rec
    require(report["dynamic"]["ce"][0] > report["commit"]["optimal_ce"][1] >
            report["equal"]["ce"][1] and report["equal"]["ce"][0] > report["independent"]["ce"][1])
    return dict(results=report, scale=10**14, bins=COUNT, precision=BITS, tail_1e30=overflow.report(30),
                pi_1e40=PI.report(40), sources={k: hashlib.sha256((ROOT/k).read_bytes()).hexdigest() for k in
                ("signal_exact.py", "signal_dyadic.py", "signal_table.py", "signal-table.json",
                 "spread.py", "debit.py", "spread-results.json")})


if __name__ == "__main__":
    result = proof()
    Path("signal-exact.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(result["results"])
