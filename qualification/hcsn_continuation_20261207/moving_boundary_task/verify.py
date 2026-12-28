"""Read-only artifact, selection and prediction verification; never refits."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from common import CONDS, POPULATIONS, RIDGES, SEEDS, check_seal, digest, sources, write_json
from model import ARMS, TRAINABLE, initialize


def require(value, message):
    if not value:
        raise ArithmeticError(message)


def close(left, right, message, atol=1e-11):
    require(bool(np.allclose(left, right, rtol=1e-10, atol=atol)), message)


def verify(output):
    began = time.perf_counter()
    check_seal(output)
    candidate_seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    fit = json.loads((output/'FIT.json').read_text())
    evaluation = json.loads((output/'EVALUATION.json').read_text())
    require(candidate_seal['source_sha256'] == sources(), 'source mismatch')
    require(candidate_seal['fit_sha256'] == digest(output/'FIT.json'), 'fit seal mismatch')
    require(candidate_seal['qualification_sha256'] == digest(output/'QUALIFICATION.json'), 'qualification mismatch')
    require(evaluation['candidate_seal_sha256'] == digest(output/'CANDIDATES_SEAL.json'), 'evaluation seal mismatch')
    for name, sha in {**candidate_seal['candidate_sha256'], **candidate_seal['data_sha256'],
                      **evaluation['artifact_sha256']}.items():
        require(digest(output/name) == sha, 'artifact mismatch: '+name)
    successful = [r for r in fit['records'] if r['status'] == 'complete']
    require(len(fit['records']) == 6, 'six attempts must be accounted for')
    candidate_checks, cache = [], {}
    for record in successful:
        arm, seed = record['arm'], record['seed']
        archive = np.load(output/record['artifact'], allow_pickle=False)
        data = np.load(output/f'data_{seed}.npz', allow_pickle=False)
        y, yv = data['train_y'], data['validation_y']
        center, scale = archive['initial_center'], archive['initial_scale']
        close(center, archive['initial_train_features'].mean(0), 'normalization center')
        close(scale, np.maximum(archive['initial_train_features'].std(0), .001), 'normalization scale')
        z, zv = ((archive['initial_'+s+'_features']-center)/scale for s in ('train', 'validation'))
        weights = archive['frozen_grid_weights']
        close(z@weights[:, :-1].T+weights[:, -1], archive['frozen_grid_train_prediction'].T, 'all frozen training predictions')
        close(zv@weights[:, :-1].T+weights[:, -1], archive['frozen_grid_validation_prediction'].T, 'all frozen validation predictions')
        grid_mse = np.mean((archive['frozen_grid_validation_prediction']-yv)**2, axis=1)
        index = int(np.argmin(grid_mse))
        require(index == record['frozen_ridge_index'], 'frozen validation selection')
        close(archive['frozen_readout'], weights[index, :-1], 'frozen selected readout')
        close(archive['frozen_offset'], weights[index, -1:], 'frozen selected offset')
        checkpoint_mse = np.mean((archive['checkpoint_validation_prediction']-yv)**2, axis=1)
        best = int(np.argmin(checkpoint_mse))
        epoch = int(archive['checkpoint_epochs'][best])
        require(epoch == record['selected_epoch'], 'joint validation selection')
        close(checkpoint_mse[best], record['selected_validation_mse'], 'joint selected MSE')
        for key in initialize(seed):
            require(np.array_equal(archive['selected_'+key], archive['checkpoint_parameter_'+key][best]), 'selected checkpoint identity '+key)
        require(archive['training_prediction_before_step'].shape == (80, 128), 'all training steps preserved')
        require(archive['checkpoint_validation_prediction'].shape == (9, 64), 'all validation candidates preserved')
        require(archive['parameter_block_gradient_norms'].shape == (80, 10), 'all gradient blocks preserved')
        final_deltas = {k: float(np.linalg.norm(archive['final_'+k]-archive['initial_'+k])) for k in TRAINABLE}
        selected_deltas = {k: float(np.linalg.norm(archive['selected_'+k]-archive['initial_'+k])) for k in TRAINABLE}
        for key in TRAINABLE:
            close(final_deltas[key], record['parameter_delta_l2']['final'][key], 'final delta '+key)
            close(selected_deltas[key], record['parameter_delta_l2']['selected'][key], 'selected delta '+key)
        initial = initialize(seed)
        for key in TRAINABLE[:-2]:
            require(np.array_equal(archive['frozen_'+key], initial[key]), 'frozen hidden parameters changed')
        candidate_checks.append({'seed': seed, 'arm': arm, 'selected_epoch': epoch,
            'frozen_ridge': RIDGES[index], 'all_eight_hidden_blocks_updated_by_epoch_80': all(final_deltas[k] > 1e-12 for k in TRAINABLE[:-2]),
            'selected_hidden_training_used': any(selected_deltas[k] > 1e-12 for k in TRAINABLE[:-2]),
            'final_hidden_delta_l2': float(np.linalg.norm([final_deltas[k] for k in TRAINABLE[:-2]])),
            'mass_error': record['mass_error']})
        cache[seed, arm] = {k: archive[k].copy() for k in archive.files}
        archive.close()
        data.close()
    expected = {(pop, r['seed'], r['arm'], variant, cond) for pop in POPULATIONS
                for r in successful for variant in ('selected', 'frozen') for cond in CONDS}
    actual = {(r['population'], r['seed'], r['arm'], r['variant'], r['condition']) for r in evaluation['rows']}
    require(actual == expected and len(actual) == len(evaluation['rows']), 'complete unique evaluation matrix')
    maximum_head_error, maximum_mse_error, population_checks = 0., 0., []
    for pop in POPULATIONS:
        data = np.load(output/f'population_{pop}.npz', allow_pickle=False)
        x, y = data['id_x'], data['id_y']
        a, b, query = x[:, 0, 0], x[:, :, 2].sum(1)/4, x[:, -1, 4]
        require(np.array_equal(y, np.where(query < 0, a, b)), 'base target semantics')
        require(np.array_equal(data['amplitude_y'], 1.5*y), 'scaled amplitude target')
        for condition in ('timing', 'noise', 'half_step', 'quarter_step'):
            require(np.array_equal(data[condition+'_y'], y), 'condition changes target: '+condition)
        for condition, repeat in (('half_step', 2), ('quarter_step', 4)):
            require(np.array_equal(data[condition+'_x'], np.repeat(x, repeat, axis=1)), 'clock changed waveform')
        for r in successful:
            seed, arm = r['seed'], r['arm']
            predictions = np.load(output/f'predictions_{pop}_{seed}_{arm}.npz', allow_pickle=False)
            archive = cache[seed, arm]
            for variant in ('selected', 'frozen'):
                for condition in CONDS:
                    key = variant+'_'+condition
                    prediction, target = predictions[key+'_prediction'], data[condition+'_y']
                    features = predictions[key+'_features']
                    replay = ((features-archive[variant+'_center'])/archive[variant+'_scale'])@archive[variant+'_readout']+archive[variant+'_offset'][0]
                    head_error = float(abs(replay-prediction).max())
                    require(head_error < 1e-10, 'readout does not replay')
                    maximum_head_error = max(maximum_head_error, head_error)
                    measured = float(np.mean((prediction-target)**2))
                    row = next(row for row in evaluation['rows'] if (row['population'], row['seed'], row['arm'], row['variant'], row['condition']) == (pop, seed, arm, variant, condition))
                    close(measured, row['mse'], 'MSE differs from prediction archive')
                    maximum_mse_error = max(maximum_mse_error, abs(measured-row['mse']))
                    require(row['mass_error'] < 1e-9 and row['minimum_state'] >= -1e-13, 'population state invariant')
            predictions.close()
        population_checks.append({'seed': pop, 'episodes': len(y), 'targets_and_clock_views_consistent': True})
        data.close()
    result = {'passed': True, 'candidate_seal_sha256': digest(output/'CANDIDATES_SEAL.json'),
              'evaluation_sha256': digest(output/'EVALUATION.json'), 'verifier_sha256': digest(Path(__file__)),
              'successful_candidates': len(successful), 'failed_attempts': len(fit['records'])-len(successful),
              'inference_rows_verified': len(actual), 'candidate_checks': candidate_checks,
              'population_checks': population_checks, 'maximum_head_replay_error': maximum_head_error,
              'maximum_mse_error': maximum_mse_error, 'source_and_artifact_seals_verified': True,
              'new_training_or_population_generation': False,
              'scope': 'Artifact consistency and head replay; all-coordinate numerical adjoints are separately qualified. This verifier does not independently solve the hidden dynamics.',
              'seconds': time.perf_counter()-began}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise FileExistsError('verification report exists')
    value = verify(args.output)
    write_json(args.report, value)
    print(json.dumps(value, indent=2, allow_nan=False))
