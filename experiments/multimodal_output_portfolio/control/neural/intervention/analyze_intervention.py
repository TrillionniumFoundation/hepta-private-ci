#!/usr/bin/env python3
"""Independent NumPy audit of retained held-weight intervention tables."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import numpy as np

PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
CONTEXTS = ('initial_only', 'latest')
ACTION_MAC = [3504, 3504, 3600, 5328]
MIXED = [i for i, p in enumerate(PATHS) if len(p) == 2 and p[0] != p[1]]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def decode_metrics(ids, target):
    return dict(factor_accuracy=(ids == target[:, None]).mean(0).tolist(),
                all_four_agree=float((ids == ids[:, :1]).all(1).mean()),
                all_four_correct=float((ids == target[:, None]).all(1).mean()))


def reference_losses(pred, target):
    logits = pred[0].reshape(-1, 4, 8).astype(float)
    centered = logits - logits.max(-1, keepdims=True)
    log_probs = centered - np.log(np.exp(centered).sum(-1, keepdims=True))
    labels = target[0].reshape(4, 8).argmax(-1)
    ce = -np.stack([log_probs[:, j, labels[j]] for j in range(4)], 1).mean(1)/math.log(8)
    return np.stack([ce] + [np.square(pred[m].astype(float)-target[m]).mean(1)/(1 if m == 1 else .25)
                           for m in range(1, 4)], 1)


def main(args):
    root = Path(args.results)
    report = json.loads((root/'result.json').read_text())
    manifest = json.loads((root/'artifact-manifest.json').read_text())
    checked = []
    for row in manifest['files']:
        path = root/row['path']
        assert path.parent == root and path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
        checked.append(row['path'])
    assert report['complete'] and len(report['runs']) == 12
    assert report['protocol'] == 'cross-modal-intervention-v1'
    assert report['contexts'] == list(CONTEXTS) and report['paths'] == [list(p) for p in PATHS]
    assert report['data'] == {'iid': [910611, 512], 'ood': [910612, 512]}
    assert sha(root/'request_tables.npz') == report['tables_sha256']
    tables = np.load(root/'request_tables.npz', allow_pickle=False)
    for name in tables.files:
        assert np.isfinite(tables[name]).all(), name
    answer = dict(schema='hepta-cross-modal-intervention-independent-audit-v1',
                  result_sha256=sha(root/'result.json'), manifest_sha256=sha(root/'artifact-manifest.json'),
                  tables_sha256=report['tables_sha256'], manifest_members_verified=checked,
                  source_device=report['device'], source_elapsed_seconds=report['elapsed_seconds'],
                  rows=[], groups=[], total_measured_forward_dense_macs=0,
                  loss_utility_checks=0, invariant_scalar_checks=0, preview_loss_max_error=0.,
                  utility_max_error=0., positive_training_or_selection_claim=False)
    identities = {(r['seed'], r['mode'], r['training_arm']) for r in report['runs']}
    assert identities == set(itertools.product((11, 23, 37), ('hepta', 'ordinary'), CONTEXTS))
    for run in report['runs']:
        seed, mode, arm = run['seed'], run['mode'], run['training_arm']
        forward_total = 0
        for split in ('iid', 'ood'):
            stem = f'{seed}_{mode}_{arm}_{split}'
            target = tables[split+'_target_factor']
            n = len(target)
            labels = tables[split+'_target_0'].reshape(n, 4, 8).argmax(-1)
            assert np.array_equal(target, labels[:, 0]*16+labels[:, 1]*4+labels[:, 2])
            assert np.all(((labels[:, 0] == 3) & (labels[:, 1] == 3)) == (split == 'ood'))
            values, factors = {}, {}
            path_rows = [dict(path=list(p)) for p in PATHS]
            for context, execution in zip(CONTEXTS, run['splits'][split]['execution']):
                expected = n*(10368+5*sum(ACTION_MAC))
                assert execution['forward_dense_macs'] == expected and execution['training_dense_macs'] == 0
                forward_total += expected
                loss = tables[f'{stem}_{context}_loss'].astype(float)
                u = tables[f'{stem}_{context}_utility'].astype(float)
                ids = tables[f'{stem}_{context}_factor']
                assert loss.shape == (21, n, 4) and u.shape == (21, n) and ids.shape == (21, n, 4)
                assert np.all(loss >= 0) and np.all((u >= 0) & (u <= 1)) and np.all(ids < 64)
                q = np.exp(-loss)
                error = float(np.max(np.abs(u-(.55*q.mean(2)+.45*q.prod(2)))))
                assert error <= 4e-7, error
                answer['utility_max_error'] = max(answer['utility_max_error'], error)
                answer['loss_utility_checks'] += int(u.size)
                predictions = [tables[f'{stem}_{context}_example0_prediction_{m}'] for m in range(4)]
                preview_error = float(np.max(np.abs(reference_losses(predictions, [tables[f'{split}_target_{m}'][0] for m in range(4)])-loss[:, 0])))
                assert preview_error <= 2e-6, preview_error
                answer['preview_loss_max_error'] = max(answer['preview_loss_max_error'], preview_error)
                values[context], factors[context] = u, ids
                for i, p in enumerate(PATHS):
                    cost = 10368+sum(ACTION_MAC[m] for m in p)
                    path_rows[i][context] = dict(mean_utility=float(u[i].mean()),
                        mean_net=float(u[i].mean()-(.01/18336)*cost), dense_mac=cost,
                        loss=loss[i].mean(0).tolist(), **decode_metrics(ids[i], target))
            linf = tables[f'{stem}_output_linf']
            assert linf.shape == (21, n, 4) and np.all(linf >= 0)
            changed = 0
            for i, p in enumerate(PATHS):
                zero_columns = [m for m in range(4) if not (len(p) == 2 and p[0] != p[1] and m == p[1])]
                assert not linf[i, :, zero_columns].any()
                answer['invariant_scalar_checks'] += n*len(zero_columns)
                if i not in MIXED:
                    assert np.array_equal(values['initial_only'][i], values['latest'][i])
                    assert np.array_equal(factors['initial_only'][i], factors['latest'][i])
                delta = values['latest'][i]-values['initial_only'][i]
                path_rows[i]['utility_difference'] = float(delta.mean())
                path_rows[i]['changed_requests'] = int((linf[i].max(1) > 0).sum())
                path_rows[i]['maximum_output_difference'] = float(linf[i].max())
                path_rows[i]['factor_changed_requests'] = int((factors['latest'][i] != factors['initial_only'][i]).any(1).sum())
                changed += path_rows[i]['changed_requests']
            assert int(np.count_nonzero(linf)) == run['splits'][split]['actual_nonzero_values']
            per_request_delta = (values['latest'][MIXED]-values['initial_only'][MIXED]).mean(0)
            primary = float(per_request_delta.mean())
            # 24 predeclared fixed-model/split contrasts, conditional on frozen models.
            radius = 2*math.sqrt(math.log(2*24/.05)/(2*n))
            correctness_delta = []
            agreement_delta = []
            modality_delta = []
            for i in MIXED:
                old = decode_metrics(factors['initial_only'][i], target)
                new = decode_metrics(factors['latest'][i], target)
                correctness_delta.append(new['all_four_correct']-old['all_four_correct'])
                agreement_delta.append(new['all_four_agree']-old['all_four_agree'])
                modality_delta.append(np.array(new['factor_accuracy'])-np.array(old['factor_accuracy']))
            nontext = [i for i in MIXED if PATHS[i][1] != 0]
            answer['rows'].append(dict(seed=seed, mode=mode, training_arm=arm, split=split,
                primary_mixed_utility_delta=primary,
                primary_95pct_simultaneous_hoeffding_interval=[max(-1., primary-radius), min(1., primary+radius)],
                nontext_second_action_utility_delta=float((values['latest'][nontext]-values['initial_only'][nontext]).mean()),
                all_four_agreement_delta=float(np.mean(agreement_delta)),
                all_four_correct_delta=float(np.mean(correctness_delta)),
                per_modality_factor_accuracy_delta=np.mean(modality_delta, axis=0).tolist(),
                changed_path_requests=changed, path_requests=21*n, paths=path_rows))
        assert forward_total == run['meter_final']['forward_dense_macs']
        answer['total_measured_forward_dense_macs'] += forward_total
    for mode, arm, split in itertools.product(('hepta', 'ordinary'), CONTEXTS, ('iid', 'ood')):
        rows = [r for r in answer['rows'] if (r['mode'], r['training_arm'], r['split']) == (mode, arm, split)]
        answer['groups'].append(dict(mode=mode, training_arm=arm, split=split, seeds=[r['seed'] for r in rows],
            primary_seed_deltas=[r['primary_mixed_utility_delta'] for r in rows],
            mean_primary_delta=float(np.mean([r['primary_mixed_utility_delta'] for r in rows])),
            mean_all_four_correct_delta=float(np.mean([r['all_four_correct_delta'] for r in rows])),
            mean_all_four_agreement_delta=float(np.mean([r['all_four_agreement_delta'] for r in rows]))))
    answer['scope'] = ('All raw U/loss/categorical tables and mechanism zero patterns audited. '
        'Request-zero reconstruction recomputed independently; all other forward predictions and all factor decoder '
        'argmins are not independently rerun. Hoeffding intervals condition on each frozen model and iid noisy requests; '
        'shared requests and repeated factors do not create independent trained models. No causal retraining claim.')
    Path(args.output).write_text(json.dumps(answer, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: answer[k] for k in ('manifest_members_verified', 'loss_utility_checks', 'invariant_scalar_checks', 'total_measured_forward_dense_macs', 'utility_max_error', 'preview_loss_max_error')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', required=True)
    parser.add_argument('--output', required=True)
    main(parser.parse_args())
