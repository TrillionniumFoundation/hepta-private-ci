#!/usr/bin/env python3
"""Portable derivative of the once-executed saved-artifact review script.

The original review ran from metadata/review_saved_hia_measurements.py. This
portable entry was derived afterward and was not additionally executed during
that review. Its comparison, hashing and static ELF inspection algorithms are
preserved. It never executes HIA, native code, evaluation, or a solver.

Inputs are the published HIA files beside this script. The preserved
HIA_SAVED_REVIEW_R0.json supplies the original artifact references and historical
retrieval facts that originally came from the private handoff metadata. This
entry checks saved-file consistency; it does not repeat the historical download
or establish a new trust root. If explicitly run later, it writes a separate
HIA_SAVED_REVIEW_REPRODUCED_R0.json and leaves the original review unchanged.
"""

import base64
import collections
import hashlib
import json
from pathlib import Path
import re
import struct


ROOT = Path(__file__).resolve().parent
PRESERVED_REVIEW = json.loads((ROOT / 'HIA_SAVED_REVIEW_R0.json').read_bytes())
PRESERVED_HASHES = {item['file']: item['sha256'] for item in PRESERVED_REVIEW['source_files']}
HANDOFF = {
    'artifact': PRESERVED_REVIEW['retrieval']['artifact'],
    'catalog_sha256': PRESERVED_REVIEW['identity']['installation']['catalog_sha256'],
    'original_artifact_files': {
        name: PRESERVED_HASHES[name]
        for name in (
            'HIA_BUILD_ARTIFACT_R0.json',
            'HIA_CANDIDATE_ARTIFACT_R0.json',
            'HIA_NATIVEVERIFY_ARTIFACT_R0.json',
        )
    },
    'evaluation_artifact': PRESERVED_REVIEW['identity']['evaluation_receipt'],
    'object_artifact': PRESERVED_REVIEW['identity']['object'],
    'native_artifact': PRESERVED_REVIEW['identity']['native'],
    'expected_cases': PRESERVED_REVIEW['counts']['unique_workload_cases'],
    'cost_ledger_original_reference': PRESERVED_REVIEW['cost_history_review']['global_cost_ledger_original_reference_only'],
    'pending_operation': PRESERVED_REVIEW['retrieval']['initial_pending_operation'],
}


