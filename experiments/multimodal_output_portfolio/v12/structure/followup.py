"""Post-discovery check with fresh draws and a value-based stopping rule."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax

from audit import decode
from model import ETA, PRICE, WIDTH, ce, cost, evidence, infer_map, select, train
from run import checked, data, sha


def bound(eta, price):
    if not (eta > 0 and 0 <= price <= 1):
        raise ValueError("expected positive eta and one-unit cost in [0,1]")
    return np.expm1(-eta * (1-price)) / np.expm1(-eta)


def fresh(reference, support, seed, shift):
    rng = np.random.default_rng(seed)
    ids = rng.choice(support, size=4096)
    lo, hi, miss = (.06, .60, .25) if shift else (.03, .45, .15)
    obs = []
    for table in reference:
        y = table[ids]
        eps = rng.normal(size=y.shape) * rng.uniform(lo, hi, size=(len(ids), 1))
        x = (y+eps) * (rng.random((len(ids), 1)) > miss)
        obs.append(x.astype(np.float32).astype(float))
    return obs, ids


def paired_resample(mask, static_risk, dynamic_risk):
    """Descriptive post-hoc bootstrap, reselecting each mask optimum in every draw."""
    # Collapse identical requests with respect to the measured endpoints.
    n = len(mask)
    cells, counts = np.unique(np.column_stack((mask, dynamic_risk, *static_risk)),
                              axis=0, return_counts=True)
    draws = np.random.default_rng(1708).multinomial(n, counts/n, size=4000)
    candidate = draws @ cells[:, 1]
    best = np.zeros(len(draws))
    for group in np.unique(mask):
        selected = cells[:, 0] == group
        best += (draws[:, selected] @ cells[selected, 2:]).min(1)
    return np.quantile(np.log(best/candidate) / ETA, [.025, .975]).tolist()


def evaluate(x, ids, reference, model, original):
    alive = np.stack([v.any(-1) for v in x], axis=1)
    mask = alive @ (1 << np.arange(4))
    values = []
    for m, have in enumerate(alive.T):
        amount = np.zeros((len(ids), 64))
        amount[have] = evidence(x[m][have], model[1][m], model[2][m])
        values.append(amount)

    # Compare ALL availability-only subset choices under the same frozen model.
    oracle = np.full(16, np.inf)
    static_risk = []
    for code in range(16):
        chosen = ((code >> np.arange(4)) & 1).astype(bool)
        score = np.zeros_like(values[0])
        for m in np.flatnonzero(chosen):
            score += values[m]
        hits = score.argmax(1) == ids
        units = cost(alive & chosen)
        risk = np.exp(-ETA * (hits - PRICE * units))
        static_risk.append(risk)
        oracle = np.minimum(oracle, np.bincount(mask, weights=risk, minlength=16))
    upper = -np.log(oracle.sum() / len(ids)) / ETA
    result = {'oracle_static': upper}
    order, threshold = original
    for name, level in [('full', 2.0), ('selected', threshold),
                        ('bound', bound(ETA, PRICE))]:
        paid = np.zeros_like(alive)
        score = np.zeros_like(values[0])
        active = np.ones(len(ids), dtype=bool)
        for m in order:
            rows = active & alive[:, m]
            paid[rows, m] = True
            score[rows] += values[m][rows]
            active[rows] = softmax(score[rows], axis=-1).max(1) < level
        hits = score.argmax(1) == ids
        value = ce(hits, cost(paid))
        actual, logged = infer_map([v[:128] for v in x], model, (order, level))
        np.testing.assert_array_equal(logged, paid[:128])
        np.testing.assert_array_equal(
            (decode(actual, reference) == ids[:128, None]).all(1), hits[:128])
        result[name] = {'correct': int(hits.sum()), 'CE': value, 'delta': value-upper,
                        'mean_features': float((paid @ WIDTH).mean())}
        if name == 'bound':
            risk = np.exp(-ETA * (hits - PRICE * cost(paid)))
            result[name]['posthoc_bootstrap_delta'] = paired_resample(mask, static_risk, risk)
    return result


def run(folder):
    read = checked(folder)
    x, y, ids = data(read('data_train.npz'))
    model = train(x, y, ids)
    select_x, _, select_id = data(read('data_select.npz'))
    original = select(select_x, select_id, model)['active'][0]
    result = {'design': sha(Path(__file__).with_name('FOLLOWUP.md')),
              'threshold': bound(ETA, PRICE), 'n_per_group': 4096}
    labels = read('semantic_templates.npz')
    reference = [labels[f'template_{i}'].astype(float) for i in range(4)]
    fitted = decode(model[1], reference)
    np.testing.assert_array_equal(fitted, np.repeat(np.arange(64)[:, None], 4, axis=1))
    seen = np.unique(ids)
    held = np.setdiff1d(np.arange(64), seen)
    for i, (name, support, shift) in enumerate([
        ('seen', seen, False), ('excluded', held, False),
        ('seen_shift', seen, True), ('excluded_shift', held, True)
    ]):
        obs, truth = fresh(reference, support, 143213+i, shift)
        result[name] = evaluate(obs, truth, reference, model, original)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    print(json.dumps(run(parser.parse_args().folder), indent=2, allow_nan=False))
