"""Additional leave-group-out retraining and an upper bound for static readers."""

import argparse
import json
from pathlib import Path

import numpy as np

from model import ETA, WIDTH, evidence, infer_map, select, train
from run import ALL, checked, data


def decode(outputs, reference):
    # Independent from the matrix inner product implementation in run.py.
    scores = []
    for m, (y, r) in enumerate(zip(outputs, reference, strict=True)):
        if m:
            errors = [np.mean(np.square(y-z), axis=-1) for z in r]
        else:
            logs = np.log(y.reshape(-1, 4, 8))
            errors = [-logs[:, np.arange(4), z].mean(-1)
                      for z in r.reshape(-1, 4, 8).argmax(-1)]
        scores.append(np.array(errors).argmin(0))
    return np.stack(scores, axis=1)


def group_retrain(x, y, ids, reference):
    result = []
    for pair in np.unique(ids // 4):
        held = ids // 4 == pair
        # Original four missing combinations stay absent. Hold out four more.
        fitted = train([v[~held] for v in x], [v[~held] for v in y], ids[~held])
        outputs, _ = infer_map([v[held] for v in x], fitted, ALL)
        correct = (decode(outputs, reference) == ids[held, None]).all(-1)
        result.append([int(pair), int(correct.sum()), int(held.sum())])
    return result


def static_bound(x, ids, reference, model, active):
    # Confirm joint rendering is one-to-one on every fitted state before scoring
    # static alternatives by MAP id instead of rematerializing every output.
    recovered = decode(model[1], reference)
    np.testing.assert_array_equal(recovered, np.repeat(np.arange(64)[:, None], 4, axis=1))
    live = np.stack([v.any(1) for v in x], axis=1)
    obs_mask = live @ (1 << np.arange(4))
    choices = (np.arange(16)[:, None] >> np.arange(4)) & 1
    likelihoods = []
    for m in range(4):
        values = np.zeros((len(ids), 64))
        have = live[:, m]
        values[have] = evidence(x[m][have], model[1][m], model[2][m])
        likelihoods.append(values)
    states = np.einsum('am,mnz->anz', choices, np.stack(likelihoods)).argmax(-1)
    ok = states == ids
    units = (choices * WIDTH) @ live.T / 32
    outputs, paid = infer_map(x, model, active)
    dynamic_ok = (decode(outputs, reference) == ids[:, None]).all(1)
    rows = []
    for price in (0, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02):
        loss = np.exp(-ETA * (ok - price * units))
        # Retrospective upper envelope for this data, independently for every
        # availability mask. Exposure to held-out truth only helps this comparator.
        pooled = sum(loss[:, obs_mask == v].sum(1).min() for v in np.unique(obs_mask))
        dynamic_risk = np.exp(-ETA * (dynamic_ok - price * (paid @ WIDTH) / 32))
        upper = -np.log(pooled / len(ids)) / ETA
        candidate = -np.log(dynamic_risk.mean()) / ETA
        rows.append({'price': price, 'oracle_static': upper, 'active': candidate,
                     'active_minus_oracle': candidate - upper})
    return rows


def audit(folder):
    read = checked(folder)
    x, y, ids = data(read('data_train.npz'))
    v, _, target = data(read('data_select.npz'))
    model = train(x, y, ids)
    active = select(v, target, model)['active'][0]
    labels = read('semantic_templates.npz')
    reference = [labels[f'template_{i}'].astype(float) for i in range(4)]
    groups = group_retrain(x, y, ids, reference)
    result = {'leave_group_out': groups, 'joint': sum(v[1] for v in groups),
              'n': len(ids), 'policy': active}
    for split in ('test', 'ood'):
        inputs, _, ids = data(read(f'data_{split}.npz'))
        result[split] = static_bound(inputs, ids, reference, model, active)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    print(json.dumps(audit(parser.parse_args().folder), indent=2, allow_nan=False))
