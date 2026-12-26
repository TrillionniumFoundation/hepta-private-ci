"""Check information monotonicity and message/date derivatives without recordings."""
import numpy as np
from noisy_opt import Pair, combine, garble, channel
from test_dates import synthetic
from resource_opt import require


def test():
    rng = np.random.default_rng(67218)
    q = Pair(synthetic(41, rng), "script", rng.uniform(.4, .7, 4))
    count = 0
    biggest = 0.
    for low, high in [(0., .5), (.11, .38), (.34, .5), (.01, .012), (.3, .3)]:
        theta = (high-low)/(1.-2*low)
        mix = np.array([[1.-theta, theta], [theta, 1.-theta]])
        require(abs(mix @ channel(low)-channel(high)).max() < 1.e-12, "garbling")
        for _ in range(5):
            x = np.stack([q.p.project(v) for v in rng.uniform(.01, .2, (2, q.p.d))])
            z = garble(x, low, high)
            a = q.assess(z, low)[0]
            b = q.assess(x, high)[0]
            require((a >= b-1.e-11).all(), "information")
            t = .01
            s, g, _, *_ = q.assess(x, low, t, False)
            u = rng.normal(size=x.shape)*q.p.upper
            h = 1.e-6
            diff = sum(i*q.assess(x+i*h*u, low, t, False)[0] for i in (-1., 1.))/(2*h)
            biggest = max(biggest, abs(diff-g @ u.ravel()).max())
            r = q.bounds(x, high, t)
            require(min(q.assess(z, high)[0]) <= r["high"]+1.e-11, "support")
            count += 3
    require(biggest < 1.e-7, "marginals")
    print(count, biggest)


if __name__ == "__main__":
    test()
