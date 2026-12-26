"""Read all eight saved probability arms; no model execution or source rewrite."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source = Path(__file__).resolve().parent
    original = source.parent / 'probability_boundary'
    protocol = json.loads((source / 'PROTOCOL.json').read_text())
    interruption = json.loads((original / 'model_results_v1/EXECUTION_RECEIPT.json').read_text())
    results = {'schema': 'pft.probability-actual-original-coordinate-review.v1',
               'passed': False, 'records': [], 'receipts': [],
               'new_model_forwards': 0, 'new_model_loads': 0,
               'new_reverse_ad_calls': 0, 'new_physical_owner_jobs': 0,
               'scope': 'Saved original-coordinate algebra, F32 storage, scalar metrics and terminal integrity. Full actual logits are retained as digests and were not rerun here.'}
    assert interruption['returncode'] == -9 and not interruption['timed_out']
    results['interrupted_original_wall_seconds'] = interruption['wall_seconds']
    results['original_interrupted_total_forward_count'] = None
    results['original_interrupted_total_forward_count_reason'] = 'No complete process terminal RESULTS; unfinished execution remains unknown.'
    completed_counts = {}
    for case in ['case_01', 'case_02', 'case_03']:
        directory = source / f'{case}_run_v1'
        receipt = json.loads((directory / 'EXECUTION_RECEIPT.json').read_text())
        report = json.loads((directory / 'RESULTS.json').read_text())
        assert receipt['returncode'] == 0 and not receipt['timed_out']
        assert report['complete'] and report['final_parent_restored']
        assert report['sources_unchanged'] and report['model_files_unchanged'] and not report['integrity_errors']
        assert receipt['source_freeze_sha256'] == digest(source / 'SOURCE_FREEZE.json')
        for key, count in report['model_counts'].items():
            completed_counts[key] = completed_counts.get(key, 0) + count
        results['receipts'].append({'case': case, 'wall_seconds': receipt['wall_seconds'],
                                   'process_cpu_seconds': report['process_cpu_seconds'],
                                   'max_rss_kib': report['max_rss_kib'],
                                   'receipt_sha256': digest(directory / 'EXECUTION_RECEIPT.json'),
                                   'result_sha256': digest(directory / 'RESULTS.json')})
    results['complete_recovery_only_model_counts'] = completed_counts
    results['probability_outer_job_wall_sum_seconds_including_interruption'] = interruption['wall_seconds'] + sum(r['wall_seconds'] for r in results['receipts'])
    for folder in [original, source]:
        freeze = json.loads((folder / 'SOURCE_FREEZE.json').read_text())
        assert all(digest(folder / name) == expected for name, expected in freeze['files'].items())
    with threadpool_limits(limits=2):
        for number in range(4):
            case = f'case_{number:02d}'
            folder = original / 'model_results_v1' if number == 0 else source / f'{case}_run_v1'
            exact_path = folder / f'{case}_exact_logodds_minimum_energy.json'
            reference = json.loads(exact_path.read_text())['proposal_energy']
            for method in ['exact_logodds_minimum_energy', 'quarter_energy_logodds_least_squares']:
                path = folder / f'{case}_{method}.json'
                arm = json.loads(path.read_text())
                archive = folder / f'{case}_{method}_candidate.npz'
                with np.load(archive, allow_pickle=False) as saved:
                    arrays = {key: saved[key].copy() for key in saved.files}
                h, p, r, u = (arrays[key].astype(np.float64) for key in ['hidden', 'protection_hidden', 'logodds_boundary', 'update'])
                old, stored = arrays['parent_rows'], arrays['installed_rows']
                assert arm['evaluated'] and arm['parent_restored']
                assert old.dtype == np.float32 and stored.dtype == np.float32
                rounded = (old.astype(np.float64) + u.T).astype(np.float32)
                assert np.array_equal(rounded.view(np.uint32), stored.view(np.uint32))
                energy = float(np.sum(u*u)/2)
                effective = stored.astype(np.float64) - old.astype(np.float64)
                stored_energy = float(np.sum(effective*effective)/2)
                assert abs(energy-arm['proposal_energy']) <= 1e-12*max(1, energy)
                assert abs(stored_energy-arm['installed_increment_energy']) <= 1e-12*max(1, stored_energy)
                p_residual = p @ u
                target_residual = h @ u - r
                assert np.max(np.abs(p_residual), initial=0) <= 1e-8
                assert np.max(np.abs(target_residual-np.asarray(arm['solver']['target_residual'])), initial=0) <= 1e-10
                ridge = arm['solver']['regularization']
                if method == 'exact_logodds_minimum_energy':
                    a = np.vstack([p, h])
                    rhs = np.vstack([np.zeros((len(p), r.shape[1])), r])
                    independent = np.linalg.lstsq(a, rhs, rcond=1e-12)[0]
                    assert np.linalg.norm(a @ independent-rhs) <= 1e-8*max(1,np.linalg.norm(rhs))
                else:
                    assert ridge > 0
                    d, m = h.shape[1], len(p)
                    kkt = np.block([[h.T @ h + ridge*np.eye(d), p.T], [p, np.zeros((m,m))]])
                    rhs = np.vstack([h.T @ r, np.zeros((m, r.shape[1]))])
                    independent = np.linalg.solve(kkt, rhs)[:d]
                    assert energy <= .25*reference
                    assert arm['strict_installed_quarter_budget_satisfied'] == (stored_energy <= .25*reference)
                difference = float(np.linalg.norm(independent-u))
                assert difference <= 1e-8*max(1,np.linalg.norm(u))
                teacher = arm['teacher']
                logp = np.asarray(teacher['teacher_target_log_probabilities'])
                probability = math.exp(float(logp.sum()))
                assert abs(probability-teacher['teacher_path_probability']) <= 1e-15
                assert arm['strict_path_probability_at_least_rho'] == (probability >= .95)
                target = arrays['targets'].tolist()
                assert target[-1] == 0
                greedy_exact = arm['greedy']['generated_tokens'] == target
                assert arm['greedy']['exact_sequence_including_eos'] == greedy_exact
                kl = np.asarray(teacher['target_to_actual_full_vocabulary_kl'])
                bound = np.asarray(teacher['full_vocabulary_kl_error_upper_bound'])
                assert np.max(kl-bound) <= 1e-10 and np.min(kl) >= -1e-10
                for panel in ['protection','retention']:
                    values = np.asarray(arm[panel]['nll_changes'])
                    assert len(values) == (16 if panel == 'protection' else 64)
                    assert abs(values.mean()-arm[panel]['mean_nll_change']) <= 1e-12
                    assert abs(np.abs(values).max()-arm[panel]['max_abs_nll_change']) <= 1e-12
                keep = arm['protection']
                keep_ok = keep['top1_changes']==0 and keep['max_logit_drift']<=1e-5 and keep['max_abs_nll_change']<=2e-5
                pg = protocol['probability_gate']
                probability_ok = (teacher['max_abs_token_log_probability_error']<=pg['max_abs_token_log_probability_error']
                                  and abs(teacher['path_log_probability_error'])<=pg['abs_path_log_probability_error']
                                  and teacher['max_target_to_actual_full_vocabulary_kl']<=pg['max_target_to_actual_full_vocabulary_kl']
                                  and teacher['min_target_to_actual_full_vocabulary_kl']>=-pg['kl_roundoff_tolerance'])
                assert arm['protection_passed'] == keep_ok
                assert arm['probability_boundary_passed'] == probability_ok
                assert arm['joint_boundary_passed'] == (keep_ok and probability_ok and greedy_exact)
                results['records'].append({'case':case,'target_length':len(target),'method':method,
                    'independent_original_coordinate_update_difference':difference,
                    'proposal_energy':energy,'installed_energy':stored_energy,
                    'P_U_max_abs':float(np.max(np.abs(p_residual),initial=0)),
                    'path_probability':probability,'strict_path_probability_at_least_rho':probability>=.95,
                    'probability_boundary_passed':probability_ok,'protection_passed':keep_ok,
                    'greedy_exact':greedy_exact,'joint_boundary_passed':arm['joint_boundary_passed'],
                    'strict_installed_quarter_budget_satisfied':arm['strict_installed_quarter_budget_satisfied'],
                    'retention_nll_change':arm['retention']['mean_nll_change'],
                    'retention_top1_changes':arm['retention']['top1_changes'],
                    'source_arm_sha256':digest(path),'source_candidate_sha256':digest(archive)})
    results['passed'] = len(results['records']) == 8
    results['torch_imported'] = 'torch' in sys.modules
    assert not results['torch_imported']
    destination = source / 'ACTUAL_ORIGINAL_COORDINATE_REVIEW.json'
    with destination.open('x') as stream:
        json.dump(results,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'passed':results['passed'],'records':len(results['records']),
                      'max_update_difference':max(r['independent_original_coordinate_update_difference'] for r in results['records']),
                      'outer_job_wall_sum_seconds':results['probability_outer_job_wall_sum_seconds_including_interruption']}))


if __name__ == '__main__':
    main()
