"""Independent conditional and constant-risk values, missing branches and very large penalties."""
import numpy as np
from scipy.special import logsumexp
from audience_transport import Coupling
from av_opt import ETA
from clock_game import Calendar
from exit_tree import propose
from rav_metric import certainty, evaluate
from resource_opt import require


def run():
    rng = np.random.default_rng(418712)
    hist = (np.arange(48) % 16)[:, None] >> np.arange(3, -1, -1)
    ids = np.repeat(np.arange(3), 16)
    w = np.full(len(ids), 1./len(ids))
    law = Coupling(np.ones((len(w), 3, 1)), w)
    reward = rng.uniform(-2., .8, (len(ids), 3, 4))
    runs = [np.exp(-ETA*y) for y in reward.transpose(1, 0, 2)]
    base = Calendar(law, hist, runs, ids, True)
    exact = -np.log(base.policy(base.moments(law.means))[0])/ETA
    errors = []
    for k in [0, 1, 27, 80, 92, 189, 352, 675]+rng.integers(0, 676, 36).tolist():
        intended = propose(hist, k)
        v, actors = evaluate(hist, w, ids, [dict(value=y) for y in reward.transpose(1, 0, 2)], intended)
        errors.append(abs(v["ce"]-exact[k]))
        d = np.minimum(intended[:, None], np.arange(4))
        q = np.take_along_axis(reward, d[:, None], 2)
        errors.append(abs(certainty(hist, w, q, False)+(logsumexp(-ETA*q)-np.log(q.size))/ETA))
        errors.append(abs(certainty(hist, w, q-5000.)-v["ce"]+5000.))
    require(abs(certainty(hist[:1], np.ones(1), np.full((1, 3, 4), -6000.))+6000.) < 1.e-9,
            "empty branches")
    require(max(errors) < 1.e-9, "log-domain agreement")
    print(len(errors), max(errors))


if __name__ == "__main__":
    run()
