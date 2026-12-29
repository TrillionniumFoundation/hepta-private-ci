"""Check complete saved theory packages and actual example custody, without rerunning examples."""
from pathlib import Path
import hashlib
import io
import json
import zipfile

P = Path(__file__).parent
B = P.parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def verify_package(root, zip_path, manifest_name):
    mfraw = (root / manifest_name).read_bytes()
    mf = json.loads(mfraw)
    rows = mf['files']
    expected = ({r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in rows}
                if isinstance(rows, list) else dict(rows))
    expected[manifest_name] = pin(mfraw)
    with zipfile.ZipFile(zip_path) as z:
        assert len(z.infolist()) == len(set(z.namelist())) == len(expected)
        assert set(z.namelist()) == set(expected)
        for name, want in expected.items():
            with z.open(name) as f:
                raw = f.read()
                assert not f.read(1)
            assert pin(raw) == want and raw == (root / name).read_bytes()
    return {'manifest': pin(mfraw), 'ZIP': pin(zip_path.read_bytes()), 'members': len(expected)}

anchor = B / 'root_semantic_ndu_anchor_v1'
anchor_check = verify_package(anchor, B / 'root_semantic_ndu_anchor_v1_delivery/COMPLETE.zip', 'FILE_MANIFEST.json')
assert anchor_check['members'] == 19 and anchor_check['manifest']['sha256'] == 'fbba4a198b71bae2c02c4e92a34fbd2a8996549c373f54c2832888a0136534c3'
process = json.loads((anchor / 'actual/PROCESS.json').read_bytes())
output_raw = (anchor / 'actual/stdout.original.bin').read_bytes()
output = json.loads(output_raw)
tool = json.loads((anchor / 'actual/LOCAL_EXEC_TOOL.original.json').read_bytes())
assert process['passed'] and process['returncode'] == tool['exit_code'] == 0
assert process['child_executions'] == 1 and not process['timed_out'] and process['error'] is None
assert pin(output_raw) == process['stdout'] and process['check_count'] == output['check_count'] == len(output['checks']) == 55
assert process['group_count'] == len(output['groups']) == 6 and all(g['passed'] for g in output['groups'])
assert (anchor / 'actual/stderr.original.bin').read_bytes() == b''
assert (anchor / 'actual/SOURCE_BEFORE.json').read_bytes() == (anchor / 'actual/SOURCE_AFTER.json').read_bytes()
before = json.loads((anchor / 'actual/SOURCE_BEFORE.json').read_bytes())
assert before['manifest'] == pin((anchor / 'SOURCE_MANIFEST.json').read_bytes())
for name, want in before['files'].items():
    assert pin((anchor / name).read_bytes()) == want
assert output['limits_observed'] == {'cpu_seconds': [2, 2], 'address_space_bytes': [128 << 20, 128 << 20]}
assert process['observed_combined_cpu_seconds'] <= 2 and process['new_model_calls'] == process['H_calls'] == process['cloud_calls'] == 0
peer = B / 'repo_audit/common_ascent_rounding_and_A_contrast_review_v1'
peer_check = verify_package(peer, peer / 'delivery/REVIEW_ORIGINALS.zip', 'SOURCE_MANIFEST.json')
assert peer_check['members'] == 21 and peer_check['manifest']['sha256'] == 'f65155b33773d56b149371d02ce1669fb07df2d57bf0926cdda485356669699c'
rounding = B / 'runtime_hia/common_ascent_rounding_theory_v1'
rounding_check = verify_package(rounding, peer / 'evidence/ROUNDING_SOURCE.original.zip', 'SOURCE_MANIFEST.json')
assert rounding_check['members'] == 30 and rounding_check['manifest']['sha256'] == '2ec4a4c2ee97f659c907922b7c1653449b5f2d1fdc4f55d2e91f564ef2fbafe6'
a = B / 'ndu_theory/hard_quality_finite_dag_law_v1r1'
a_check = verify_package(a, peer / 'evidence/A_SOURCE.original.zip', 'SOURCE_MANIFEST.json')
assert a_check['members'] == 55 and a_check['manifest']['sha256'] == 'ec4b07840044aa3c9a02f0e73f6dee4c330956829c79e82778478be41153d119'
inputs = B / 'root_hard_quality_finite_dag_v1r1_execution/reviewed_private_inputs_v1'
for name in ('BEFORE.json', 'CONTROL.json', 'ORIGIN_ADMISSION.json', 'ROOT_INPUT.json', 'ROOT_NEW_INPUT_REVIEW.json'):
    assert (peer / 'evidence/input_originals' / name).read_bytes() == (inputs / name).read_bytes()
rational = json.loads((peer / 'evidence/SAVED_RATIONAL_REVIEW.json').read_bytes())
assert len(rational['terminal_rows']) == 18 and len(rational['event_rows']) == 8
assert rational['root_J_raw_Lipschitz_upper'] == ['34942333', '2929766400']
assert all(x['strictly_positive_margin'] for x in rational['event_rows'])
assert rational['whole_grid_or_endpoint_result'] is None
review = {'schema': 'ndu.root-three-theory-review.v1', 'passed': True,
    'anchor_complete': anchor_check, 'independent_peer_complete': peer_check,
    'rounding_nested_complete': rounding_check, 'A_nested_complete': a_check,
    'root_read_full_anchor_proof_example_code_harness_and_actual': True,
    'root_read_full_rounding_theory_formula_code_and_independent_peer': True,
    'root_read_full_A_contrast_proof_and_saved_rational_script': True,
    'independent_peer_read_all_original_word_modules': True,
    'anchor_actual_groups': 6, 'anchor_actual_assertion_records': 55,
    'anchor_actual_child_cpu_seconds': process['child_cpu_seconds'],
    'no_example_rerun_during_root_readback': True,
    'A_fixed_support_active_contrast_dimension': 1, 'A_fixed_support_flat_subspace_dimension': 93,
    'A_Lipschitz_constant_exact': ['34942333', '2929766400'],
    'A_uniform_17_point_grid_actual': None,
    'four_modal_uniform_semantic_drift_actual': None,
    'whole_model_global_optimizer_actual': None,
    'root_math_scope': 'Conditional proofs, complete saved package identity and a single six-group exact finite example execution.'}
(P / 'ROOT_THEORY_REVIEW.json').write_text(json.dumps(review, sort_keys=True, indent=2) + '\n')
print(json.dumps({'passed': True, 'review': pin((P / 'ROOT_THEORY_REVIEW.json').read_bytes()), 'ZIP_members': [19, 21, 30, 55], 'example_runs_added': 0}))
