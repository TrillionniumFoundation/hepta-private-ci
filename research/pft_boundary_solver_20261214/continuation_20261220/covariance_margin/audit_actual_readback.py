"""Independent offline covariance readback: no torch, model loading or forward."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import numpy as np
from threadpoolctl import threadpool_limits


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            value.update(block)
    return value.hexdigest()


def ss(values):
    return math.fsum(float(x) * float(x) for x in np.asarray(values).ravel())


def close(actual, expected, label, atol=2e-10, rtol=2e-10):
    np.testing.assert_allclose(actual, expected, atol=atol, rtol=rtol, err_msg=label)


def logp(values):
    centered = values - values.max(axis=1, keepdims=True)
    return centered - np.log(np.exp(centered).sum(axis=1, keepdims=True))


def panel_check(panel, rows):
    assert panel['rows'] == rows
    for key in ['nll_changes', 'row_max_logit_drift', 'forward_kl', 'parent_top1', 'candidate_top1']:
        assert len(panel[key]) == rows and np.isfinite(panel[key]).all()
    close(panel['mean_nll_change'], math.fsum(panel['nll_changes']) / rows, 'mean NLL', 2e-13, 2e-13)
    close(panel['mean_forward_kl'], math.fsum(panel['forward_kl']) / rows, 'mean KL', 2e-13, 2e-13)
    close(panel['candidate_mean_nll'] - panel['parent_mean_nll'], panel['mean_nll_change'], 'NLL difference', 2e-13, 2e-13)
    assert panel['max_abs_nll_change'] == max(abs(x) for x in panel['nll_changes'])
    assert panel['max_logit_drift'] == max(panel['row_max_logit_drift'])
    assert panel['top1_changes'] == sum(a != b for a, b in zip(panel['parent_top1'], panel['candidate_top1']))


def read_head(path):
    with path.open('rb') as stream:
        size = struct.unpack('<Q', stream.read(8))[0]
        assert 1 <= size <= 1048576
        entry = json.loads(stream.read(size))['embed_out.weight']
        assert entry['dtype'] == 'F16' and entry['shape'] == [50304, 128]
        first, last = entry['data_offsets']
        assert last - first == 50304 * 128 * 2
        stream.seek(8 + size + first)
        raw = stream.read(last - first)
    assert len(raw) == last - first
    head = np.frombuffer(raw, dtype='<f2').reshape(50304, 128).astype(np.float32)
    assert np.isfinite(head).all()
    return head


def main():
    started = time.monotonic()
    source = Path(__file__).resolve().parent
    run, output = source/'actual_run_v1', source/'actual_readback_v1'
    output.mkdir(exist_ok=False)
    freeze = json.loads((source/'SOURCE_FREEZE.json').read_text())
    results = json.loads((run/'RESULTS.json').read_text())
    receipt = json.loads((run/'EXECUTION_RECEIPT.json').read_text())
    protocol = json.loads((source/'PROTOCOL.json').read_text())
    model = Path(receipt['argv'][receipt['argv'].index('--model') + 1])
    snapshot = {str(path): sha(path) for path in run.iterdir() if path.is_file()}
    frozen = {str(source/name): value for name, value in freeze['files'].items()}
    frozen.update({str(model/name): value for name, value in freeze['model'].items()})
    frozen[str(source/'SOURCE_FREEZE.json')] = results['source_freeze_sha256']
    for path, expected in frozen.items():
        assert sha(Path(path)) == expected, path
    for name, item in receipt['logs'].items():
        path = source/name
        assert path.stat().st_size == item['bytes'] and sha(path) == item['sha256']
    assert receipt['returncode'] == receipt['wrapper_exit_code'] == 0 and not receipt['timed_out']
    assert receipt['source_freeze_sha256'] == receipt['source_freeze_sha256_after'] == results['source_freeze_sha256']
    assert results['complete'] and results['integrity_errors'] == []
    for name in ['restoration_required', 'final_parent_restored', 'sources_unchanged', 'model_files_unchanged', 'output_size_within_budget']:
        assert results[name] is True, name
    assert [c['id'] for c in results['cases']] == protocol['cases']
    head32 = read_head(model/'model.safetensors')
    head64 = head32.astype(np.float64)
    records, reference_array, targets_cache = [], None, {}
    archive_hashes, old_hashes = {}, {}
    summed = dict(results['shared_parent_panel_counts'])
    theoretical = {'backbone_calls': 13, 'head_calls': 13, 'design_f64_full_head_products': 0,
                   'prompts': 208, 'input_tokens': 208 * 128}
    target_count = joint_count = offline_products = 0
    limits = threadpool_limits(limits=4)
    try:
        for case_index, case in enumerate(results['cases']):
            name, length = case['id'], len(case['target_tokens'])
            order = [0, 1, 10][case_index:] + [0, 1, 10][:case_index]
            assert [a['solver']['penalty'] for a in case['arms']] == order
            features = {'backbone_calls': 1, 'head_calls': 0, 'design_f64_full_head_products': 1,
                        'prompts': 1, 'input_tokens': 128 + length - 1}
            assert case['feature_counts'] == features
            for key in summed:
                summed[key] += features[key]
                theoretical[key] += features[key]
            for arm in case['arms']:
                method = arm['method']
                assert json.loads((run/f'{name}_{method}.json').read_text()) == arm
                path = run/f'{name}_{method}_candidate.npz'
                archive_hashes[path.name] = sha(path)
                with np.load(path, allow_pickle=False) as archive:
                    d = {key: archive[key].copy() for key in archive.files}
                u, h, p, r = d['update'], d['hidden'], d['protection_hidden'].astype(np.float64), d['reference_hidden'].astype(np.float64)
                targets, writable, kappa = d['targets'], d['writable'], float(d['penalty'])
                assert kappa == arm['solver']['penalty'] and targets.tolist() == case['target_tokens']
                assert writable.tolist() == case['writable_tokens'] and targets[-1] == 0
                assert u.shape == (128, len(writable)) and p.shape == (16, 128) and r.shape == (128, 128)
                if reference_array is None:
                    reference_array = r.copy()
                np.testing.assert_array_equal(reference_array, r)
                np.testing.assert_array_equal(head32[writable].view(np.uint32), d['parent_rows'].view(np.uint32))
                installation = (d['parent_rows'].astype(np.float64) + u.T).astype(np.float32)
                words = int(np.count_nonzero(installation.view(np.uint32) != d['installed_rows'].view(np.uint32)))
                assert words == 0
                stored = d['installed_rows'].astype(np.float64).T - d['parent_rows'].astype(np.float64).T
                delta, stored_delta = r @ u, r @ stored
                energy, mse = ss(u)/2, ss(delta)/128
                metric = np.eye(128) + kappa * (r.T @ r)/128
                weighted = math.fsum(float(x)*float(y) for x, y in zip(u.ravel(), (metric @ u).ravel()))/2
                stored_energy, stored_mse = ss(stored)/2, ss(stored_delta)/128
                solve = arm['solver']
                close(weighted, energy + kappa*mse/2, 'original-coordinate objective identity')
                for key, value in [('energy', weighted), ('euclidean_energy', energy),
                                   ('reference_logit_mse', mse), ('reference_forward_kl_upper_bound', mse/4)]:
                    close(solve[key], value, key)
                close(solve['solver']['energy'], weighted, 'whitened objective')
                assert solve['reference_kl_bound_scope'] == 'ideal_fixed_head_proposal_without_F32_installation_or_forward_rounding'
                p_residual = float(np.max(np.abs(p @ u)))
                assert p_residual <= 1e-8
                close(solve['original_protection_max'], p_residual, 'P residual')
                if name not in targets_cache:
                    targets_cache[name] = (h.copy(), h @ head64.T)
                    offline_products += 1
                np.testing.assert_array_equal(targets_cache[name][0], h)
                logits = targets_cache[name][1].copy()
                logits[:, writable] += h @ u
                margins = []
                for row, token in zip(logits, targets):
                    rivals = row.copy()
                    rivals[token] = -np.inf
                    margins.append(float(row[token] - rivals.max()))
                close(solve['original_margins'], margins, 'original full-V margins', 1e-8, 1e-9)
                assert min(margins) >= 1 - 1e-7
                pairs = np.asarray(arm['target_and_rival_logits'], dtype=np.float64)
                np.testing.assert_array_equal(pairs[:, 0] - pairs[:, 1], arm['actual_margins'])
                target_ok = arm['generated_tokens'] == targets.tolist() and min(arm['actual_margins']) >= .5
                for panel_name, rows in [('protection', 16), ('retention', 64), ('reference', 128)]:
                    panel_check(arm[panel_name], rows)
                keep = arm['protection']
                protection_ok = keep['top1_changes'] == 0 and keep['max_logit_drift'] <= 1e-5 and keep['max_abs_nll_change'] <= 2e-5
                assert arm['target_passed'] == target_ok and arm['protection_passed'] == protection_ok
                assert arm['joint_boundary_passed'] == (target_ok and protection_ok)
                assert arm['parent_restored'] and arm['evaluated'] and solve['accepted']
                target_count += int(target_ok)
                joint_count += int(target_ok and protection_ok)
                expected = {'backbone_calls': length + 13, 'head_calls': length + 13,
                            'design_f64_full_head_products': 0, 'prompts': 208 + length,
                            'input_tokens': 208*128 + length*128 + length*(length-1)//2}
                assert arm['model_counts'] == expected
                for key in summed:
                    summed[key] += arm['model_counts'][key]
                    theoretical[key] += expected[key]
                baseline = None
                if kappa == 0:
                    old_path = source.parent/f'output_margin/actual_run_v1/{name}_margin_qp_candidate.npz'
                    old_hashes[str(old_path)] = sha(old_path)
                    with np.load(old_path, allow_pickle=False) as archive:
                        old_u, old_words = archive['update'].copy(), archive['installed_rows'].copy()
                    baseline = {'proposal_frobenius_difference': float(np.linalg.norm(u-old_u)),
                                'installed_F32_word_differences': int(np.count_nonzero(d['installed_rows'].view(np.uint32) != old_words.view(np.uint32)))}
                records.append({'case': name, 'method': method, 'penalty': kappa,
                    'euclidean_proposal_energy': energy, 'weighted_proposal_energy': weighted,
                    'weighted_objective_identity_error': abs(weighted-energy-kappa*mse/2),
                    'reference_proposal_vector_mse': mse, 'ideal_proposal_mean_KL_bound': mse/4,
                    'stored_euclidean_energy': stored_energy, 'stored_weighted_energy': stored_energy+kappa*stored_mse/2,
                    'stored_reference_vector_mse': stored_mse, 'original_P_U_max_abs': p_residual,
                    'stored_P_U_max_abs': float(np.max(np.abs(p @ stored))),
                    'F32_installation_word_differences': words, 'original_margin_baseline_comparison': baseline,
                    'actual_target_passed': target_ok, 'actual_protection_passed': protection_ok,
                    'actual_joint_passed': target_ok and protection_ok, 'actual_minimum_margin': min(arm['actual_margins']),
                    'actual_protection_max_logit_drift': keep['max_logit_drift'],
                    'actual_reference_mean_kl': arm['reference']['mean_forward_kl'],
                    'actual_reference_nll_change': arm['reference']['mean_nll_change'],
                    'actual_reference_top1_changes': arm['reference']['top1_changes'],
                    'actual_retention_mean_kl': arm['retention']['mean_forward_kl'],
                    'actual_retention_nll_change': arm['retention']['mean_nll_change'],
                    'actual_retention_top1_changes': arm['retention']['top1_changes'],
                    '_writable': writable, '_delta': delta, '_stored_delta': stored_delta,
                    '_actual_kl': np.asarray(arm['reference']['forward_kl']), '_proposal_kl': [], '_stored_kl': []})
        # Independent ideal F64 fixed-head KL; original Torch full logits were not retained.
        for first in range(0, 128, 16):
            last = first + 16
            parent = reference_array[first:last] @ head64.T
            offline_products += 1
            lp = logp(parent)
            probability = np.exp(lp)
            for record in records:
                for key, destination in [('_delta', '_proposal_kl'), ('_stored_delta', '_stored_kl')]:
                    candidate = parent.copy()
                    delta = record[key][first:last]
                    candidate[:, record['_writable']] += delta
                    kl = np.sum(probability*(lp-logp(candidate)), axis=1)
                    bound = np.sum(delta*delta, axis=1)/4
                    assert np.isfinite(kl).all() and np.all(kl >= -2e-12)
                    assert np.all(kl <= bound + 2e-10*np.maximum(1., bound))
                    record[destination].extend(kl.tolist())
        for record in records:
            pk, sk = np.asarray(record['_proposal_kl']), np.asarray(record['_stored_kl'])
            record['independent_ideal_proposal_mean_kl'] = float(pk.mean())
            record['independent_ideal_stored_mean_kl'] = float(sk.mean())
            record['ideal_proposal_KL_bound_passed_every_row'] = True
            record['ideal_stored_KL_bound_passed_every_row'] = True
            record['observed_actual_KL_minus_ideal_stored_KL_max_abs'] = float(np.max(np.abs(record['_actual_kl']-sk)))
            record['observed_actual_mean_KL_below_proposal_bound_empirically'] = record['actual_reference_mean_kl'] <= record['ideal_proposal_mean_KL_bound']
            for key in list(record):
                if key.startswith('_'):
                    del record[key]
    finally:
        limits.restore_original_limits()
    pareto = []
    for name in protocol['cases']:
        arms = sorted([r for r in records if r['case'] == name], key=lambda r: r['penalty'])
        for low, high in zip(arms, arms[1:]):
            el, eh = low['euclidean_proposal_energy'], high['euclidean_proposal_energy']
            ml, mh = low['reference_proposal_vector_mse'], high['reference_proposal_vector_mse']
            kl, kh = low['penalty'], high['penalty']
            assert eh >= el - 2e-10 and mh <= ml + 2e-10
            lg, hg = el+kl*ml/2-eh-kl*mh/2, eh+kh*mh/2-el-kh*ml/2
            assert lg <= 2e-8 and hg <= 2e-8
            pareto.append({'case': name, 'penalties': [kl, kh], 'euclidean_energy_increase': eh-el,
                           'reference_mse_decrease': ml-mh, 'low_objective_cross_gap': lg,
                           'high_objective_cross_gap': hg, 'floating_cross_optimality_checks_passed': True})
    assert target_count == 9 and joint_count == 8
    assert summed == theoretical == results['model_counts']
    for path, expected in {**snapshot, **frozen, **old_hashes}.items():
        assert sha(Path(path)) == expected, path
    assert 'torch' not in sys.modules and 'transformers' not in sys.modules
    report = {'schema': 'pft.covariance-actual-independent-readback.v1', 'passed': True,
              'executed_source_commit': receipt['source_commit'], 'source_freeze_sha256': results['source_freeze_sha256'],
              'scientific_target_passes': target_count, 'scientific_joint_passes': joint_count, 'scientific_arms': 9,
              'scientific_model_counts_verified': summed, 'scientific_wall_seconds': results['wall_seconds'],
              'supervisor_wall_seconds': receipt['wall_seconds'], 'scientific_max_rss_kib': results['max_rss_kib'],
              'records': records, 'pareto': pareto, 'input_candidate_sha256': archive_hashes,
              'original_baseline_sha256': old_hashes, 'snapshot_sha256': snapshot,
              'source_model_and_results_unchanged': True, 'review_new_model_loads': 0,
              'review_new_model_forwards': 0, 'review_torch_imported': False,
              'review_offline_checkpoint_head_reads': 1, 'review_candidate_npz_reads': 9,
              'review_original_baseline_npz_reads': 3, 'review_offline_F64_head_products': offline_products,
              'review_script_sha256': sha(Path(__file__)), 'review_wall_seconds': time.monotonic()-started,
              'KL_scope': 'Independent ideal F64 fixed-head full-V KL for proposal and stored increments. Actual Torch full-V logits were not retained; their scalar/vector metric consistency and gates were checked, not their original full softmax recomputed.',
              'restoration_scope': 'All nine and final saved restoration flags plus immutable source identities verified; no model was reloaded to repeat past restoration.',
              'energy_scope': 'Euclidean and kappa-dependent weighted objectives are separate; Pareto comparisons use common Euclidean energy and reference vector MSE, not weighted objectives across kappa.'}
    (output/'INDEPENDENT_READBACK.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed': True, 'arms': 9, 'target_passes': target_count, 'joint_passes': joint_count,
                      'review_new_model_forwards': 0, 'offline_head_products': offline_products,
                      'max_objective_identity_error': max(r['weighted_objective_identity_error'] for r in records)}))


if __name__ == '__main__':
    main()
