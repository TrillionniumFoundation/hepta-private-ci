"""Independent raw-row NumPy audit; training cache and saved candidates only."""
import datetime
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import time

STARTED = time.perf_counter()
import numpy as np

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218')
WORKER = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5')
OLD = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit')
FIT = TASK / 'training_v2_01'
OUT = TASK / 'training_v2_audit_01'

def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()

def near(a, b, name, rtol=2e-9, atol=2e-10):
    if not (math.isfinite(float(a)) and math.isfinite(float(b))):
        raise ValueError('nonfinite comparison: ' + name)
    if abs(a-b) > atol + rtol * max(abs(a), abs(b)):
        raise ValueError('independent numerical mismatch: ' + name)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def json_new(path, value):
    with Path(path).open('x', encoding='utf-8') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')

def main():
    pins = {
        str(FIT / 'NEWTON_TRAINING_FROZEN.json'): '72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774',
        str(OLD / 'SELECTION_FROZEN.json'): 'b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8',
        str(OLD / 'TRAINING_OBSERVATIONS.npz'): 'ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4',
        str(WORKER / 'SOURCE_FREEZE.json'): 'ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91',
        str(TASK / 'NEWTON_SOURCE_FREEZE.json'): '36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba',
        str(TASK / 'qualification_v2_01/QUALIFICATION.json'): '2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21',
        str(TASK / 'training_v2_execution_01/EXECUTION_RECEIPT.json'): 'acb166e7365239194c2caf38ae295f62cfb71b738ab7db2012ec1a9a527f89f8',
        str(TASK / 'run_training_with_receipt.py'): 'bea9eed59b7ece1af36bc1e94d428abf9bbf8f303fce3849e4f00613debf2c4d',
    }
    for path, digest in pins.items():
        require(sha(path) == digest, 'input SHA mismatch: ' + path)
    seal = json.loads((FIT / 'NEWTON_TRAINING_FROZEN.json').read_text())
    old = json.loads((OLD / 'SELECTION_FROZEN.json').read_text())
    frozen = json.loads((WORKER / 'SOURCE_FREEZE.json').read_text())
    qualified = json.loads((TASK / 'qualification_v2_01/QUALIFICATION.json').read_text())
    receipt = json.loads((TASK / 'training_v2_execution_01/EXECUTION_RECEIPT.json').read_text())
    for name, spec in frozen['files'].items():
        pins[str(WORKER / name)] = spec['sha256']
    for name, digest in qualified['after'].items():
        pins[str(TASK / name)] = digest
    for path, digest in pins.items():
        require(sha(path) == digest, 'source SHA mismatch: ' + path)
    versions = {'python': platform.python_version(), 'numpy': np.__version__,
                'torch_distribution': importlib.metadata.version('torch')}
    require(versions == {'python': '3.14.4', 'numpy': '2.5.2',
                         'torch_distribution': '2.13.0+rocm10.0.0'}, 'package version pin mismatch')
    threads = {k: os.environ.get(k) for k in ['OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS']}
    require(all(v == '4' for v in threads.values()), 'thread environment pin mismatch')
    require(qualified['successful'] and qualified['tests_run'] == 16 and qualified['sources_unchanged'], 'target qualification missing')
    require(receipt['exit_code'] == 0 and receipt['sources_unchanged'] and receipt['prerequisites_unchanged'], 'execution receipt not successful')
    require(receipt['training_seal_sha256'] == pins[str(FIT / 'NEWTON_TRAINING_FROZEN.json')], 'receipt seal mismatch')
    for flag in ['calibration_tensor_cache_loaded', 'calibration_selection_performed',
                 'candidates_physically_installed', 'final_test_loaded',
                 'old_calibration_metadata_used_to_tune_new_solver']:
        require(seal[flag] is False, 'unexpected phase in training seal: ' + flag)
    require(seal['new_model_forwards'] == 0 and seal['training_cache_reused'], 'unexpected model work')
    require(seal['initialization'] == 'zero for each independent candidate', 'initialization changed')
    require(seal['grid'] == {'rho': [1e-6, 1e-3, .1], 'beta': [1, 16, 256]}, 'grid changed')
    require(seal['original_selection_sha256'] == pins[str(OLD / 'SELECTION_FROZEN.json')], 'original selection pin changed')
    require(seal['training_observations_sha256'] == pins[str(OLD / 'TRAINING_OBSERVATIONS.npz')], 'cache pin changed')
    require(seal['original_chosen_preserved'] == old['chosen'], 'original choice not preserved')
    require(seal['original_all_nine_B_converged_preserved'] == old['all_nine_B_converged'] is False, 'original failed search not retained')
    require(seal['original_B_search_seconds_preserved'] == old['method_search_seconds']['B'], 'original B cost not retained')
    near(sum(r['candidate_total_seconds'] for r in old['records'] if r['method'] == 'B'), old['method_search_seconds']['B'], 'original B cost sum', atol=1e-9)
    with np.load(OLD / 'TRAINING_OBSERVATIONS.npz', allow_pickle=False) as data:
        h = data['hidden'].astype(np.float64)
        p = data['protected_hidden'].astype(np.float64)
        z = data['class_logits'].copy()
        rest = data['rest_logsumexp'].copy()
        labels = data['labels'].copy()
        classes = data['classes'].copy()
        maximum = data['maximum_logits'].copy()
        own = data['own_logits'].copy()
        parent_nll = data['parent_nll'].copy()
        parent_gradient = data['parent_gradient'].copy()
    require(h.shape == (2048, 128) and p.shape == (256, 128) and z.shape == (2048, 846), 'original cache dimensions changed')
    require(np.array_equal(classes, np.asarray(old['classes'])) and np.array_equal(classes, np.unique(labels)), 'class union changed')
    columns = np.searchsorted(classes, labels)
    target = np.zeros_like(z)
    target[np.arange(len(z)), columns] = np.maximum(0.0, maximum-own+3.0)
    gram = h.T @ h / len(h)
    gp = p.T @ p / len(p)
    rhs = h.T @ target / len(h)
    variance = float(np.trace(gram) / len(gram))

    def evaluate(delta, rho, beta):
        regularizer = rho * variance
        update = h @ delta
        protected = p @ delta
        penalty = beta * np.sum(protected*protected) / (2*len(p)) + regularizer*np.sum(delta*delta)/2
        jd = float(np.sum((update-target)**2)/(2*len(h)) + penalty)
        gd = (gram + beta*gp) @ delta + regularizer*delta-rhs
        score = z+update
        shift = score.max(axis=1)
        selected_lse = shift+np.log(np.exp(score-shift[:, None]).sum(axis=1))
        normalizer = np.logaddexp(rest, selected_lse)
        nll = normalizer-score[np.arange(len(score)), columns]
        probabilities = np.exp(score-normalizer[:, None])
        probabilities[np.arange(len(score)), columns] -= 1
        gb = h.T @ probabilities/len(h)+beta*(gp+gp.T) @ delta/2+regularizer*delta
        return {'JD': jd, 'JB': float(nll.mean()+penalty),
                'gradient_D_frobenius': float(np.linalg.norm(gd)),
                'gradient_B_frobenius': float(np.linalg.norm(gb)), 'lambda': regularizer}, gb, nll

    zero, zero_gradient, zero_nll = evaluate(np.zeros((128, 846)), 1e-3, 16)
    require(np.max(np.abs(zero_nll-parent_nll)) <= 1e-10, 'parent full vocabulary NLL mismatch')
    require(np.linalg.norm(zero_gradient-parent_gradient) <= 1e-10*max(1., np.linalg.norm(parent_gradient)), 'parent gradient mismatch')
    denominator = max(1.0, zero['gradient_B_frobenius'])
    records = seal['records']
    expected = {(rho, beta) for rho in (1e-6, 1e-3, .1) for beta in (1, 16, 256)}
    require(len(records) == 9 and {(r['rho'], r['beta']) for r in records} == expected, 'nine candidate grid differs')
    checks = []
    for record in records:
        rho, beta = record['rho'], record['beta']
        key = 'N_rho' + format(rho, '.0e') + '_beta' + str(beta)
        require(record['id'] == key, 'candidate name mismatch')
        report = FIT / (key+'.json')
        require(sha(report) == record['report_sha256'], 'candidate report SHA mismatch: '+key)
        pins[str(report)] = record['report_sha256']
        require(json.loads(report.read_text()) == {k:v for k,v in record.items() if k != 'report_sha256'}, 'seal/report mismatch: '+key)
        require(record['artifact']['file'] == key+'.npz', 'artifact path mismatch')
        artifact = FIT / record['artifact']['file']
        require(sha(artifact) == record['artifact']['sha256'], 'candidate NPZ SHA mismatch: '+key)
        pins[str(artifact)] = record['artifact']['sha256']
        with np.load(artifact, allow_pickle=False) as data:
            require(set(data.files) == {'delta', 'classes'}, 'unexpected candidate arrays')
            require(np.array_equal(data['classes'], classes), 'candidate class union mismatch')
            delta = data['delta'].copy()
        require(delta.shape == (128, 846) and delta.dtype == np.float64 and np.isfinite(delta).all(), 'candidate shape/dtype/finiteness mismatch')
        actual, _, _ = evaluate(delta, rho, beta)
        logged = record['ideal_diagnostics']
        for name, value in actual.items():
            near(value, logged[name], key+'/'+name)
        relative = actual['gradient_B_frobenius']/denominator
        near(denominator, logged['fixed_zero_gradient_denominator'], key+'/denominator', atol=1e-12)
        near(relative, logged['relative_original_B_gradient'], key+'/relative', atol=1e-10)
        require(relative <= 1e-7, 'original CE external gradient gate failed: '+key)
        bound = actual['gradient_B_frobenius']**2/(2*actual['lambda'])
        near(bound, logged['B_suboptimality_bound'], key+'/bound', rtol=1e-5, atol=1e-15)
        fit = record['fit']
        require(record['converged'] and fit['converged'] and record['core_vs_original_objective_agreement'], 'success flag mismatch')
        require(fit['failure'] is None and fit['terminal_evaluation_failure'] is None and fit['terminal_point_recomputed'], 'failure/unrecomputed point counted as success')
        near(actual['JB'], fit['final_objective'], key+'/core objective')
        near(actual['gradient_B_frobenius'], fit['gradient_frobenius'], key+'/core gradient')
        require(sum(fit['oracle_counts'].values()) == fit['core_oracle_calls'], 'core mixed call sum mismatch')
        require(record['all_actual_oracle_calls_so_far'] == fit['core_oracle_calls']+record['original_objective_postchecks_consumed'], 'external call accounting mismatch')
        require(record['original_objective_postchecks_consumed'] == 1 and record['remaining_reserved_installed_objective_postchecks'] == 1, 'original postcheck accounting changed')
        require(fit['maximum_total_oracle_calls'] == 10000 and fit['maximum_iterations'] == 2000 and fit['iterations_attempted'] <= 2000, 'optimizer budget changed')
        total_after_audit = record['all_actual_oracle_calls_so_far']+1
        with_reserved = total_after_audit+record['remaining_reserved_installed_objective_postchecks']
        require(with_reserved <= 10000, 'total fit/audit/future check budget exceeded')
        require(len(fit['trace']) == fit['accepted_steps'] and all(t['accepted'] for t in fit['trace']), 'accepted step trace mismatch')
        for method in ['D', 'B']:
            prior = next(r for r in old['records'] if (r['method'],r['rho'],r['beta']) == (method,rho,beta))
            comparison = record['training_objective_comparisons'][method]
            require(comparison['original_id'] == prior['id'] and comparison['original_converged'] == prior['fit']['converged'], 'original peer replaced')
            near(comparison['original_JB'], prior['ideal_diagnostics']['JB'], key+'/old '+method)
            near(comparison['new_minus_original_JB'], actual['JB']-prior['ideal_diagnostics']['JB'], key+'/comparison '+method)
        checks.append({'id': key, 'npz_sha256': sha(artifact), 'npz_bytes': artifact.stat().st_size,
            'report_sha256': sha(report), 'delta_shape': list(delta.shape), 'delta_dtype': str(delta.dtype),
            'independent_original_objectives': actual, 'independent_relative_B_gradient': relative,
            'same_original_1e_7_gate_passed': True, 'fit_mixed_calls': record['all_actual_oracle_calls_so_far'],
            'additional_independent_audit_evaluations': 1, 'fit_plus_this_audit_calls': total_after_audit,
            'future_installed_check_reserved': 1, 'fit_plus_audit_plus_reserved_calls': with_reserved,
            'training_candidate_seconds': record['training_candidate_seconds']})
    require(seal['all_nine_supplementary_newton_converged'], 'complete grid flag mismatch')
    near(sum(r['training_candidate_seconds'] for r in records), seal['supplement_training_candidate_seconds'], 'candidate time sum', atol=1e-12)
    for path, digest in pins.items():
        require(sha(path) == digest, 'audit input mutated: '+path)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {'schema': 'pft.newton-v2.training-independent-audit.v1', 'passed': True,
        'source_sha256': sha(__file__), 'training_seal_sha256': pins[str(FIT/'NEWTON_TRAINING_FROZEN.json')],
        'checked_input_pins': pins, 'candidate_checks': checks, 'candidate_count': 9,
        'versions': versions, 'thread_environment': threads, 'training_cache_loaded': True,
        'model_loaded': False, 'new_model_forwards': 0, 'calibration_tensor_loaded': False,
        'final_test_loaded': False, 'fitting_selection_or_input_mutation': False,
        'original_B_search_seconds_preserved': old['method_search_seconds']['B'],
        'original_chosen_preserved': old['chosen'], 'original_B_converged_count': sum(r['fit']['converged'] for r in old['records'] if r['method']=='B'),
        'shared_zero_update_audit_evaluations': 1, 'candidate_audit_evaluations': 9,
        'audit_wall_seconds_separate_from_training': time.perf_counter()-STARTED,
        'audit_process_cpu_user_seconds': usage.ru_utime, 'audit_process_cpu_system_seconds': usage.ru_stime,
        'audit_process_maximum_rss_kib': usage.ru_maxrss, 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'audit_wall_scope': 'From before NumPy import through all reads/recomputations/final pin checks; output serialization and process startup are additional.',
        'numerical_scope': 'Independent raw-row NumPy full-vocabulary compressed CE, both original penalties and D/B gradients. Floating diagnostics, not interval arithmetic proof.',
        'cost_scope': 'Additional audit work is retained separately from the completed training receipt; no end-to-end speed advantage asserted.',
        'physical_scope': 'Saved FP64 candidates only; no FP32 installation, calibration, quality selection or final evaluation.'}
    OUT.mkdir(mode=0o700, exist_ok=False)
    destination = OUT/'NEWTON_TRAINING_INDEPENDENT_AUDIT.json'
    json_new(destination, result)
    print(json.dumps({'passed': True, 'candidate_count': 9, 'audit_sha256': sha(destination),
                      'audit_wall_seconds': result['audit_wall_seconds_separate_from_training'],
                      'maximum_independent_relative_B_gradient': max(c['independent_relative_B_gradient'] for c in checks)}, sort_keys=True), flush=True)

if __name__ == '__main__':
    main()
