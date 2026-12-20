"""Independent NumPy-only audit of saved stored-head refinement observations."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE/'actual_run_v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive(path):
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name].copy() for name in data.files}


def close(a, b, tolerance=2e-12):
    a, b = np.asarray(a), np.asarray(b)
    assert a.shape == b.shape
    difference = float(np.max(np.abs(a-b), initial=0.))
    assert difference <= tolerance, (difference, tolerance)
    return difference


def words(a, b):
    assert a.dtype == b.dtype == np.float32 and a.shape == b.shape
    count = int(np.count_nonzero(a.view(np.uint32) != b.view(np.uint32)))
    assert count == 0
    return count


def logsoftmax(z):
    z = z.astype(np.float64)
    z -= z.max(axis=1, keepdims=True)
    return z-np.log(np.exp(z).sum(axis=1, keepdims=True))


def main():
    started = time.monotonic()
    sources = [p for p in RUN.iterdir() if p.is_file()]
    sources += [HERE/'SOURCE_FREEZE.json', HERE/'PROTOCOL.json',
                HERE.parent/'output_margin/INPUTS.npz']
    before = {str(p): sha(p) for p in sources}
    result = json.loads((RUN/'RESULTS.json').read_text())
    receipt = json.loads((RUN/'EXECUTION_RECEIPT.json').read_text())
    assert result['complete'] and result['integrity_errors'] == []
    assert result['sources_inputs_unchanged'] and result['model_files_unchanged']
    assert receipt['returncode'] == 0 and not receipt['timed_out']
    assert result['source_freeze_sha256'] == sha(HERE/'SOURCE_FREEZE.json')
    assert receipt['source_commit'] == 'b2b46912e05f1211b4f34ed241a3f9d5eebcf227'
    assert result['head_refinement'] == json.loads((RUN/'HEAD_REFINEMENT.json').read_text())
    candidate = archive(RUN/'selected_candidate.npz')
    corrections = archive(RUN/'CORRECTION_ARRAYS.npz')
    residuals = archive(RUN/'P_RESIDUALS.npz')
    head = archive(RUN/'HEAD_OBSERVATIONS.npz')
    full = archive(RUN/'FULL_MODEL_OBSERVATIONS.npz')
    inputs = archive(HERE.parent/'output_margin/INPUTS.npz')
    commitment = json.loads((RUN/'SELECTION_COMMITTED.json').read_text())
    assert commitment['selected_candidate_sha256'] == sha(RUN/'selected_candidate.npz')
    assert not commitment['full_model_loaded_before_commit'] and not commitment['retention_read_before_commit']
    assert result['full_model_validation']['selection_was_committed_before_model_loading']
    assert commitment['selected_step'] == 1 and result['head_refinement']['correction_attempts'] == 1
    p = candidate['protection_hidden'].astype(np.float64)
    words(candidate['protection_hidden'], full['protection_hidden'])
    writable = candidate['writable']; mask = np.ones(50304, dtype=bool); mask[writable] = False
    error = (full['original_failed_logits'].astype(np.float64)-full['parent_logits'].astype(np.float64))[:, writable]
    independent_delta = np.linalg.lstsq(p, -error, rcond=1e-12)[0]
    delta_error = close(independent_delta, corrections['attempt_01_continuous_delta'], 1e-18)
    rounded = (candidate['initial_rows'].astype(np.float64)+independent_delta.T).astype(np.float32)
    words(rounded, candidate['selected_rows'])
    words(rounded, corrections['attempt_01_rounded_rows'])
    effective = (candidate['selected_rows'].astype(np.float64)-candidate['initial_rows'].astype(np.float64)).T
    close(effective, corrections['attempt_01_effective_delta'], 0.)
    initial_u = (candidate['initial_rows'].astype(np.float64)-candidate['parent_rows'].astype(np.float64)).T
    selected_u = (candidate['selected_rows'].astype(np.float64)-candidate['parent_rows'].astype(np.float64)).T
    close(p@initial_u, residuals['initial_stored'])
    close(p@selected_u, residuals['selected_stored'])
    close(p@effective, residuals['net_stored_correction'])
    cancellation_error = close(p@independent_delta, -error)
    rounding_identity_error = close(p@effective+error, p@(effective-independent_delta))
    labels = inputs['protection_labels']; parent_logp = logsoftmax(full['parent_logits'])
    parent_nll = -parent_logp[np.arange(16), labels]
    records = []
    arms = {a['role']: a for a in result['full_model_validation']['installations']}
    for role in ['parent', 'original_failed', 'selected']:
        logits = full[role+'_logits']; words(head[role], logits)
        if role == 'parent':
            continue
        words(logits[:, mask], full['parent_logits'][:, mask])
        logp = logsoftmax(logits); nll = -logp[np.arange(16), labels]
        drift = np.max(np.abs(logits.astype(np.float64)-full['parent_logits'].astype(np.float64)), axis=1)
        kl = np.sum(np.exp(parent_logp)*(parent_logp-logp), axis=1)
        stored = arms[role]['protection']
        assert hashlib.sha256(logits.tobytes()).hexdigest() == stored['actual_full_vocabulary_logits_sha256']
        close(drift, stored['row_max_logit_drift'], 0.)
        close(nll-parent_nll, stored['nll_changes'], 1e-13)
        close(kl, stored['forward_kl'], 1e-12)
        top1_changes = int(np.count_nonzero(np.argmax(logits, axis=1) != np.argmax(full['parent_logits'], axis=1)))
        passed = bool(drift.max() <= 1e-5 and np.max(np.abs(nll-parent_nll)) <= 2e-5 and top1_changes == 0)
        assert passed == arms[role]['protection_passed']
        records.append({'role': role, 'protected_max_logit_drift': float(drift.max()),
                        'protected_max_abs_NLL_change': float(np.max(np.abs(nll-parent_nll))),
                        'protected_top1_changes': top1_changes, 'protection_passed': passed,
                        'helper_vs_full_model_F32_word_differences': 0,
                        'nonwritable_F32_word_differences': 0})
    selected = arms['selected']; greedy = selected['greedy']
    assert greedy['generated_tokens'] == inputs['case_03_target'].tolist()
    assert len(greedy['target_margins']) == 33 and min(greedy['target_margins']) >= .5
    assert greedy['exact_sequence_including_eos'] and selected['target_passed']
    assert result['full_model_validation']['model_counts'] == {
        'backbone_calls': 44, 'head_calls': 44, 'prompts': 209, 'input_tokens': 27280}
    assert result['head_refinement']['stored_head_calls'] == 3
    assert all(a['parent_restored'] for a in arms.values())
    assert result['full_model_validation']['final_parent_restored']
    assert result['full_model_validation']['repair_confirmed']
    assert result['original_result_remains_failed'] and not result['original_QP_optimality_claim']
    assert {str(p): sha(p) for p in sources} == before
    report = {'schema': 'pft.stored-head-actual-independent-readback.v1', 'passed': True,
              'source_commit': receipt['source_commit'], 'source_freeze_sha256': result['source_freeze_sha256'],
              'records': records, 'independent_delta_max_difference': delta_error,
              'continuous_cancellation_max_error': cancellation_error,
              'rounding_residual_identity_max_error': rounding_identity_error,
              'selected_real_P_U_max_abs': float(np.abs(p@selected_u).max()),
              'selected_energy': float(np.sum(selected_u**2)/2),
              'extra_stored_correction_energy': float(np.sum(effective**2)/2),
              'target_tokens_including_eos': 33, 'saved_greedy_minimum_margin': min(greedy['target_margins']),
              'old_observation_delta_NLL': selected['retention']['mean_nll_change'],
              'scientific_backbone_calls': 44, 'scientific_head_calls': 44, 'scientific_stored_head_calls': 3,
              'scientific_wall_seconds': result['wall_seconds'], 'outer_wall_seconds': receipt['wall_seconds'],
              'review_model_loads': 0, 'review_model_forwards': 0, 'review_checkpoint_head_reads': 0,
              'new_actual_greedy_or_retention_run': False,
              'restoration_scope': 'Independently check recorded terminal/restoration fields, not re-execute old model state.',
              'optimization_scope': 'Correction targets measured F32 logits and can change real P U; no original QP optimality claim.',
              'source_results_unchanged': True, 'input_sha256': before,
              'review_script_sha256': sha(Path(__file__)), 'review_wall_seconds': time.monotonic()-started}
    output = HERE/'actual_readback_v1'; output.mkdir(exist_ok=False)
    (output/'INDEPENDENT_READBACK.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'input_sha256'}, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
