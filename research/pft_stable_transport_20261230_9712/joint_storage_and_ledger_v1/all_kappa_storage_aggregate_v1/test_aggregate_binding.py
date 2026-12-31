"""Synthetic metadata binding and complete operator CLI qualification only."""
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import aggregate_binding as binding
import aggregate_runner as runner
import aggregate_operator as operator

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
COUNTS = dict(cases_attempted=0, cases_completed=0, cases_passed=0, cases_failed=0,
              validation_calls_attempted=0, validation_calls_completed=0,
              CLI_attempted=0, CLI_completed=0, synthetic_core_calls_observed=0,
              real_NPZ_reads=0, model_forwards=0, actual_candidate_constructions=0)
CASES, VALIDATION_TRACES, CLI_RECEIPTS = [], [], []


def rec(q):
    q = F(q)
    return {'numerator_hex': hex(q.numerator), 'denominator_hex': hex(q.denominator)}


def digest(data): return hashlib.sha256(data).hexdigest()
def encoded(obj): return (json.dumps(obj, sort_keys=True, indent=2) + '\n').encode()


def spec(path):
    data = path.read_bytes()
    return {'path': str(path), 'bytes': len(data), 'sha256': digest(data)}


def source_specs():
    mapping = {'binding': ROOT / 'aggregate_binding.py', 'runner': ROOT / 'aggregate_runner.py',
        'operator': ROOT / 'aggregate_operator.py', 'core': BASE / 'all_kappa_storage_v1/all_kappa_bounds.py',
        'storage_theory': BASE / 'all_kappa_storage_v1/THEORY_ZH.md',
        'gain_source': BASE / 'kappa_gain_bound_v1/compute_actual_gain_bound.py',
        'gain_theory': BASE / 'kappa_gain_bound_v1/THEORY_ZH.md',
        'gain_review': BASE / 'convex_joint_peer_v1/AGGREGATE_KAPPA_GAIN_BOUND_V1_ZH.md'}
    return {role: spec(path) for role, path in mapping.items()}


