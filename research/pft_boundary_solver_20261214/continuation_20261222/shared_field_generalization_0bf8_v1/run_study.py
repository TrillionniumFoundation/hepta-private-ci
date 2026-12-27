"""One frozen, prospective article study; test access follows saved selection."""

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import time
import traceback

import numpy as np

from data_model import FrozenModel, articles, fetch, select_articles, sha
from fit import autodiff_fit, choose, direct_fit
from independent_study import audit_study
from objective import evaluate, features, task_weights


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def array_identity(array):
    a = np.ascontiguousarray(array)
    return {'shape': list(a.shape), 'dtype': str(a.dtype),
            'sha256': hashlib.sha256(a.tobytes()).hexdigest()}


def validate_data(data, count, protocol):
    expected = count * len(protocol['target_positions'])
    assert len(data['z']) == expected and len(np.unique(data['task'])) == count
    assert data['z'].dtype == np.float32 and data['phi'].dtype == np.float64
    for key in ['z', 'phi', 'hidden']:
        assert np.all(np.isfinite(data[key])), key
    assert np.all((data['y'] >= 0) & (data['y'] < data['z'].shape[1]))
    assert np.max(np.linalg.norm(data['phi'], axis=1)) <= 1.0 + 2e-14
    assert abs(task_weights(data['task']).sum() - 1.0) <= 2e-14
    assert data['z'].shape[1] * data['phi'].shape[1] == protocol['feature']['optimized_coefficients']


def causal_probe(model, item):
    """A same-shape future-token perturbation, using training data only."""
    torch = model.torch
    first = torch.tensor([item['tokens'][:128]], dtype=torch.long)
    second = first.clone()
    second[:, 64:] = second[:, 64:].flip(dims=[1])
    values = []
    started = time.perf_counter()
    with torch.inference_mode():
        for ids in [first, second]:
            h = model.model.gpt_neox(ids, attention_mask=torch.ones_like(ids),
                                    use_cache=False, return_dict=True).last_hidden_state[:, 63, :]
            z = model.output_head(h)
            values.append((h.cpu().numpy().copy(), z.cpu().numpy().copy()))
        full = model.model(first, attention_mask=torch.ones_like(first),
                           use_cache=False, return_dict=True).logits
        assert tuple(full.shape) == (1, 128, model.model.config.vocab_size)
        full_position = full[:, 63, :].cpu().numpy().copy()
    compatibility = model.protocol['api_compatibility_amendment']
    full_agrees = np.allclose(full_position, values[0][1],
                              atol=compatibility['full_forward_atol'],
                              rtol=compatibility['full_forward_rtol'])
    result = {'hidden_max_difference': float(np.max(np.abs(values[0][0] - values[1][0]))),
              'logits_max_difference': float(np.max(np.abs(values[0][1] - values[1][1]))),
              'hidden_bitwise_equal': bool(np.array_equal(values[0][0], values[1][0])),
              'logits_bitwise_equal': bool(np.array_equal(values[0][1], values[1][1])),
              'full_forward_head_max_difference': float(np.max(np.abs(full_position - values[0][1]))),
              'full_forward_head_agrees': bool(full_agrees),
              'backbone_calls': 3, 'head_calls': 3, 'input_tokens': 384, 'head_rows': 130,
              'wall_seconds': time.perf_counter() - started,
              'perturbed_suffix_differs': bool(not torch.equal(first[:, 64:], second[:, 64:]))}
    assert result['perturbed_suffix_differs']
    assert result['hidden_bitwise_equal'] and result['logits_bitwise_equal']
    assert result['full_forward_head_agrees']
    return result


