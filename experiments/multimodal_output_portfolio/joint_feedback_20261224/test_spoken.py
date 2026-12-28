"""Numerical and support checks, without external data."""
import numpy as np
from av_data import weights
from bounded_risk import PRIMARY, curve, ce
from rebalance_price import transform, inverse
from resource_opt import require
from spoken_risk import prices, merge, envelope, radius
from spoken_summary import metric
from spoken_energy import timed


def test_radius():
    rng = np.random.default_rng(81392)
    ids = np.repeat(np.arange(3), [1, 3, 5])
    w = weights(ids)
    candidate, original = rng.normal(size=(2, 9, 10))
    d = envelope(candidate, original, ids)
    for unit, law in (("speakers", np.array([(ids == i)/(ids == i).sum() for i in range(3)])),
                      ("recordings", np.eye(9))):
        delta = candidate-original
        scale = d["exp_log_scale"]
        delta[:, 7] = np.exp(candidate[:, 7]-scale)-np.exp(original[:, 7]-scale)
        for j, r in enumerate(d[unit].values()):
            vertices = (511*w+law)/512.
            require(abs((vertices @ delta[:, j]).max()-r["stress"]) < 1.e-12, "finite vertices")
            limit = r["radius"]
            if limit is None:
                require(w @ delta[:, j] > 0., "zero infeasible")
            elif 0. < limit < 1.:
                require(abs((((1.-limit)*w+limit*law) @ delta[:, j]).max()) < 1.e-12, "root")
    require(radius(0., 0.)["radius"] == 1. and radius(0., 1.)["radius"] == 0., "ties")


def test_pay():
    rng = np.random.default_rng(701)
    y = rng.uniform(size=(10, 360))
    x = rng.uniform(size=(10, 378))
    y[:, :216] = np.eye(27)[rng.integers(0, 27, (10, 8))].reshape(-1, 216)
    x[:, :216] = rng.dirichlet(np.ones(27), (10, 8)).reshape(-1, 216)
    p = rng.uniform(.1, .9, 10)
    fee = rng.uniform(0., .01, 10)
    scale = np.array([.1, .2, .05])
    q = prices(x, y, fee, p, scale)
    net = 1.-q[:, :4].sum(1)/8.-q[:, :4].max(1)/2.-fee
    require(abs(net+q[:, 5]).max() == 0. and abs(transform(net, p)-np.exp(q[:, 7])).max() < 1.e-12,
            "EXP")
    repeated = merge(np.broadcast_to(q[:, None, None], (10, 3, 4, 10)))
    require(abs(repeated-q).max() < 1.e-12, "seeds")
    m = metric(q, p, np.ones(10)/10.)
    for a, b in ((m["bounded_ce"], ce(curve(net, p, PRIMARY)[0].mean(), p.mean(), PRIMARY)),
                  (m["exp_ce"], inverse(transform(net, p).mean(), p.mean()))):
        require(abs(a-b) < 1.e-12, "CE")
    identical = prices(np.column_stack((y[:, :280], x[:, 280:286], y[:, 280:296],
                         x[:, 302:308], y[:, 296:], x[:, 372:])), y, fee, p, scale)
    require(identical[:, :4].max() == 0 and identical[:, 8:].min() == 1., "indices")


def test_missing():
    x = np.arange(30000, dtype="<i2")
    samples = [x[:29000], x[:27500]]
    limits = [(1000, 29999), (2500, 29999)]
    e, b, valid = timed(samples, limits, 12)
    require(not valid[1, 0].any() and valid[:, 8:].all() and (e[~valid] == 0.).all(), "missing blocks")
    for t in (4, 5, 6, 8):
        short = [v[:t*2500-start] for v, (start, end) in zip(samples, limits)]
        seen = [(a, t*2500-1) for a, b0 in limits]
        require(all(np.array_equal(q, y[:, :t]) for q, y in zip(timed(short, seen, t), (e, b, valid))),
                "sensor cut")


if __name__ == "__main__":
    test_radius()
    test_pay()
    test_missing()
    print("speech and order checks passed")
