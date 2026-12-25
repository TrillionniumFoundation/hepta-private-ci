"""Check the two contaminations by enumeration and compare all supports with direct repricing."""
import numpy as np
import torch
from cushion import Pool, profile, RATES, EPS, procedure
from exchange import Program
from filtered_data import opening
from resource_opt import require
from switching import normalize, DIM, UNIT
from switching_market import paths, Terms, Risk
from syntax_data import prepare
from test_filtered import fixture


def test_profile():
    rng = np.random.default_rng(99)
    d = rng.normal(size=(17, 5))
    groups = np.split(np.arange(17), [2, 7, 8])
    w = np.zeros(len(d))
    for ids in groups:
        w[ids] = 1./len(groups)/len(ids)
    for rho in RATES:
        z = profile(d, w, groups, rho)
        values = []
        for ids in groups:
            group = (1.-rho)*w
            group[ids] += rho/len(ids)
            for b in np.eye(len(d)):
                values.append(((1.-EPS)*group+EPS*b) @ d)
        require(np.max(abs(np.max(values, 0)-z["robust"])) < 1.e-12, "distribution")


def test_supports():
    torch.set_num_threads(1)
    d, _, _, design, _ = fixture()
    stats = prepare(d)
    base = opening(d["x"], stats["prior"])
    terms = []
    for seed in (17, 29):
        model = Program("leak", seed, stats, design)
        with torch.no_grad():
            model.feedback.weight.normal_(0., .17)
            model.calendar.normal_(0., .4)
        terms.append(Terms(d, design, base, *paths(model, d["x"], d["colors"])))
    m = Pool(Risk(d, design, terms))
    rng = np.random.default_rng(807)
    error = 0.
    for rho in RATES:
        for _ in range(8):
            x = normalize(rng.random(DIM), False)
            y = normalize(rng.random(DIM), False, UNIT)
            q, r = m.quotes(x, rho), m.quotes(y, rho)
            require(max(q.real+q.support @ (y-x)-r.real) < 1.e-10, "support")
            h = 1.e-5
            v = (m.quotes(x+h*(y-x), rho).real-m.quotes(x-h*(y-x), rho).real)/(2*h)
            error = max(error, max(abs(v-q.support @ (y-x))))
    require(error < 2.e-7, "directional")
    result = procedure(m, "fixture")
    print("directional", error, result["decision"])


if __name__ == "__main__":
    test_profile()
    test_supports()