def run(out, protocol, record):
    start = time.perf_counter()
    source_root = Path(__file__).resolve().parent
    sources = ['run_study.py', 'data_model.py', 'objective.py', 'fit.py',
               'independent_study.py', 'PROTOCOL.json']
    source_manifest = {name: {'sha256': sha(source_root / name),
                              'bytes': (source_root / name).stat().st_size}
                       for name in sources}
    write_json(out / 'SOURCE_MANIFEST.json', source_manifest)
    record['source_manifest'] = source_manifest
    record['environment'] = {'python': os.sys.version, 'platform': os.sys.platform,
                             'packages': {name: importlib.metadata.version(name) for name in
                                          ['numpy', 'scipy', 'torch', 'transformers', 'tokenizers',
                                           'pyarrow', 'safetensors']},
                             'requested_threads': protocol['execution']['threads']}
    model = FrozenModel(out / 'model_cache', protocol)
    record['model'] = {'files': model.identities, 'state_sha256_before': model.before,
                       'parameters': sum(p.numel() for p in model.model.parameters()),
                       'hidden_size': model.model.config.hidden_size,
                       'vocabulary': model.model.config.vocab_size,
                       'requires_grad_count': sum(p.requires_grad for p in model.model.parameters())}
    record['model']['public_head_class'] = type(model.output_head).__name__
    record['model']['public_head_weight_shape'] = list(model.output_head.weight.shape)
    assert model.before == protocol['api_compatibility_amendment']['observed_prior_parent_state_sha256']
    assert record['model']['requires_grad_count'] == 0
    record['timing']['model_load_and_environment_seconds'] = time.perf_counter() - start
    cache = out / 'dataset_cache'
    cache.mkdir()
    record['data_files'] = {}
    record['events'] = []

    def load_articles(split):
        filename = split + '-00000-of-00001.parquet'
        expected = protocol['dataset']['files'][split]
        identity = fetch(protocol['dataset']['base_url'] + '/' + filename,
                         cache / filename, expected['bytes'])
        assert identity == expected, 'dataset source identity mismatch: ' + split
        record['data_files'][split] = identity
        record['events'].append({'event': 'read_dataset_' + split,
                                 'elapsed_seconds': time.perf_counter() - record['_wall_start']})
        return articles(cache / filename)

    start = time.perf_counter()
    counts, seeds = protocol['article_counts'], protocol['seeds']
    train_articles = load_articles('train')
    combined = select_articles(train_articles, model.tokenizer,
                               counts['train'] + counts['protection'],
                               seeds['training_article_permutation'])
    selections = {'train': combined[:counts['train']],
                  'protection': combined[counts['train']:],
                  'development': select_articles(load_articles('validation'), model.tokenizer,
                                                 counts['development'],
                                                 seeds['development_article_permutation'])}
    del train_articles
    prior_hashes = [item['article_sha256'] for items in selections.values() for item in items]
    assert len(prior_hashes) == len(set(prior_hashes)), 'pretest article content overlaps'
    record['partitions'] = {split: [{k: v for k, v in item.items() if k != 'tokens'}
                                     for item in items] for split, items in selections.items()}
    record['causal_probe'] = causal_probe(model, selections['train'][0])
    basis = np.linalg.qr(np.random.default_rng(seeds['basis']).normal(
        size=(model.model.config.hidden_size, protocol['feature']['rank'])))[0]
    assert basis.shape == (128, 8)
    datasets = {}
    offset = 0
    for split, selection in selections.items():
        data = model.observe(selection, offset)
        data['phi'] = features(data['hidden'], basis)
        validate_data(data, counts[split], protocol)
        datasets[split] = data
        offset += counts[split]
    record['timing']['pretest_data_and_observations_seconds'] = time.perf_counter() - start
    np.savez_compressed(out / 'FIT_INPUTS.npz', **{
        split + '_' + name: datasets[split][name] for split in ['train', 'protection']
        for name in ['z', 'phi', 'y', 'task']})
    m, d = datasets['train']['z'].shape[1], datasets['train']['phi'].shape[1]
    matrices = {'parent': np.zeros((m, d), dtype=np.float64)}
    candidates = {'parent': {'family': 'parent', 'coefficient': array_identity(matrices['parent'])}}
    evaluations = {'parent': {split: evaluate(data, matrices['parent'])
                              for split, data in datasets.items()}}
    record['candidates'], record['evaluations'] = candidates, evaluations
    assert protocol['gamma'] >= 0 and all(mu > 0 for mu in protocol['mu_values'])
    start = time.perf_counter()
    for family in ['shared', 'bias']:
        for mu in protocol['mu_values']:
            key = family + '_mu_' + format(mu, 'g')
            record['active_stage'] = 'fit_' + key
            wall, cpu = time.perf_counter(), time.process_time()
            matrix, fit = direct_fit(datasets['train'], datasets['protection'], mu,
                                     protocol['gamma'], family == 'bias', protocol['optimizer'])
            fit['full_call_wall_seconds'] = time.perf_counter() - wall
            fit['full_call_cpu_seconds'] = time.process_time() - cpu
            assert np.all(np.isfinite(matrix)) and np.isfinite(fit['gradient_l2'])
            matrices[key] = matrix
            candidates[key] = {'family': family, 'fit': fit, 'coefficient': array_identity(matrix)}
            evaluations[key] = {split: evaluate(data, matrix) for split, data in datasets.items()}
    mu = protocol['autodiff_reference_mu']
    autodiff_key = 'autodiff_mu_' + format(mu, 'g')
    record['active_stage'] = 'fit_' + autodiff_key
    wall, cpu = time.perf_counter(), time.process_time()
    matrix, fit = autodiff_fit(datasets['train'], datasets['protection'], mu,
                               protocol['gamma'], d, protocol['optimizer'])
    fit['full_call_wall_seconds'] = time.perf_counter() - wall
    fit['full_call_cpu_seconds'] = time.process_time() - cpu
    assert np.all(np.isfinite(matrix)) and np.isfinite(fit['gradient_l2'])
    matrices[autodiff_key] = matrix
    candidates[autodiff_key] = {'family': 'autodiff', 'fit': fit, 'coefficient': array_identity(matrix)}
    evaluations[autodiff_key] = {split: evaluate(data, matrix) for split, data in datasets.items()}
    record['timing']['all_fits_and_pretest_evaluation_seconds'] = time.perf_counter() - start
    rule = protocol['selection']
    selected = {family: choose(candidates, evaluations, family, rule['kl_limit'],
                               rule['gradient_l2_limit']) for family in rule['families']}
    selection = {'schema': 'pft.shared-field.selection.v1', 'selected': selected,
                 'coefficient_identities': {family: candidates[key]['coefficient']
                                            for family, key in selected.items()},
                 'test_download_started': False, 'test_observations_started': False,
                 'selection_elapsed_seconds': time.perf_counter() - record['_wall_start'],
                 'pretest_evaluations': evaluations, 'candidate_information': candidates}
    archived_keys = sorted((set(selected.values()) | {'shared_mu_' + format(mu, 'g'), autodiff_key}) - {'parent'})
    selection['coefficient_archive'] = {key: 'matrix__' + key for key in archived_keys}
    selection['parent_recipe'] = {'shape': [m, d], 'dtype': 'float64', 'fill': 0.0}
    write_json(out / 'SELECTION.json', selection)
    selection_hash = sha(out / 'SELECTION.json')
    record['events'].append({'event': 'selection_fsynced', 'sha256': selection_hash,
                             'elapsed_seconds': time.perf_counter() - record['_wall_start']})
    record['selection'] = selected
    record['selection_sha256'] = selection_hash
    record['candidates'] = candidates
    np.savez_compressed(out / 'COEFFICIENTS.npz', basis=basis,
                        **{'matrix__' + key: matrices[key] for key in archived_keys})

    start = time.perf_counter()
    record['active_stage'] = 'held_out_test'
    selections['test'] = select_articles(load_articles('test'), model.tokenizer,
                                         counts['test'], seeds['test_article_permutation'])
    data = model.observe(selections['test'], offset)
    data['phi'] = features(data['hidden'], basis)
    validate_data(data, counts['test'], protocol)
    datasets['test'] = data
    record['timing']['test_download_tokenize_observe_seconds'] = time.perf_counter() - start
    all_article_hashes = [item['article_sha256'] for items in selections.values() for item in items]
    assert len(all_article_hashes) == len(set(all_article_hashes)), 'selected article content overlaps'
    prefix_owner = {}
    for split, ds in datasets.items():
        for task, prefix in zip(ds['task'], ds['prefixes']):
            h = hashlib.sha256(np.asarray(prefix, dtype='<i8').tobytes()).hexdigest()
            owner = (split, int(task))
            assert h not in prefix_owner or prefix_owner[h] == owner, 'prefix overlap between tasks'
            prefix_owner[h] = owner
    record['partitions'] = {split: [{k: v for k, v in item.items() if k != 'tokens'}
                                     for item in items] for split, items in selections.items()}
    record['exact_selected_article_and_prefix_overlap'] = 0
    for key, matrix in matrices.items():
        evaluations[key]['test'] = evaluate(datasets['test'], matrix)
    record['evaluations'] = evaluations
    start = time.perf_counter()
    independent = audit_study(datasets, matrices, evaluations, candidates, protocol)
    write_json(out / 'INDEPENDENT.json', independent)
    record['timing']['independent_checker_seconds'] = time.perf_counter() - start
    assert independent['completed'] and independent['all_checks_passed'], 'independent array replay failed'
    assert sha(out / 'SELECTION.json') == selection_hash
    record['model']['state_sha256_after'] = model.state_digest()
    assert record['model']['state_sha256_after'] == model.before
    assert all(p.grad is None and not p.requires_grad for p in model.model.parameters())
    record['model']['backbone_backward_calls'] = 0
    record['model']['observational_forward_calls'] = model.calls
    record['model']['observational_input_tokens'] = model.input_tokens
    record['model']['observational_forward_seconds'] = model.observation_seconds
    record['model']['paired_forward_batches_including_probe'] = model.calls + record['causal_probe']['backbone_calls']
    record['model']['backbone_forward_calls_including_probe'] = model.calls + record['causal_probe']['backbone_calls']
    record['model']['output_head_forward_calls_including_probe'] = model.calls + record['causal_probe']['head_calls']
    record['model']['output_head_rows_including_probe'] = sum(len(ds['y']) for ds in datasets.values()) + record['causal_probe']['head_rows']
    record['model']['total_input_tokens_including_probe'] = model.input_tokens + record['causal_probe']['input_tokens']
    shared_test = evaluations[selected['shared']]['test']
    bias_test = evaluations[selected['bias']]['test']
    record['empirical_gates'] = {
        'shared_test_delta_nll': shared_test['delta_nll'],
        'shared_test_kl': shared_test['kl'],
        'shared_test_primary_pass': bool(shared_test['delta_nll'] <= -rule['test_nll_improvement_required']
                                          and shared_test['kl'] <= rule['kl_limit']),
        'feature_gain_over_selected_bias': bias_test['nll'] - shared_test['nll'],
        'feature_gain_pass': bool(bias_test['nll'] - shared_test['nll'] >= rule['feature_gain_over_bias_required'])}
    direct_key = 'shared_mu_' + format(mu, 'g')
    record['same_objective_comparison'] = {
        'direct_key': direct_key, 'autodiff_key': autodiff_key,
        'coefficient_max_difference': float(np.max(np.abs(matrices[direct_key] - matrices[autodiff_key]))),
        'direct_full_call_seconds': candidates[direct_key]['fit']['full_call_wall_seconds'],
        'autodiff_full_call_seconds': fit['full_call_wall_seconds'],
        'direct_gradient_l2': candidates[direct_key]['fit']['gradient_l2'],
        'autodiff_gradient_l2': fit['gradient_l2'],
        'direct_formal_objective_gap_bound': candidates[direct_key]['fit']['formal_objective_gap_bound'],
        'autodiff_formal_objective_gap_bound': fit['formal_objective_gap_bound'],
        'both_residual_qualified': bool(candidates[direct_key]['fit']['gradient_l2'] <= rule['gradient_l2_limit']
                                        and fit['gradient_l2'] <= rule['gradient_l2_limit']),
        'speed_comparison_requires_both_residual_qualified': True,
        'scope': 'One CPU comparison; includes objective preparation and final checks, excludes shared model/data observations. Optimizer implementations differ.'}
    observation_arrays = {split + '_' + name: data[name] for split, data in datasets.items()
                          for name in ['hidden', 'phi', 'y', 'task']}
    for split, data in datasets.items():
        padded = np.full((len(data['prefixes']), 128), -1, dtype=np.int64)
        for i, prefix in enumerate(data['prefixes']):
            padded[i, :len(prefix)] = prefix
        observation_arrays[split + '_prefix_tokens'] = padded
    np.savez_compressed(out / 'OBSERVATIONS.npz', **observation_arrays)
    record['artifact_identities_before_results'] = {name: {'sha256': sha(out / name),
                                                        'bytes': (out / name).stat().st_size}
        for name in protocol['artifacts']['retained'] if (out / name).exists()}
    record['scope'] = protocol['scope']
    record['numeric_diagnostics'] = 'Float64 tolerance checks, not outward-rounded interval guarantees.'
    record['status'] = 'completed'
    record['active_stage'] = 'completed'


