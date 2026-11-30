"""Reproduce conditional one-step firing bounds on moment-matched HCSN states."""
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.optimize import linprog
from scipy.special import exprel, log_ndtr, ndtr

from pricing import Contract, Prices


HERE = Path(__file__).resolve().parent
DT = 0.25
SIGMA = 0.23
PROBES = [-0.75, -0.375, -0.125, 0.125, 0.375, 0.75]


def basis(atoms):
    contract = Contract()
    quotes = Prices(contract)
    low, high = [Prices(replace(contract, principal=contract.principal * factor))
                 for factor in (0.72, 1.28)]
    wall_gain = (high.boundary - low.boundary) / (2 * quotes.boundary)
    x = np.linspace(0.015, 1.30, atoms)
    equity = np.array([quotes.equity(float(v)) for v in x])
    put = quotes.boundary / quotes.gamma * np.exp(-quotes.gamma * x)
    credit = np.array([quotes.credit_loss(float(v)) for v in x])
    rows = np.vstack([np.ones_like(x), x, equity, put])
    return rows, credit, wall_gain, quotes


def drift(signal, rows, wall_gain, law):
    _, center, equity, put = rows.mean(axis=1)
    gain = np.logaddexp(0, -1.5)
    return (law.mu - 0.7 * signal + gain * np.tanh(equity / 20) * (0.30 - center)
            - gain * np.tanh(put / 20) - np.log1p(wall_gain * signal) / DT)


def hitting_vector(x, mu, transport):
    if transport == 'absorbed_brownian':
        width = SIGMA * np.sqrt(DT)
        return (ndtr((-x - mu * DT) / width)
                + np.exp(-2 * mu * x / SIGMA ** 2 + log_ndtr((-x + mu * DT) / width)))
    diffusivity = SIGMA ** 2 / 2
    steps = np.diff(x)
    volumes = np.diff(np.r_[0., (x[1:] + x[:-1]) / 2, x[-1] + steps[-1] / 2])
    left_dist = np.r_[x[0], steps]
    left = diffusivity / (volumes * left_dist * exprel(mu * left_dist / diffusivity))
    right = diffusivity / (volumes[:-1] * steps * exprel(-mu * steps / diffusivity))
    generator = np.diag(left, -1) + np.diag(np.r_[0., right], 1)
    generator -= np.diag(generator.sum(axis=1))
    transition = expm(DT * generator)
    assert np.max(np.abs(transition.sum(axis=1) - 1)) < 1e-12
    return transition[1:, 0]


def extremum(objective, matrix, target):
    result = linprog(objective, A_eq=matrix, b_eq=target, bounds=(0, None),
                     options={'primal_feasibility_tolerance': 1e-10,
                              'dual_feasibility_tolerance': 1e-10}, method='highs')
    if not result.success:
        raise RuntimeError(result.message)
    dual = result.eqlin.marginals
    # Repair the first (unit mass) multiplier to enforce all dual inequalities.
    dual = dual.copy()
    dual[0] -= max(0., float((matrix.T @ dual - objective).max())) + 3e-12
    gap = result.fun - target @ dual
    assert -1e-10 <= gap < 3e-8 and np.linalg.norm(matrix @ result.x - target, np.inf) < 2e-9
    return result.x, float(gap)


def extrema(matrix, hit, witness):
    # Row scaling preserves the constraints, reduces numerical sensitivity.
    scaled = matrix / np.max(np.abs(matrix), axis=1, keepdims=True)
    # Center each nonconstant row and use an orthonormal basis of its span.
    # Keep the mass row explicit so the dual feasibility repair stays exact.
    centered = scaled[1:] - scaled[1:].mean(axis=1, keepdims=True)
    _, singular, vectors = np.linalg.svd(centered, full_matrices=False)
    keep = singular > singular[0] * max(centered.shape) * np.finfo(float).eps
    scaled = np.vstack([scaled[0], vectors[keep]])
    mean = scaled.mean(1)
    lower, lower_gap = extremum(hit, scaled, mean)
    upper, upper_gap = extremum(-hit, scaled, mean)
    discrepancy = float(np.max(np.abs(matrix @ (upper - lower))))
    width = float(hit @ (upper - lower))
    assert discrepancy < 1e-6 and width >= -1e-8
    out = dict(min_firing=float(hit @ lower), max_firing=float(hit @ upper),
               width=max(0., width), moment_max_error=discrepancy,
               lower_duality_gap=lower_gap, upper_duality_gap=upper_gap,
               rank=int(np.linalg.matrix_rank(scaled)))
    if witness:
        out.update(lower_population=lower.tolist(), upper_population=upper.tolist())
    return out


def main():
    raw = (HERE / 'pricing.py').read_bytes()
    blob = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
    assert blob == 'c407196927e11ff15553b10728513c19506ff678'
    protocol = hashlib.sha256((HERE / 'PROTOCOL.md').read_bytes()).hexdigest()
    assert protocol == '4d0a2f432661cd8d8d8e004137c89d2622f882948848f37c672c587a2a0a0139'
    cases = []
    for atoms in (4, 6, 12, 24):
        basic, credit, wall_gain, law = basis(atoms)
        for transport in ('absorbed_brownian', 'finite_volume'):
            def hit(signal):
                mu = drift(signal, basic, wall_gain, law)
                return hitting_vector(basic[1], mu, transport)
            constraints = {'two_prices': basic,
                           'plus_credit': np.vstack([basic, credit]),
                           'plus_one_response': np.vstack([basic, hit(0)]),
                           'plus_three_responses': np.vstack([basic, *map(hit, [-.5, 0., .5])])}
            for name, matrix in constraints.items():
                for signal in [0.] + PROBES:
                    result = extrema(matrix, hit(signal), signal == 0 and name == 'two_prices')
                    cases.append(dict(atoms=atoms, transport=transport, summary=name, signal=signal,
                                      drift=drift(signal, basic, wall_gain, law), **result))
    out = dict(pricing_git_blob=blob, protocol_sha256=protocol, numpy=np.__version__,
               scipy=scipy.__version__, cases=cases)
    (HERE / 'results.json').write_text(json.dumps(out, indent=2, allow_nan=False) + '\n')
    for case in cases:
        if case['summary'] == 'two_prices' and case['signal'] == 0:
            print(case['atoms'], case['transport'], case['min_firing'], case['max_firing'], case['width'])
    for n in ('two_prices','plus_credit','plus_one_response','plus_three_responses'):
        widths = [r['width'] for r in cases if r['atoms'] == 12 and r['summary'] == n
                  and r['transport'] == 'finite_volume' and r['signal'] in PROBES]
        print(n, np.array(widths).round(8))


if __name__ == '__main__':
    main()
