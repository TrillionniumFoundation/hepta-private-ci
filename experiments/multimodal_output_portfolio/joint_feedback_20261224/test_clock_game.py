"""A split clock must be invariant to stopping if content, charges and outcomes are frozen."""
from itertools import permutations
import numpy as np
from av_opt import ETA
from audience_transport import Coupling
from clock_game import Calendar, tilt
from exit_tree import POLICY
from nested_game import problem, coefficients
from resource_opt import require


def run():
    rng = np.random.default_rng(129188)
    person = np.repeat(np.arange(4), 4)
    equal = np.full(16, 1./16.)
    law = Coupling(rng.integers(1, 10, size=(16, 3, 2)), equal)
    history = np.arange(16)[:, None] >> np.arange(3, -1, -1)
    runs = [rng.uniform(.5, 1.1, size=(len(law.index), 4)) for i in range(3)]
    worst = np.zeros(7)
    for adaptive in (False, True):
        frozen = problem(law, history, runs, 0, adaptive)
        ref = frozen.policy(frozen.moments(law.means))[0]
        for deferred in (False, True):
            q = Calendar(law, history, runs, person, deferred, .5, adaptive)
            x = q.moments(law.means)
            v, grad = q.policy(x)
            if not deferred or not adaptive:
                worst[0] = max(worst[0], abs(v-ref).max())
            else:
                worst[0] = max(worst[0], abs(v[-1]-ref[-1]))
            # Every homogeneous supporting plane touches at the origin.
            worst[1] = max(worst[1], abs(grad @ x-v).max())
            d = rng.normal(size=len(x))*.02
            fd = (q.policy(x+1.e-5*d)[0]-q.policy(x-1.e-5*d)[0])/2.e-5
            worst[2] = max(worst[2], abs(fd-grad @ d).max())
            g = rng.normal(size=len(x))
            y, record = q.price(g)
            worst[3] = max(worst[3], (q.policy(y)[0]-grad @ y).max())
            standard = np.full(4, 0.)
            for i in range(4):
                signal = (person[law.parent] == i).astype(float)
                values = np.zeros(len(signal))
                for k in np.flatnonzero(signal):
                    a = np.zeros(len(signal))
                    a[k] = 1./equal[law.parent[k]]
                    values[k] = q.moments(a) @ g
                standard[i] = law.maximize(values)[0]["value"]
            direct = max(np.array(s) @ standard for s in set(permutations((.5, .5, 1.5, 1.5))))
            worst[4] = max(worst[4], abs(direct-record["value"]))
    for n in (1, 3, 5, 7):
        x = rng.normal(size=n)
        d = tilt(x, .5)
        possible = [.5]*(n//2)+[1.]+[1.5]*(n//2)
        worst[5] = max(worst[5], abs(d @ x-max(np.array(v) @ x for v in set(permutations(possible)))))
    # A constant delivered lottery always scored on the same deadline. Immediate scoring can be gamed.
    frozen_scores = np.tile(np.exp(-ETA*np.array([0., 1.])), (len(law.index)//2, 1)).ravel()
    common = [np.repeat(frozen_scores[:, None], 4, 1)]
    for deferred in (True, False):
        q = Calendar(law, history, common, person, deferred)
        val = q.policy(q.moments(law.means))[0]
        if deferred:
            worst[6] = np.ptp(val)
        else:
            require(val[0] < val[-1]-1.e-5, "incentive from evaluation clock alone")
            incentive = float(np.log(val[-1]/val[0])/ETA)
    # Some histories need not occur in a single held-out person's data.
    one = Coupling(np.ones((4, 3, 2)), np.full(4, .25))
    q = Calendar(one, history[:4], [np.full((32, 4), .82)], np.zeros(4), True)
    result = q.solve()
    require(abs(result["upper"]-.82) < 1.e-10, "missing histories")
    require(worst.max() < 1.e-8, "reference")
    print(worst, incentive)


if __name__ == "__main__":
    run()