def fixture(sources):
    hashes = {name: digest(name.encode()) for name in binding.ARTIFACTS}
    parent = digest(b'synthetic-parent')
    norms = {k: rec(v) for k, v in dict(a0=2, a1=0, v=1, w=1, parent_body=0, parent_head=0).items()}
    dimensions = {'feature': 2, 'selected': 1, 'constraints': 1}
    scope = {'left': rec(0), 'right': rec(1), 'has_positive_u': True, 'full_positive_domain_covered': True}
    def entry(alias, checksum):
        return {'alias': alias, 'attempted': True, 'completed': True,
                'identity_qualified': True, 'python_read_bytes': 10, 'sha256': checksum}
    shared = [entry(name, digest(name.encode())) for name in ['original:freeze', 'global:freeze', 'strict:freeze']]
    shared += [entry(name, hashes[name]) for name in sorted(binding.ARTIFACTS - {'input'})]
    shared += [{**e, 'alias': 'post:' + e['alias']} for e in list(shared)]
    audit = {'status': 'completed', 'completed': True, 'used_arrays_unchanged': True,
        'post_binding_attempted': True, 'post_binding_completed': True,
        'finite_pipeline_candidate_evidence_bound': True, 'candidate_constructions': 0,
        'model_forwards': 0, 'optimizer_calls': 0, 'artifact_sha256': hashes,
        'parent_id': parent, 'inherited_provenance_bindings': 90}
    ua = dict(audit, file_read_ledger=copy.deepcopy(shared) + [entry('input', hashes['input']), entry('post:input', hashes['input'])],
        original_base_selected_norms_not_effective_head=True, ideal_lower_inherited_from_bound_solver=True,
        stored_candidate_energy_inherited_from_bound_strict_witness=True,
        output={'dimensions': dimensions, 'squared_norms': norms, 'candidate_energy': rec(2),
                'candidate_u': rec(1), 'ideal_global_lower': rec(2)})
    ka = dict(audit, file_read_ledger=copy.deepcopy(shared), exact_cross_gram_and_head_square_recomputed=True,
        physical_head_mapping_inherited_from_bound_construction_and_strict=True,
        old_ideal_lower_transferred_to_all_feasible_kappa=False, all_kappa_ideal_lower=None,
        old_selector_ideal_lower=rec(2), private_column_count=1, private_energy_line_count=1,
        output={'c': rec(1), 'scope': copy.deepcopy(scope), 'gvv_zero_energy_independent': False,
            'all_energy_lines_dominated': False, 'minimal_selector_is_joint_optimal_on_domain': False,
            'global_minimum_slack': rec(-1), 'work': {'violating_columns': 1, 'input_columns': 1,
                'dominated_columns': 0, 'columns_completed': 1, 'energy_lines_completed': 1, 'hulls_completed': 1,
                'critical_points_attempted': 2, 'critical_points_completed': 2,
                'positive_witnesses_attempted': 1, 'positive_witnesses_completed': 1}})
    uniform = {'schema': 'hepta.uniform-storage.public-result.v1', 'status': 'bounded_frozen_storage_family',
        'source_request_bindings_unchanged': True, 'audit_calls_attempted': 1, 'audit_calls_completed': 1, 'file_audit': ua}
    kappa = {'schema': 'hepta.kappa-domination.public-result.v1', 'status': 'domination_violated',
        'source_request_bindings_unchanged': True, 'audit_calls_attempted': 1, 'audit_calls_completed': 1, 'file_audit': ka}
    proofs = {name: {'bytes': sources[alias]['bytes'], 'sha256': sources[alias]['sha256']}
              for name, alias in {'calculation': 'gain_source', 'theory': 'gain_theory', 'independent_review': 'gain_review'}.items()}
    gain = {'schema': 'hepta.all-kappa-ideal.aggregate-gain-bound.v1', 'status': 'completed',
        'source_and_input_identities_unchanged': True, 'source_before': copy.deepcopy(proofs), 'source_after': copy.deepcopy(proofs),
        'parent_id': parent, 'artifact_sha256': copy.deepcopy(hashes), 'inherited_provenance_bindings': 90,
        'dimensions': copy.deepcopy(dimensions), 'squared_norms': copy.deepcopy(norms),
        'candidate_energy': rec(2), 'candidate_u': rec(1), 'scope': copy.deepcopy(scope),
        'ideal_lower_scope': 'all_feasible_kappa', 'formula': 'L_all = max(0, L_h - g * V * max(0,-s)^2)',
        'g': rec(1), 's': rec(-1), 'V': 1, 'total_columns': 1, 'dominated_columns': 0, 'L_h': rec(2),
        'maximum_deficit': rec(1), 'gain_upper': rec(1), 'L_all': rec(1),
        'original_domination_passed': False, 'original_unmodified_lower_transfer_valid': False,
        'whole_model_optimality_claimed': False, 'all_F32_parameter_optimality_claimed': False,
        'additive_corrected_full_positive_domain_lower_valid': True,
        'requires_sealed_same_geometry_audits_and_gain_theorem': True,
        'finite_pipeline_candidate_evidence_inherited': True, 'new_candidates': 0, 'NPZ_reads': 0,
        'model_forwards': 0, 'optimizer_calls': 0, 'packet_decodes': 0,
        'work': {'rational_operations_attempted': 5, 'rational_operations_completed': 5}}
    expected = {'parent_id': parent, 'artifact_sha256': hashes, 'dimensions': dimensions, 'squared_norms': norms,
        'candidate_energy': rec(2), 'candidate_u': rec(1), 'violating_columns': 1, 'total_columns': 1,
        'shared_ledger_bindings': len(shared), 'inherited_provenance_bindings': 90}
    protocol = {'schema': 'hepta.all-kappa-storage.aggregate-protocol.v1', 'mode': 'synthetic_qualification',
                'request_id': 'synthetic-binding-controls', 'profile': operator.PROFILE,
                'sources': sources, 'expected': copy.deepcopy(expected), 'inputs': {}}
    docs = {'uniform': uniform, 'kappa': kappa, 'gain': gain}
    return docs, protocol


def seal_docs(docs, protocol, directory=None):
    inputs = {}
    for role in ['uniform', 'kappa']:
        data = encoded(docs[role])
        inputs[role] = {'bytes': len(data), 'sha256': digest(data)}
        if directory is not None:
            path = directory / (role + '.json'); path.write_bytes(data); inputs[role]['path'] = str(path)
    docs['gain']['inputs'] = {k: {z: v[z] for z in ['bytes', 'sha256']} for k, v in inputs.items()}
    data = encoded(docs['gain']); inputs['gain'] = {'bytes': len(data), 'sha256': digest(data)}
    if directory is not None:
        path = directory / 'gain.json'; path.write_bytes(data); inputs['gain']['path'] = str(path)
    protocol['inputs'] = inputs


