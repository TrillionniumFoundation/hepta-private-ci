"""Enumerate latent pressure, renewal indicators, and write histories."""

import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from renewal import RenewingPressure, sample, ROOT, SharedPressure


def enumerate_paths(model, w, kappa, alpha):
    n, steps, count = model.n, model.steps, len(model.nodes)
    evidence = np.zeros(n)
    fields = {name: np.zeros((n, steps)) for name in ["b", "bz", "ez", "ez2"]}
    hold = np.zeros((n, steps-1))
    mu = model.X @ w
    paths = 0
    for states in itertools.product(range(count), repeat=steps):
        z = model.nodes[np.array(states)]
        t = (mu+kappa*z)/model.tau
        p, q = ndtr(t), ndtr(-t)
        moment = model.tau*np.exp(-.5*t*t)/ROOT
        for retained in itertools.product([0, 1], repeat=steps-1):
            mass = model.weights[states[0]]
            for j, h in enumerate(retained, 1):
                mass *= alpha*(states[j] == states[j-1]) if h else (1-alpha)*model.weights[states[j]]
            if mass == 0:
                continue
            for bits in itertools.product([0, 1], repeat=steps):
                paths += 1
                last = max([0]+[j+1 for j, b in enumerate(bits) if b])
                good = model.match[:, last]
                factors = np.where(np.array(bits)[None, :], p, q)
                probability = mass*good*factors.prod(1)
                evidence += probability
                fields["ez"] += probability[:, None]*z
                fields["ez2"] += probability[:, None]*(z*z)
                hold += probability[:, None]*np.array(retained)
                for j in range(steps):
                    shift = (
                        mass*good*(2*bits[j]-1)*moment[:, j]
                        *np.delete(factors, j, axis=1).prod(1)
                    )
                    fields["b"][:, j] += shift
                    fields["bz"][:, j] += z[j]*shift
    return dict(
        {key: value/evidence[:, None] for key, value in fields.items()},
        hold=hold/evidence[:, None], evidence=evidence, enumerated_paths=paths,
    )


def audit():
    arcsine = []
    zero = np.zeros((1, 2, 1))
    symbols = np.array([[-1., 1., -1.]])
    for rho in [0., .25, .75]:
        for persistence in [0., .25, .6, 1.]:
            pressure = .25*np.sqrt(rho/(1-rho))
            ref = .25-persistence*np.arcsin(rho)/(2*np.pi)
            model2 = RenewingPressure((zero, symbols, np.ones(1)), nodes=128)
            found = model2.terms(np.zeros(1), pressure, persistence)["evidence"][0]
            arcsine.append(dict(rho=rho, alpha=persistence, exact=float(ref),
                                observed=float(found), error=float(abs(ref-found))))
    assert max(row["error"] for row in arcsine) < 3e-11
    rng = np.random.default_rng(2026122511)
    w, kappa, alpha = np.array([.11, -.16]), .23, .61
    data = sample(rng, 7, 3, w, kappa, alpha)
    model = RenewingPressure(data, nodes=3)
    observed = model.terms(w, kappa, alpha)
    exact = enumerate_paths(model, w, kappa, alpha)
    errors = {key: float(np.max(abs(observed[key]-exact[key])))
              for key in ["evidence", "b", "bz", "ez", "ez2", "hold"]}
    assert max(errors.values()) < 2e-12
    theta = np.r_[w, kappa, alpha]
    _, gradient = model.objective_gradient(w, kappa, alpha, True, True)
    finite = []
    for j in range(len(theta)):
        plus, minus = theta.copy(), theta.copy()
        plus[j] += 1e-5
        minus[j] -= 1e-5
        fp = model.objective_gradient(plus[:-2], plus[-2], plus[-1], True, True)[0]
        fm = model.objective_gradient(minus[:-2], minus[-2], minus[-1], True, True)[0]
        finite.append((fp-fm)/2e-5)
    derivative_error = float(np.max(abs(gradient-np.array(finite))))
    assert derivative_error < 2e-7
    frozen = SharedPressure(data, nodes=3)
    constant = model.terms(w, kappa, 1)
    reference = frozen.terms(w, kappa)
    static_errors = {key: float(np.max(abs(constant[key]-reference[key])))
                     for key in ["evidence", "b", "bz"]}
    fixed_em = model.em_step(w, kappa, 1)[0]
    static_errors["full_em"] = float(np.max(abs(
        fixed_em-frozen.em_step(w, kappa, mode="full")[0]
    )))
    assert max(static_errors.values()) < 3e-13
    independent = model.terms(w, kappa, 0)["evidence"]
    mu = model.X @ w
    probability = ndtr((mu[:, None, :]+kappa*model.nodes[None, :, None])/model.tau)
    averaged = (probability*model.weights[None, :, None]).sum(1)
    prefix = model.match[:, 0].copy()
    for j in range(model.steps):
        prefix = averaged[:, j]*model.match[:, j+1]+(1-averaged[:, j])*prefix
    independent_error = float(np.max(abs(independent-prefix)))
    assert independent_error < 3e-14
    monotonic = {}
    for learn_kappa, learn_alpha in [(False, False), (True, False), (False, True), (True, True)]:
        guess, pressure, persistence = w*.5, .17, .4
        values = [model.objective_gradient(guess, pressure, persistence, learn_kappa, learn_alpha)[0]]
        for _ in range(30):
            guess, pressure, persistence = model.em_step(
                guess, pressure, persistence, learn_kappa, learn_alpha
            )
            values.append(model.objective_gradient(
                guess, pressure, persistence, learn_kappa, learn_alpha
            )[0])
        increase = float(np.max(np.diff(values)))
        assert increase < 2e-10
        monotonic[str((learn_kappa, learn_alpha))] = dict(
            initial=values[0], final=values[-1], maximum_increase=increase,
            kappa=pressure, alpha=persistence,
        )
    rejected = 0
    for bad in [-.01, 1.01, np.nan, np.inf]:
        try:
            model.terms(w, kappa, bad)
        except ValueError:
            rejected += 1
    assert rejected == 4
    return dict(
        renewing_arcsine=arcsine, enumeration=errors,
        enumerated_paths=exact["enumerated_paths"],
        gradient_max_error=derivative_error, static_limit=static_errors,
        independent_limit_error=independent_error, em_monotonicity=monotonic,
        invalid_persistence_rejected=rejected,
        source_sha256={name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                       for name in ["renewal.py", "check.py"]},
        base_source_sha256=hashlib.sha256((Path(__file__).resolve().parent.parent/
            "correlated_credit_20261225"/"model.py").read_bytes()).hexdigest(),
        numpy=np.__version__,
    )


if __name__ == "__main__":
    result = audit()
    Path("CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2, allow_nan=False))
