"""Verify the published bounded Q147 archive; no fitting or model execution."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def read(root, name):
    return json.loads((root / name).read_text())


def main():
    root = Path(__file__).resolve().parent
    manifest = read(root, 'MANIFEST.json')
    for item in manifest['files']:
        p = (root / item['path']).resolve()
        assert p.is_relative_to(root)
        raw = p.read_bytes()
        assert len(raw) == item['bytes']
        assert hashlib.sha256(raw).hexdigest() == item['sha256'], item['path']
    primary = read(root, 'compiler/output/RESULT.json')
    assert primary['action_constraints'] == 651 and primary['candidate_solves'] == 1
    assert len(primary['changed_q_words']) == 46 and primary['gradient_updates'] == 0
    assert primary['exact_original_delta_feasible'] and not primary['exact_final_violations']
    assert not primary['exact_internal_2delta_feasible'] and len(primary['exact_internal_violations']) == 18
    native = read(root, 'native/RESULT.json')
    assert native['native_quality_qualified'] and native['B49_retention_qualified']
    assert native['owner']['accepted'] and native['owner']['restored_original_bytes']
    assert len(native['combined_changed_word_indices']) == 58
    ablation = read(root, 'ablation/SUMMARY.json')
    assert ablation['native_calls'] == 62 and ablation['returned_state_rows'] == 49104
    cases = {v['name']: v for v in ablation['variants']}
    assert len(cases) == 62 and not cases['q_only']['cohort_accepted']
    assert F(cases['q_only']['diagnostic_mean_gain']['hi']) < 0
    assert cases['combined']['cohort_accepted'] and cases['combined']['target_mismatches'] == 0
    accepted_loo = {n for n, v in cases.items() if n.startswith('leave_out_') and v['cohort_accepted']}
    assert accepted_loo == {'leave_out_4237', 'leave_out_4243', 'leave_out_4255'}
    assert all(v['target_mismatches'] > 0 for n, v in cases.items() if n.startswith('leave_out_'))
    anchor = read(root, 'anchor/RESULT.json')
    assert anchor['status'] == 'completed' and anchor['native_reader_calls'] == 6
    assert anchor['returned_state_rows'] == 4752 and anchor['law_identical_across_variants']
    cells = {v['name']: v for v in anchor['variants']}
    assert len(cells) == 6
    assert {n for n, v in cells.items() if v['cohort_quality']['accepted']} == {'compiled_q_compiled_b'}
    assert cells['compiled_q_compiled_b']['changed_words_from_trained'] == 159
    assert cells['compiled_q_compiled_b']['changed_words_from_derived'] == 58
    assert F(cells['trained_q_compiled_b']['diagnostic_mean_root_gain']['hi']) < 0
    gradient = read(root, 'gradient_followup/TRAINING_AGGREGATE.json')
    equality = read(root, 'gradient_followup/QUALITY_EQUALITY.json')
    assert gradient['iterations'] == 52000
    assert F(gradient['internal_squared_hinge_loss_exact']) == 0
    assert gradient['final_delta_constraints_pass'] and gradient['exact_budgets_pass']
    assert not gradient['lp_candidate_used_in_training']
    assert equality['all_three_canonical_quality_objects_equal']
    provenance = read(root, 'provenance/TRAINING_RECOVERY.json')
    assert len(provenance['baseline_numeric_or_structural_differences']) == 147
    assert provenance['original_model']['sha256'] != provenance['native_baseline_model']['sha256']
    print(json.dumps({'archive_files_verified': len(manifest['files']),
                      'cross_file_results_consistent': True, 'private_models_executed': 0,
                      'candidate_fits': 0, 'generalization_claimed': False}))


if __name__ == '__main__':
    main()