def load(name):
    return json.loads((ROOT / name).read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_info(name):
    raw = (ROOT / name).read_bytes()
    return {'file': name, 'bytes': len(raw), 'sha256': digest(raw)}


def worker_result(name):
    value = load(name)
    assert value['complete'] is True
    assert value['response']['status'] == 'completed'
    assert value['catalog_sha256'] == HANDOFF['catalog_sha256']
    return value['response']['result']


def elf_info(name):
    encoded = b''.join((ROOT / name).read_bytes().split())
    data = base64.b64decode(encoded, validate=True)
    assert base64.b64encode(data) == encoded
    assert data[:6] == b'\x7fELF\x02\x01'
    header = struct.unpack_from('<HHIQQQIHHHHHH', data, 16)
    kind, machine = header[0], header[1]
    shoff, shsize, shnum, shstr = header[5], header[10], header[11], header[12]
    assert shsize == 64 and shoff + shnum * shsize <= len(data)
    sections = [struct.unpack_from('<IIQQQQIIQQ', data, shoff + i * 64) for i in range(shnum)]
    string_section = sections[shstr]
    strings = data[string_section[4]:string_section[4] + string_section[5]]
    text_sections = []
    symbols = []
    for section in sections:
        name_at = section[0]
        name_end = strings.index(b'\0', name_at)
        section_name = strings[name_at:name_end].decode()
        if section_name == '.text':
            payload = data[section[4]:section[4] + section[5]]
            assert len(payload) == section[5]
            text_sections.append({'bytes': len(payload), 'sha256': digest(payload)})
        if section[1] in (2, 11):
            assert section[9] == 24 and section[5] % 24 == 0
            string_table = sections[section[6]]
            table = data[string_table[4]:string_table[4] + string_table[5]]
            for offset in range(section[4], section[4] + section[5], 24):
                name_at, info, other, index, value, size = struct.unpack_from('<IBBHQQ', data, offset)
                name_end = table.index(b'\0', name_at)
                symbol = table[name_at:name_end].decode()
                if info >> 4 in (1, 2):
                    symbols.append({'table': section_name, 'name': symbol, 'defined': index != 0,
                                    'type': info & 15, 'bind': info >> 4, 'size': size})
    return {'file': name, 'decoded_bytes': len(data), 'decoded_sha256': digest(data),
            'format': 'ELF64 little-endian', 'elf_type': kind, 'machine': machine,
            'text_sections': text_sections, 'symbols': symbols}


measurement_raw = (ROOT / 'HIA_MEASUREMENTS_R0.json').read_bytes()
assert digest(measurement_raw) == HANDOFF['artifact']['sha256']
measurement = json.loads(measurement_raw)
workload = load('HIA_WORKLOAD_R0.json')
protocol = load('HIA_PROTOCOL_R0.json')
evaluation = load('HIA_EVALUATION_R0.json')
candidate = load('HIA_CANDIDATE_ARTIFACT_R0.json')
build = load('HIA_BUILD_ARTIFACT_R0.json')
native_verification = load('HIA_NATIVEVERIFY_ARTIFACT_R0.json')
cost_policy = load('HIA_COST_POLICY_R0.json')
objective = load('HIA_OBJECTIVE_R0.json')
retrieval = {
    'complete': PRESERVED_REVIEW['retrieval']['exact_sha256_match'],
    'next_cursor': PRESERVED_REVIEW['retrieval']['next_cursor'],
    'page_count': PRESERVED_REVIEW['retrieval']['pages'],
}
assert retrieval['complete'] is True and retrieval['next_cursor'] is None

for name, expected in HANDOFF['original_artifact_files'].items():
    assert file_info(name)['sha256'] == expected
for name, expected in protocol['sources'].items():
    assert file_info(name)['sha256'] == expected
assert file_info('HIA_EVALUATION_R0.json')['sha256'] == HANDOFF['evaluation_artifact']['sha256']

candidate_result = worker_result('HIA_CANDIDATE_WORKER_REPORT_R0.json')
core_result = worker_result('HIA_COREVERIFY_WORKER_REPORT_R0.json')
native_result = worker_result('HIA_NATIVEVERIFY_WORKER_REPORT_R0.json')
evaluate_result = worker_result('HIA_EVALUATE_WORKER_REPORT_R0.json')
workload_result = worker_result('HIA_WORKLOAD_WORKER_REPORT_R0.json')
objective_result = worker_result('HIA_OBJECTIVE_WORKER_REPORT_R0.json')
core_ref = candidate_result['candidate']
core_sha = file_info('HIA_CANDIDATE_ARTIFACT_R0.json')['sha256']
assert core_sha == core_ref['sha256'] == build['core_sha256']
assert build['candidate'] == core_ref == core_result['candidate'] == native_result['candidate']
assert native_verification['candidate'] == core_ref
assert native_verification['candidate_core_sha256'] == core_sha
assert evaluation['baseline_core_sha256'] == evaluation['candidate_core_sha256'] == core_sha
assert evaluation['measurements'] == evaluate_result['measurements'] == HANDOFF['artifact']
assert evaluate_result['evaluation_receipt'] == HANDOFF['evaluation_artifact']
assert build['native_artifact'] == evaluation['baseline_artifact'] == evaluation['candidate_artifact']
assert measurement['baseline_artifact'] == measurement['candidate_artifact'] == build['native_artifact']
assert evaluate_result['baseline_artifact'] == evaluate_result['candidate_artifact'] == build['native_artifact']
assert native_verification['subject']['native_artifact'] == build['native_artifact']
assert native_verification['subject']['build_receipt'] == evaluation['build_receipt']
assert evaluation['build_receipt']['sha256'] == file_info('HIA_BUILD_ARTIFACT_R0.json')['sha256']
assert native_result['verification_receipt']['sha256'] == file_info('HIA_NATIVEVERIFY_ARTIFACT_R0.json')['sha256']
assert build['verification_receipts'] == [core_result['verification_receipt']]
assert evaluation['verification_receipts'] == [core_result['verification_receipt'], native_result['verification_receipt']]
assert native_result['checks'] == native_verification['checks']
assert native_result['subject'] == native_verification['subject']
assert measurement['workload'] == workload_result['artifact']
assert measurement['workload']['sha256'] == file_info('HIA_WORKLOAD_R0.json')['sha256']
assert measurement['objective'] == objective_result['artifact']
assert measurement['objective']['sha256'] == file_info('HIA_OBJECTIVE_R0.json')['sha256']
assert measurement['context'] == build['context'] == evaluation['context'] == native_verification['context']
assert build['installation'] == evaluation['installation'] == native_verification['installation']
assert candidate['exports'] == ['accept_net_gain']
assert len(candidate['functions']) == 1
assert [row['type'] for row in candidate['functions'][0]['params']] == ['u64'] * 6
assert candidate['functions'][0]['returns'] == ['u64']
assert candidate['functions'][0]['effects'] == []

object_info = elf_info('HIA_OBJECT_R0.base64')
native_info = elf_info('HIA_NATIVE_SHARED_R0.base64')
assert object_info['decoded_sha256'] == build['object_sha256'] == HANDOFF['object_artifact']['sha256']
assert native_info['decoded_sha256'] == build['native_artifact']['sha256'] == HANDOFF['native_artifact']['sha256']
assert native_info['decoded_bytes'] == build['native_build']['artifact_bytes']
assert object_info['elf_type'] == 1 and native_info['elf_type'] == 3
assert object_info['machine'] == native_info['machine'] == 62
assert object_info['text_sections'] == [{'bytes': build['native_build']['machine_text_bytes'],
                                        'sha256': build['native_build']['machine_text_sha256']}]
dynamic = [s for s in native_info['symbols'] if s['table'] == '.dynsym']
assert sorted(s['name'] for s in dynamic if s['defined']) == ['accept_net_gain']
assert sorted(s['name'] for s in dynamic if not s['defined']) == ['abort']
assert build['native_build']['binary_inventory']['dynamic_exports'] == ['accept_net_gain']
assert build['native_build']['binary_inventory']['unresolved_imports'] == ['abort']

cases = workload['cases']
count = HANDOFF['expected_cases']
assert count == protocol['cases'] == len(cases) == len(measurement['observations']) == 295
assert len({(row['function'], tuple(row['arguments'])) for row in cases}) == count
assert workload['repetitions'] == 1 and workload['warmup_iterations'] == 0
assert measurement['planned_cases'] == count and measurement['planned_workload_complete'] is True
assert measurement['schema'] == 'hepta.hia.agent.measurements.v1'
assert measurement['universal_equivalence_or_native_refinement_proved'] is False

stats = {}
for role in ('baseline', 'candidate'):
    native_run = measurement['native_runs'][role]['normal']
    vm_run = measurement['reference_runs'][role]
    assert measurement['native_runs'][role]['traps'] == []
    for run in (native_run, vm_run):
        assert run['started'] is True and run['status'] == 'returned'
        assert run['returncode'] == 0 and run['termination_confirmed'] is True
        report = run['report']
        assert report['complete'] is True
        assert report['completed_cases'] == report['planned_cases'] == len(report['observations']) == count
        assert report['repetitions'] == 1 and report['warmup'] == 0
    assert native_run['report']['artifact_sha256'] == native_info['decoded_sha256']
    assert native_run['report']['measured_calls'] == count
    assert vm_run['report']['artifact_sha256'] == core_sha
    assert vm_run['report']['native_code_executed'] is False
    for kind, run in (('native', native_run), ('vm_reference', vm_run)):
        histogram = collections.Counter(tuple(row['values']) for row in run['report']['observations'])
        stats[role + '_' + kind] = {'actual_observations': count, 'returned': count,
                                   'matched_workload': count, 'mismatches': 0,
                                   'return_0': histogram[(0,)], 'return_1': histogram[(1,)]}

case_reviews = []
large_words = 0
for index, (case, observation) in enumerate(zip(cases, measurement['observations'])):
    assert observation['index'] == index and observation['function'] == case['function'] == 'accept_net_gain'
    assert observation['arguments'] == case['arguments']
    assert len(case['arguments']) == 6
    assert all(type(word) is int and 0 <= word < 2**64 for word in case['arguments'])
    large_words += sum(word > 2**53 - 1 for word in case['arguments'])
    expected = case['expected']
    assert expected['status'] == 'returned' and expected['values'] in ([0], [1])
    review = {'index': index, 'expected': expected, 'actual': {}}
    for role in ('baseline', 'candidate'):
        for kind, branch in (('native', measurement['native_runs'][role]['normal']),
                             ('vm', measurement['reference_runs'][role])):
            actual = observation[role + '_' + kind]
            assert actual == branch['report']['observations'][index]
            assert actual['status'] == expected['status'] and actual['values'] == expected['values']
            if kind == 'native':
                assert actual['mismatch'] is False
            else:
                ledger = actual['ledger']
                assert ledger['function'] == case['function']
                assert ledger['input_sha256'] == ledger['program_sha256'] == core_sha
                assert ledger['status'] == 'returned' and ledger['values'] == expected['values']
                assert ledger['result'] == expected['values'][0]
                assert ledger['source_used'] is False and ledger['word_bits'] == 64
            review['actual'][role + '_' + kind] = {'status': actual['status'], 'values': actual['values']}
    review['matched'] = True
    case_reviews.append(review)

ledger_pattern = re.compile(r'^(observations\[\d+\]\.(baseline_vm|candidate_vm)|reference_runs\.(baseline|candidate)\.report\.observations\[\d+\])\.ledger$')
ledger_count = 0
cost_key_paths = []
foreign_ledger_paths = []
def walk(value, path=''):
    global ledger_count
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = path + ('.' if path else '') + key
            if 'cost' in key.lower() or 'history' in key.lower():
                cost_key_paths.append(child_path)
            if key == 'ledger':
                ledger_count += 1
                if not ledger_pattern.fullmatch(child_path): foreign_ledger_paths.append(child_path)
                assert child['schema'] == 'hepta.hia.program-execution.v1'
                assert child['program_sha256'] == core_sha
            walk(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value): walk(child, path + '[' + str(index) + ']')
walk(measurement)
assert ledger_count == 4 * count and not foreign_ledger_paths and not cost_key_paths
cost_ref = HANDOFF['cost_ledger_original_reference']
assert evaluation['full_cost_ledger'] == evaluate_result['full_cost_ledger'] == cost_ref
assert all(value.encode() not in measurement_raw for value in cost_ref.values())
assert cost_policy['external_costs_complete'] is False
assert all(value is None for value in cost_policy['external_costs'].values())
assert evaluation['adopted'] is False and evaluate_result['adopted'] is False
assert evaluation['outcome'] == measurement['outcome'] == 'unchanged'
assert evaluation['net_optimization_benefit_proved'] is False
assert evaluation['planned_workload_complete'] is True and evaluation['report_complete'] is True
assert evaluation['termination_confirmed'] is True
assert objective['metric'] == measurement['metric'] == 'artifact_bytes'
assert measurement['baseline_value'] == measurement['candidate_value'] == str(native_info['decoded_bytes'])
assert measurement['improvement_ratio'] == 0 and objective['allow_unchanged'] is True

claims = core_result['checks'] + native_verification['checks']
assert [check['claim'] for check in claims] == ['core_admission', 'encoding_check', 'lowering_refinement']
assert all(check['status'] == 'proved' for check in claims)
assert all(check['execution_authority_granted'] is False and check['global_safety_proved'] is False for check in claims)
refinement = claims[-1]
assert refinement['checker']['method'] == 'independent_safe_core_machine_validation'
assert refinement['checker']['name'] == 'hepta.hia_safe_core.validate_safe_core_artifact'
assert refinement['checker']['solver']['name'] == 'Z3'
for check in claims:
    assert check['subject']['candidate'] == core_ref
    assert check['subject']['candidate_core_sha256'] == core_sha
    assert check['subject']['context'] == evaluation['context']
    if check['claim'] != 'core_admission':
        assert check['subject']['native_artifact'] == build['native_artifact']
        assert check['subject']['build_receipt'] == evaluation['build_receipt']

source_files = ['HIA_MEASUREMENTS_R0.json', 'HIA_WORKLOAD_R0.json', 'HIA_PROTOCOL_R0.json',
                'HIA_CANDIDATE_ARTIFACT_R0.json', 'HIA_BUILD_ARTIFACT_R0.json',
                'HIA_NATIVEVERIFY_ARTIFACT_R0.json', 'HIA_EVALUATION_R0.json',
                'HIA_OBJECT_R0.base64', 'HIA_NATIVE_SHARED_R0.base64',
                'HIA_COREVERIFY_WORKER_REPORT_R0.json', 'HIA_NATIVEVERIFY_WORKER_REPORT_R0.json',
                'HIA_EVALUATE_WORKER_REPORT_R0.json', 'HIA_COST_POLICY_R0.json', 'HIA_OBJECTIVE_R0.json']
result = {
    'schema': 'hepta.cell.hia-saved-review.v1', 'client_date': '2027-01-01',
    'mode': 'saved-artifact-readback-only', 'base_commit': protocol['base_commit'],
    'native_runs_started_by_this_review': 0, 'evaluations_started_by_this_review': 0,
    'solvers_started_by_this_review': 0, 'saved_review_passed': True,
    'retrieval': {'artifact': HANDOFF['artifact'], 'bytes': len(measurement_raw), 'pages': retrieval['page_count'],
                  'next_cursor': None, 'exact_sha256_match': True, 'u64_preserved_with_python_integers': True,
                  'input_words_above_javascript_safe_integer': large_words,
                  'initial_pending_operation': HANDOFF['pending_operation']},
    'counts': {'unique_workload_cases': count, 'native_calls_total': 2 * count,
               'vm_reference_cases_total': 2 * count, 'top_level_observation_rows': count,
               'duplicated_views_crosschecked_not_extra_runs': True, 'per_stream': stats},
    'identity': {'core': core_ref, 'native': build['native_artifact'], 'object': build['object_artifact'],
                 'build_receipt': evaluation['build_receipt'], 'evaluation_receipt': HANDOFF['evaluation_artifact'],
                 'verification_receipts': evaluation['verification_receipts'], 'context': evaluation['context'],
                 'installation': evaluation['installation'], 'static_elf': {'object': object_info, 'shared': native_info}},
    'formal_claims': [{'claim': check['claim'], 'status': check['status'], 'domain': check['domain'],
                       'property': check['property'], 'checker': check['checker'],
                       'assumptions': check['assumptions'], 'unproved_obligations': check['unproved_obligations']} for check in claims],
    'formal_scope': 'Existing independent SafeCore receipt only: exact retained Core/object/final ELF, one unsigned scalar acyclic function, all-input return/abort refinement and modeled memory/SysV/termination under stated assumptions; no whole-language or whole-system theorem.',
    'finite_measurement_universal_proof_claim': False,
    'outcome': {'baseline_and_candidate_same_artifact': True, 'outcome': 'unchanged', 'adopted': False,
                'metric': 'artifact_bytes', 'baseline_value': measurement['baseline_value'],
                'candidate_value': measurement['candidate_value'], 'improvement_ratio': 0,
                'external_costs': 'unknown', 'net_optimization_benefit_proved': False,
                'production_authorization_granted': False},
    'cost_history_review': {'measurement_contains_service_history_cost_records': False,
                            'task_local_vm_ledger_occurrences': ledger_count,
                            'foreign_ledger_paths': foreign_ledger_paths, 'cost_or_history_key_paths': cost_key_paths,
                            'global_cost_ledger_contents_read_or_copied_by_this_review': False,
                            'global_cost_ledger_original_reference_only': cost_ref,
                            'global_cost_ledger_attributed_to_this_task': False,
                            'measurement_recommended_for_commit': True},
    'source_files': [file_info(name) for name in source_files], 'case_reviews': case_reviews,
}
destination = ROOT / 'HIA_SAVED_REVIEW_REPRODUCED_R0.json'
assert not destination.exists(), destination
destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'saved_review': str(destination), 'passed': True, 'counts': result['counts'],
                  'measurement_bytes': len(measurement_raw), 'measurement_sha256': digest(measurement_raw),
                  'u64_words_over_js_safe_integer': large_words,
                  'service_history_cost_records': False, 'task_local_vm_ledgers': ledger_count}, ensure_ascii=False))
