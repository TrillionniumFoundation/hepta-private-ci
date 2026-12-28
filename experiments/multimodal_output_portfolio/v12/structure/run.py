"""Train, freeze, and evaluate a structured output model on published traces."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from model import WIDTH, ETA, PRICE, ce, cost, losses, output_portfolio
from model import predict, render, select, train, utility


MANIFEST = '3b9006f5ec08ea1780c561d3ccbdd8dc370e8a319a1e07b785a5938085e3320c'
SOURCE = '7926896ab2d42d2070abda1d01a15ce7090387d6'
ALL = ((0, 1, 2, 3), 2.0)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(folder):
    manifest = folder / 'artifact-manifest.json'
    if sha(manifest) != MANIFEST:
        raise ValueError("wrong generator_repair archive")
    member = {item['path']: item['sha256'] for item in json.loads(
        manifest.read_text())['files']}

    def read(name, keys=None):
        file = folder / name
        if sha(file) != member[name]:
            raise ValueError("changed file " + name)
        with np.load(file, allow_pickle=False) as d:
            return {k: d[k] for k in (keys or d.files)}
    return read


def data(row):
    x = [row[f'input_{i}'].astype(float) for i in range(4)]
    y = [row[f'target_{i}'].astype(float) for i in range(4)]
    ids = row['factor_id'].astype(int)
    np.testing.assert_array_equal(ids, np.ravel_multi_index(row['factors'].T, (4, 4, 4)))
    return x, y, ids


def evaluate(outputs, reference, ids, paid):
    table = losses(outputs, reference)
    pred = table.argmin(-1)
    joint = (pred == ids[:, None]).all(1)
    u = utility(table)[np.arange(len(ids)), ids]
    units = cost(paid)
    return dict(
        joint_count=int(joint.sum()),
        per_head=(pred == ids[:, None]).mean(0).tolist(),
        agree=float((pred == pred[:, :1]).all(1).mean()),
        utility=float(u.mean()),
        CE_joint=ce(joint, units),
        CE_utility=ce(u, units),
        mean_features=float(units.mean()*32),
        mean_evidence_dot_macs=float(units.mean()*32*64),
        mean_observations=float(paid.sum(1).mean()),
        paid_per_head=paid.sum(0).tolist(),
    ), (joint, u, units)


def paired(left, right):
    """Descriptive paired interval conditional on the chosen model and task."""
    rng = np.random.default_rng(119)
    n = len(left[0])
    indices = rng.integers(n, size=(2000, n))

    def estimates(row):
        joint, u, units = row
        risk = np.exp(-ETA * (joint - PRICE * units))
        return [joint[indices].mean(1), units[indices].mean(1)*32,
                -np.log(risk[indices].mean(1))/ETA, u[indices].mean(1)]
    return {name: np.quantile(a-b, [.025, .975]).tolist()
            for name, a, b in zip(['joint', 'features', 'CE_joint', 'utility'],
                                  estimates(left), estimates(right), strict=True)}


def old_scores(read, split, ids):
    rows = {}
    for base in ['hepta', 'ordinary']:
        for arm in ['decoder_only', 'initial_full', 'initial_full_factor']:
            group = []
            for seed in [11, 23, 37]:
                name = f'heldout_{seed}_{base}_{arm}_{split}.npz'
                old = read(name, ['target_id', 'decoded_ids', 'all4correct', 'utility'])
                np.testing.assert_array_equal(old['target_id'], ids)
                joint = (old['decoded_ids'] == ids[:, None]).all(1)
                np.testing.assert_array_equal(old['all4correct'], joint)
                group.append([int(joint.sum()), float(old['utility'].astype(float).mean())])
            rows[f'{base}_{arm}'] = group
    return rows


def compare(x, ids, reference, model, raw, rules):
    heads, centers, noise = model
    result = {'n': len(ids), 'arms': {}}
    ledger = {}
    for name, policy in rules.items():
        prob, paid = predict(x, model, policy)
        hard, mean, joint, choice = output_portfolio(prob, model)
        result[name+'_combination_counts'] = np.bincount(
            choice @ (1 << np.arange(4)), minlength=16).tolist()
        for suffix, outputs in [('map', hard), ('mean', mean), ('portfolio', joint)]:
            key = name+'_'+suffix
            result['arms'][key], ledger[key] = evaluate(outputs, reference, ids, paid)

    # Privileged diagnostic replaces only likelihood centers, never the heads.
    for name, alternative, spectral in [
        ('raw_domain', raw, False), ('privileged_encoder', (heads, reference, noise), True)
    ]:
        prob, paid = predict(x, alternative, ALL)
        out = [render(h, prob.argmax(-1), m, spectral)
               for m, h in enumerate(alternative[0])]
        result['arms'][name], _ = evaluate(out, reference, ids, paid)
    for right in ['all_map', 'fixed_map']:
        result['active_map_minus_'+right] = paired(ledger['active_map'], ledger[right])
    result['active_portfolio_minus_active_map'] = paired(
        ledger['active_portfolio'], ledger['active_map'])
    return result


def run(folder):
    read = checked(folder)
    train_x, train_y, train_ids = data(read('data_train.npz'))
    select_x, _, select_ids = data(read('data_select.npz'))
    if len(np.unique(train_ids)) != 60:
        raise ValueError("expected 60 observed combinations")
    model = train(train_x, train_y, train_ids)
    raw = train(train_x, train_y, train_ids, spectral=False)
    chosen = select(select_x, select_ids, model)
    rules = {'all': ALL, **{key: pair[0] for key, pair in chosen.items()}}
    result = {'schema': 'trained-conditional-heads-v1', 'source': SOURCE,
              'manifest_sha256': MANIFEST, 'eta': ETA, 'price': PRICE,
              'feature_widths': WIDTH.tolist(), 'selection': chosen}
    # Freeze before consulting metrics, held-out rows or old model predictions.
    labels = read('semantic_templates.npz')
    reference = [labels[f'template_{i}'].astype(float) for i in range(4)]
    unseen = np.setdiff1d(np.arange(64), train_ids)
    result['unseen_head_max_error'] = [
        float(abs(z[unseen]-ref[unseen]).max())
        for z, ref in zip(model[1], reference, strict=True)]
    for split in ['test', 'ood']:
        x, _, ids = data(read(f'data_{split}.npz'))
        result[split] = compare(x, ids, reference, model, raw, rules)
        result[split]['published_joint_count_and_U'] = old_scores(read, split, ids)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path, help='path to neural/results/generator_repair')
    args = parser.parse_args()
    print(json.dumps(run(args.folder), indent=2, allow_nan=False))
