"""Verify a completed evidence archive, without rerunning the experiment."""
import hashlib
import json
from pathlib import Path
import tarfile


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    for item in manifest['files']:
        raw = (root / item['path']).read_bytes()
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256'], item['path']
    a = json.loads((root / 'primary/RESULT.json').read_text())
    b = json.loads((root / 'independent/RESULT.json').read_text())
    n = json.loads((root / 'native/RESULT.json').read_text())
    assert a['status'] == 'qualified_affine_candidate'
    assert a['candidate_solves'] == 1 and a['gradient_steps'] == a['new_random_draws'] == 0
    assert len(a['changed_q_words']) == 11 and a['action_constraints'] == 651
    assert a['exact_final_feasible'] and not a['exact_internal_2delta_feasible']
    assert len(a['exact_internal_violations']) == 19
    assert [w['fallback_states'] for w in a['guarded_policy']] == [[], [46, 67]]
    assert sum(w['linear_retention']['nonnegative'] for w in a['guarded_policy']) == 792
    assert sum(w['ndu_retention']['nonnegative'] for w in a['guarded_policy']) == 5219
    assert a['guarded_policy'][1]['old_proposal_ndu_retention']['strict_negative'] == 10
    assert b['status'] == 'PASS' and b['all_exact_scalar_and_record_comparisons_passed']
    assert b['producer_result_sha256'] == sha((root / 'primary/RESULT.json').read_bytes())
    assert b['candidate_sha256'] == a['candidate_sha256']
    assert n['status'] == 'execution_completed' and n['all_target_actions_match']
    assert n['owner']['accepted'] and n['owner']['restored_original_bytes']
    assert not n['full_Q32_NDU_claimed'] and not n['independent_holdout']
    assert not n['active_pointer_changed']
    assert len(n['checks']) == 39 and all(x['passed'] for x in n['checks'])
    files = json.loads((root / 'native/EVIDENCE_MANIFEST.json').read_text())['files']
    with tarfile.open(root / 'native/native-evidence.tar.xz', 'r:xz') as archive:
        for item in files:
            raw = archive.extractfile(item['path']).read()
            assert len(raw) == item['bytes'] and sha(raw) == item['sha256'], item['path']
    print(json.dumps({'status': 'PASS', 'manifest_files': len(manifest['files']), 'native_archive_files': len(files), 'private_input_scientific_replay': False, 'new_model_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
