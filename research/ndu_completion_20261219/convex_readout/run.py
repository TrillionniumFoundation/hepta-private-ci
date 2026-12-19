"""Frozen 12-arm readout/conditioning study on the existing 8/8 EPIC bank."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import resource
import time
import numpy as np
import media
from solver import QuadraticReadout

HERE = Path(__file__).parent


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')


def identity(path, relative):
    raw = path.read_bytes()
    return {'path':str(path.relative_to(relative)), 'bytes':len(raw), 'sha256':media.sha(raw)}


def persist_payloads(directory, arm, outputs):
    rows = []
    for i, packet in enumerate(outputs):
        destination = directory/'payloads'/arm/f'{i:02}'
        destination.mkdir(parents=True)
        for mode, ext, raw in zip(media.MODES, media.EXTS, packet):
            path = destination/f'output.{mode}.{ext}'; path.write_bytes(raw)
            rows.append(identity(path, directory))
    return rows


def main(bank, out, commit):
    started, cpu_started = time.perf_counter(), time.process_time()
    assert re.fullmatch('[0-9a-f]{40}', commit)
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        assert os.environ.get(name) == '1', name
    source = json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    for name, entry in source['files'].items():
        raw = (HERE/name).read_bytes()
        assert len(raw) == entry['bytes'] and media.sha(raw) == entry['sha256'], name
    plan = json.loads((HERE/'PLAN.json').read_text())
    assert plan['features'] == ['constant', 'raw', 'centered']
    assert plan['forms'] == ['direct', 'residual']
    assert plan['objectives'] == ['mse', 'ndu']
    assert plan['lambda'] == 0.1 and plan['rho'] == 1.0
    packets, embeddings, inputs = media.load_inputs(bank)
    input_arrays = [media.arrays(row) for row in inputs]
    out.mkdir(parents=True, exist_ok=False)
    (out/'models').mkdir(); (out/'arms').mkdir()
    all_outputs, fit_records, payloads, models = {}, {}, [], []
    for feature_name in plan['features']:
        x, transform = media.design(embeddings, feature_name)
        for form in plan['forms']:
            residual = form == 'residual'
            blocks = media.training_blocks(bank, packets, input_arrays, residual)
            for objective in plan['objectives']:
                arm = f'{feature_name}_{form}_{objective}'
                problem = QuadraticReadout(x[media.TRAIN], blocks, plan['lambda'], plan['rho'])
                fitted = problem.fit(objective, plan['gap_tolerance'], plan['max_iterations'])
                predicted = problem.predict_blocks(fitted, x)
                outputs = [media.emitted(predicted, input_arrays, residual, i) for i in range(16)]
                all_outputs[arm] = outputs
                payloads += persist_payloads(out, arm, outputs)
                arrays = {f'block_{i:02}':b @ block.target
                          for i, (b, block) in enumerate(zip(fitted['b'], blocks))}
                arrays['training_features'] = x[media.TRAIN]
                arrays['feature_mean'] = np.array(transform['mean'])
                arrays['feature_scale'] = np.array(transform['scale'])
                arrays['feature_name'] = np.array(feature_name)
                arrays['residual_input_skip'] = np.array(residual)
                checkpoint = out/'models'/f'{arm}.npz'
                np.savez_compressed(checkpoint, **arrays)
                # Reopen the exported fixed model. No target is read for this replay.
                with np.load(checkpoint, allow_pickle=False) as saved:
                    if saved['feature_name'].item() == 'constant':
                        replay_x = np.ones((16, 1))
                    else:
                        state = (embeddings-saved['feature_mean'])/saved['feature_scale']
                        replay_x = np.concatenate([state, np.ones((16, 1))], axis=1)/np.sqrt(2)
                    cross = replay_x @ saved['training_features'].T
                    replayed = [cross @ saved[f'block_{i:02}'] for i in range(len(blocks))]
                    for i in (0, 8):
                        assert media.emitted(replayed, input_arrays,
                                             bool(saved['residual_input_skip']), i) == outputs[i]
                models.append(identity(checkpoint, out))
                fit_records[arm] = {
                    'fit':fitted['metadata'], 'training_surrogate_primal':fitted['primal'],
                    'training_surrogate_dual':fitted['dual'], 'ridge_penalty':fitted['penalty'],
                    'theta':fitted['theta'].tolist(), 'alpha':fitted['alpha'].tolist(),
                    'c':fitted['c'].tolist(), 'quadratic_loss_by_training_packet':fitted['losses'].tolist(),
                    'feature_dimension':x.shape[1], 'training_kernel_eigenvalues':np.linalg.eigvalsh(problem.kernel).tolist(),
                    'checkpoint_reload_emission_checks':2,
                    'training_target_indices':media.TRAIN,
                    'evaluation_targets_used_for_fit_or_feature_transform':False,
                    'trainable_encoder_parameters':0, 'autograd_or_backprop_calls':0}
                write_json(out/'arms'/f'{arm}.fit.json', fit_records[arm])
                print(json.dumps({'event':'readout_completed', 'arm':arm,
                                  'gap':fitted['gap'], 'stop':fitted['metadata']['stop']}), flush=True)
    # Baselines are fixed before evaluation labels are opened.
    all_outputs['input_copy'] = inputs
    wrong = list(range(16))
    for group in (media.TRAIN, media.EVAL):
        for j, i in enumerate(group): wrong[i] = group[(j+1) % len(group)]
    all_outputs['wrong_input_cycle'] = [inputs[i] for i in wrong]
    constant = [media.CODEC.emit(0, [112]+[256]*63)]
    for mode, dimension in ((1, 3072), (2, 16000), (3, 12288)):
        value = 0.0 if mode == 2 else 127/127.5-1
        constant.append(media.CODEC.emit(mode, [float(value)]*dimension))
    all_outputs['constant_p_gray127_silence'] = [constant for _ in range(16)]
    for arm in ('input_copy', 'wrong_input_cycle', 'constant_p_gray127_silence'):
        payloads += persist_payloads(out, arm, all_outputs[arm])
    write_json(out/'PREDICTIONS_FIXED_BEFORE_EVALUATION.json', {
        'source_commit':commit, 'models':models, 'payloads':payloads,
        'evaluation_targets_read_by_this_phase':False})
    # Train targets may be reopened for reporting; evaluation target bytes are
    # first opened after every trained model and every output has been fixed.
    targets = [[media.checked(bank, entry) for entry in p['targets']] for p in packets]
    summaries = {}
    for arm, outputs in all_outputs.items():
        scored = {split:media.quality_record(outputs, targets, indices)
                  for split, indices in (('train', media.TRAIN), ('eval', media.EVAL))}
        record = {'arm':arm, 'training':fit_records.get(arm), 'scores':scored}
        write_json(out/'arms'/f'{arm}.json', record)
        summaries[arm] = {split:{k:v for k,v in values.items()
                                if k not in ('cross_target_matrices', 'quality_by_packet')}
                          for split, values in scored.items()}
    for p in packets:
        media.checked(bank, p['embedding'])
        for entry in p['inputs']+p['targets']: media.checked(bank, entry)
    result = {'schema':'ndu-convex-readout-study-v1', 'passed':True,
              'source_commit':commit, 'plan_sha256':media.sha((HERE/'PLAN.json').read_bytes()),
              'source_manifest_sha256':media.sha((HERE/'SOURCE_MANIFEST.json').read_bytes()),
              'bank_manifest_sha256':media.BANK_SHA, 'all_bank_inputs_unchanged':True,
              'training_models':12, 'baseline_controls':3, 'canonical_payloads':len(payloads),
              'new_encoder_forward_calls':0, 'readout_batch_inference_calls':12*67,
              'checkpoint_reload_batch_calls':12*67,
              'wall_seconds':time.perf_counter()-started, 'cpu_seconds':time.process_time()-cpu_started,
              'peak_rss':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'peak_rss_units':'bytes' if platform.system() == 'Darwin' else 'KiB',
              'runtime':{'python':platform.python_version(), 'numpy':np.__version__, 'system':platform.platform()},
              'all_arms_retained':True, 'fresh_population_claimed':False,
              'winner_or_deployment_selection':False, 'semantic_validator_claimed':False,
              'models':models, 'summaries':summaries}
    write_json(out/'RESULTS_INDEX.json', result)
    print(json.dumps({'event':'complete', 'passed':True, 'output':str(out),
                      'wall_seconds':result['wall_seconds']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bank', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    main(args.bank, args.output, args.source_commit)