def finalize(out, record, protocol):
    """Persist a consistent scientific/delivery status before budget errors exit."""
    retained = protocol['artifacts']['retained']
    expected = set(retained) - {'RESULTS.json', 'COMPLETION.json'}
    files = {name: {'sha256': sha(out / name), 'bytes': (out / name).stat().st_size}
             for name in expected if (out / name).exists()}
    record['scientific_execution_status'] = record['status']
    record['delivery_status'] = 'complete' if record['status'] == 'completed' else 'partial_after_failure'
    missing = sorted(expected - set(files))
    if record['status'] == 'completed' and missing:
        record['status'], record['delivery_status'] = 'failed', 'missing_expected_artifacts'
    maximum = protocol['artifacts']['maximum_total_bytes']
    for attempt in range(2):
        result_raw = (json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
        all_files = {**files, 'RESULTS.json': {'sha256': hashlib.sha256(result_raw).hexdigest(),
                                             'bytes': len(result_raw)}}
        completion = {'status': record['status'], 'scientific_execution_status': record['scientific_execution_status'],
                      'delivery_status': record['delivery_status'], 'files': all_files,
                      'missing_expected_artifacts': missing,
                      'known_total_bytes_excluding_completion': sum(x['bytes'] for x in all_files.values()),
                      'declared_maximum_bytes': maximum, 'automatic_reruns': 0}
        completion_raw = (json.dumps(completion, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
        total = completion['known_total_bytes_excluding_completion'] + len(completion_raw)
        if total <= maximum or attempt == 1:
            break
        record['status'], record['delivery_status'] = 'failed', 'artifact_budget_exceeded'
        record['delivery_error'] = {'observed_minimum_bytes': total, 'maximum_bytes': maximum}
    with (out / 'RESULTS.json').open('xb') as stream:
        stream.write(result_raw)
    with (out / 'COMPLETION.json').open('xb') as stream:
        stream.write(completion_raw)
    return total, record['delivery_status'] == 'complete'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((Path(__file__).parent / 'PROTOCOL.json').read_text())
    record = {'schema': 'pft.shared-softmax.article-study.result.v1', 'status': 'started',
              '_wall_start': time.perf_counter(), '_cpu_start': time.process_time(), 'timing': {}}

    def deadline(signum, frame):
        raise TimeoutError('frozen study soft deadline reached')

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(protocol['execution']['soft_deadline_seconds'])
    error = None
    try:
        run(out, protocol, record)
    except Exception as exc:
        error = exc
        record['status'] = 'failed'
        record['error'] = {'type': type(exc).__name__, 'message': str(exc),
                           'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        record['timing']['run_wall_through_artifact_preparation_seconds'] = time.perf_counter() - record.pop('_wall_start')
        record['timing']['run_cpu_through_artifact_preparation_seconds'] = time.process_time() - record.pop('_cpu_start')
        if 'PFT22_STUDY_ENTRY_WALL' in os.environ:
            record['timing']['entry_wall_through_artifact_preparation_seconds'] = time.perf_counter() - float(os.environ['PFT22_STUDY_ENTRY_WALL'])
            record['timing']['entry_cpu_through_artifact_preparation_seconds'] = time.process_time() - float(os.environ['PFT22_STUDY_ENTRY_CPU'])
        total, delivered = finalize(out, record, protocol)
        print(json.dumps({'status': record['status'], 'output': str(out), 'artifact_bytes': total}))
    if error is not None:
        raise error
    if not delivered:
        raise RuntimeError('Study artifact delivery failed: ' + record['delivery_status'])


if __name__ == '__main__':
    main()