def fresh_work():
    return dict.fromkeys(['semantic_checks_attempted', 'semantic_checks_completed', 'exact_records_attempted',
        'exact_records_completed', 'gain_arithmetic_attempted', 'gain_arithmetic_completed'], 0)


def validation_control(sources, mutate=None, after_seal=False):
    docs, protocol = fixture(sources)
    if mutate is not None and not after_seal: mutate(docs, protocol)
    seal_docs(docs, protocol)
    if mutate is not None and after_seal: mutate(docs, protocol)
    work = fresh_work(); COUNTS['validation_calls_attempted'] += 1
    item = {'expected': 'success' if mutate is None else 'rejection', 'work': work}
    VALIDATION_TRACES.append(item)
    try:
        params, report = binding.validate(docs['uniform'], docs['kappa'], docs['gain'], protocol, work)
        COUNTS['validation_calls_completed'] += 1
        item['outcome'] = 'completed'
        assert mutate is None and params['L_all'] == 1 and report['shared_source_ledger_identities_verified'] == 24
        assert work['gain_arithmetic_attempted'] == work['gain_arithmetic_completed'] == 5
    except binding.BindingError as error:
        item.update(outcome='rejected', error=str(error))
        assert mutate is not None
    assert json.dumps(work)


def strict_loader_controls():
    for raw in [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":1e9999}']:
        try: runner.strict_json(raw)
        except ValueError: continue
        raise AssertionError('unsafe JSON accepted')


def byte_failure_control(directory):
    path = directory / 'corrupt-source.txt'; path.write_bytes(b'known')
    state = {'work': {'file_reads_attempted': 0, 'file_reads_completed': 0, 'python_file_bytes_read': 0}, 'file_read_ledger': []}
    try: runner.read_frozen('synthetic', {'path': str(path), 'bytes': 5, 'sha256': '0' * 64}, state, 10)
    except ValueError: pass
    else: raise AssertionError('corrupt bytes accepted')
    assert state['work'] == {'file_reads_attempted': 1, 'file_reads_completed': 0, 'python_file_bytes_read': 5}
    assert state['file_read_ledger'][0]['python_read_bytes'] == 5


def cli_control(sources, directory, reject=False):
    directory.mkdir()
    docs, protocol = fixture(sources)
    if reject: docs['gain']['scope']['left'] = rec(F(1, 2))
    seal_docs(docs, protocol, directory)
    protocol['request_id'] = 'synthetic-cli-reject' if reject else 'synthetic-cli-success'
    protocol_path = directory / 'protocol.json'; protocol_raw = encoded(protocol); protocol_path.write_bytes(protocol_raw)
    request = {'request_id': protocol['request_id'], 'protocol_path': str(protocol_path),
        'protocol_bytes': len(protocol_raw), 'protocol_sha256': digest(protocol_raw), 'output_directory': str(directory / 'output')}
    COUNTS['CLI_attempted'] += 1
    started = time.monotonic()
    process = subprocess.run([sys.executable, '-B', str(ROOT / 'aggregate_operator.py')], input=encoded(request), capture_output=True, timeout=45)
    COUNTS['CLI_completed'] += 1
    outer = json.loads((directory / 'output/OPERATOR_RECEIPT.private.json').read_text())
    public = json.loads((directory / 'output/AGGREGATE_RESULTS.public.json').read_text())
    observed = public['work']['core_calls_attempted']
    COUNTS['synthetic_core_calls_observed'] += observed
    CLI_RECEIPTS.append({'case': 'reject' if reject else 'success', 'operator': outer,
                        'public_result': public, 'outer_test_wall_seconds': time.monotonic() - started,
                        'captured_stdout': process.stdout.decode(), 'captured_stderr_bytes': len(process.stderr)})
    assert outer['subprocess_attempted'] == outer['subprocess_started'] == outer['subprocess_completed'] == 1
    assert not process.stderr
    if reject:
        assert process.returncode == 1 and public['status'] == 'failed' and observed == 0
        assert public['error_type'] == 'BindingError' and public['error'] == 'gain full positive domain absent'
        assert public['work']['semantic_checks_attempted'] > public['work']['semantic_checks_completed']
    else:
        assert process.returncode == 0 and public['status'] == 'bounded_all_feasible_kappa_storage_family'
        assert observed == public['work']['core_calls_completed'] == 1 and public['source_request_bindings_unchanged'] is True
        assert public['actual_instantiation_completed'] is False and public['work']['source_post_checks_completed'] == 8
        assert public['work']['input_post_checks_completed'] == 3
        assert F(int(public['output']['stored_family_energy_lower']['numerator_hex'], 16), int(public['output']['stored_family_energy_lower']['denominator_hex'], 16)) > 0


def case(name, fn):
    COUNTS['cases_attempted'] += 1
    try:
        fn(); CASES.append({'name': name, 'status': 'passed'}); COUNTS['cases_passed'] += 1
    except BaseException as error:
        CASES.append({'name': name, 'status': 'failed', 'error_type': type(error).__name__, 'error': str(error)}); COUNTS['cases_failed'] += 1
    COUNTS['cases_completed'] += 1


def main():
    started = time.monotonic(); sources = source_specs()
    def test(name, mutate, after=False):
        case(name, lambda: validation_control(sources, mutate, after))
    case('valid_exact_metadata_binding_without_core', lambda: validation_control(sources))
    test('reject_parent_mismatch', lambda d,p: d['kappa']['file_audit'].__setitem__('parent_id', '0' * 64))
    test('reject_ten_artifact_mismatch', lambda d,p: d['kappa']['file_audit']['artifact_sha256'].__setitem__('coefficients', '0' * 64))
    test('reject_gain_six_norm_mismatch', lambda d,p: d['gain']['squared_norms'].__setitem__('a0', rec(3)))
    test('reject_candidate_energy_mismatch', lambda d,p: d['gain'].__setitem__('candidate_energy', rec(3)))
    test('reject_candidate_u_mismatch', lambda d,p: d['gain'].__setitem__('candidate_u', rec(F(1,2))))
    test('reject_domain_not_full', lambda d,p: d['kappa']['file_audit']['output']['scope'].__setitem__('left', rec(F(1,2))))
    test('reject_violation_count_mismatch', lambda d,p: d['kappa']['file_audit']['output']['work'].__setitem__('violating_columns', 0))
    test('reject_slack_mismatch', lambda d,p: d['gain'].__setitem__('s', rec(-2)))
    test('reject_g_mismatch', lambda d,p: d['gain'].__setitem__('g', rec(2)))
    test('reject_gain_input_identity_mismatch', lambda d,p: d['gain']['inputs']['uniform'].__setitem__('sha256', '0' * 64), True)
    test('reject_gain_proof_source_mismatch', lambda d,p: (d['gain']['source_before']['theory'].__setitem__('sha256', '0' * 64), d['gain']['source_after']['theory'].__setitem__('sha256', '0' * 64)))
    test('reject_exact_gain_arithmetic_mismatch', lambda d,p: d['gain'].__setitem__('gain_upper', rec(2)))
    test('reject_exact_corrected_lower_mismatch', lambda d,p: d['gain'].__setitem__('L_all', rec(F(1,2))))
    test('reject_shared_source_ledger_mismatch', lambda d,p: d['kappa']['file_audit']['file_read_ledger'][0].__setitem__('sha256', '0' * 64))
    test('reject_original_lower_mismatch', lambda d,p: d['gain'].__setitem__('L_h', rec(3)))
    test('reject_noncanonical_rational', lambda d,p: d['gain'].__setitem__('L_all', {'numerator_hex':'0x2','denominator_hex':'0x2'}))
    test('reject_changed_gain_source_after', lambda d,p: d['gain']['source_after']['calculation'].__setitem__('sha256', '0' * 64))
    test('reject_old_transfer_promoted', lambda d,p: d['gain'].__setitem__('original_unmodified_lower_transfer_valid', True))
    case('strict_JSON_rejects_duplicates_nonfinite', strict_loader_controls)
    with tempfile.TemporaryDirectory(prefix='all-kappa-binding-', dir=str(ROOT)) as directory:
        path = Path(directory)
        case('byte_failure_preserves_actual_read_count', lambda: byte_failure_control(path))
        case('complete_operator_stdin_buffer_success', lambda: cli_control(sources, path / 'success'))
        case('complete_operator_stdin_buffer_semantic_rejection', lambda: cli_control(sources, path / 'rejection', True))
    result = {'schema': 'hepta.all-kappa-storage.aggregate-binding-qualification.v1',
        'status': 'passed' if COUNTS['cases_failed'] == 0 else 'failed', 'counts': COUNTS,
        'cases': CASES, 'validation_traces': VALIDATION_TRACES, 'CLI_receipts': CLI_RECEIPTS,
        'source_identities': {k: {z: v[z] for z in ['bytes','sha256']} for k,v in sources.items()},
        'inner_wall_seconds': time.monotonic() - started,
        'scope': 'synthetic public metadata only; old mathematical controls not rerun; no actual aggregate invocation'}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
