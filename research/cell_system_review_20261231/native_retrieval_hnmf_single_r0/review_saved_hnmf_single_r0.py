"""Read saved execution evidence only; never run Rust, a model, or a worker."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

PINS = {
    'RESULT.json': (54592, 'bbb9ed7e83a164ae20656d4501c07dd93c3101d47d890cef54683317461c515f'),
    'WRAPPER_TERMINAL.json': (54668, '3f9776d9fdec7bf141e6e91f069d191deb1138049316d287dcb0b2f167d4b622'),
    'single_test.junit.xml': (608, 'ba67daec7515a416066d619cd80a6db43d4b3b0887cbc61ea2a20b046d36a690'),
    'single_test.verification.json': (538, '011ac41584b640d531256bab7740e99911c4686cfe6c10e5578d19181d72c5fd'),
    'single_test.receipt.json': (2309, 'a0a43de010f353559565843c777351f086010a4d5230b0bc2c698182ba674ba9'),
    'CUSTODY_RESULT.private.json': (1127, 'a9234a1ba00fdaab89a871f7b59ccf4cabe54f6e09d22cce8b98b9917cd2c47e'),
}
BINARY = 'codex-hepta-agentd::native_retrieval_physical_continuation'
CASE = 'original_retrieval_ack_reaches_one_real_turn_and_cold_history_cannot_send_again'
FIXTURE_SHA = 'fd730860a3c62a0a038db2540bde46dfea4dc9c20216afbdc94cc912fe804abc'

def tool_json(data):
    if data.get('structuredContent'):
        return data['structuredContent']
    return json.loads(next(x['text'] for x in data['content'] if x['type'] == 'text'))

def review(root):
    raw = {}
    for name, (size, sha) in PINS.items():
        value = (root / name).read_bytes()
        assert len(value) == size and hashlib.sha256(value).hexdigest() == sha, name
        raw[name] = value
    result = json.loads(raw['RESULT.json'])
    terminal = json.loads(raw['WRAPPER_TERMINAL.json'])
    custody = json.loads(raw['CUSTODY_RESULT.private.json'])
    status = tool_json(json.loads((root / 'H_STATUS.private.json').read_bytes()))
    process = tool_json(json.loads((root / 'H_PROCESS_READ.private.json').read_bytes()))
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable'] and not status['timed_out']
    assert all(process[s]['eof'] for s in ('stdout', 'stderr'))
    assert process['stderr']['size'] == 0 and process['stderr']['text'] == ''
    stdout = json.loads(process['stdout']['text'])
    assert stdout['accepted'] and stdout['exit_code'] == 0
    assert result['accepted'] and terminal['accepted'] and terminal['wrapper_exit_code'] == 0
    assert result['fixture_sha256'] == FIXTURE_SHA
    assert result['source_paths'] == 12041 and result['candidate_files'] == 85
    assert result['production_source_changes'] == 0 and result['changed_test_fixture_files'] == 1
    assert result['new_rust_test_executions'] == result['nextest_calls'] == 1
    assert result['explicit_production_binary_builds'] == 0 and result['new_test_product_builds'] == 1
    assert result['original_source_resources_products_evidence_unchanged']
    assert len(result['phases']) == 18
    assert all(p['exit_code'] == 0 and p['child_group_cleanup']['termination_confirmed'] for p in result['phases'])
    xml = ET.fromstring(raw['single_test.junit.xml'])
    assert {k: xml.get(k) for k in ('tests', 'failures', 'errors', 'skipped')} == {'tests': '1', 'failures': '0', 'errors': '0', 'skipped': '0'}
    cases = xml.findall('.//testcase')
    assert [(c.get('classname'), c.get('name')) for c in cases] == [(BINARY, CASE)]
    assert not any(list(c) for c in cases)
    verification = json.loads(raw['single_test.verification.json'])
    assert verification['actual_test_identities'] == [[BINARY, CASE]]
    assert verification['passed'] == verification['executed'] == 1 and verification['failed'] == verification['retry_count'] == 0
    assert custody['accepted'] and custody['failure_json_absent'] and custody['all_members_crc_and_sha_verified']
    assert custody['original_namespace_and_all_evidence_unchanged']
    return {
        'schema': 'hepta.native-retrieval.hnmf-single-case.saved-result.r0',
        'accepted': True,
        'qualification_scope': 'One physical-continuation integration case on the fixed 940591e source projection with 85 candidate files and one explicit HNMF fixture repair.',
        'upstream_revision': result['upstream_commit'],
        'upstream_codex_tree': result['upstream_codex_tree'],
        'platform': 'Darwin arm64',
        'outer_exit_code': 0,
        'original_phase_count': 18,
        'all_phase_exit_codes_zero': True,
        'all_original_child_groups_termination_confirmed': True,
        'executed': 1, 'passed': 1, 'failed': 0, 'skipped': 0, 'retries': 0,
        'test_identity': {'binary_id': BINARY, 'name': CASE},
        'source_paths': 12041, 'candidate_files': 85,
        'fixture_path': 'codex-rs/hepta-agentd/tests/support/native_retrieval_physical_host.rs',
        'fixture_sha256': FIXTURE_SHA,
        'fixture_git_blob': '59caf3f118a646d56c79ff8f7abdf7d0cb911f14',
        'fixture_patch_git_blob': '179ebb0562c92681b15e4f0316a43211f9d47416',
        'production_source_changes': 0,
        'new_test_binary': {k: result['new_test_product'][k] for k in ('bytes', 'sha256')},
        'production_binaries_reused': [{k: b[k] for k in ('bytes', 'sha256')} for b in result['production_binaries_reused']],
        'production_binary_builds_in_this_run': 0,
        'format': {'calls': result['format_calls'], 'check_calls': result['format_check_calls'], 'fixture_bytes_changed': False},
        'nextest_seconds': float(xml.get('time')),
        'just_test_seconds': next(p['elapsed_seconds'] for p in result['phases'] if p['label'] == 'single_test'),
        'test_build_and_listing_seconds': next(p['elapsed_seconds'] for p in result['phases'] if p['label'] == 'list_single'),
        'elapsed_seconds': {'pre_publication': result['elapsed_before_publication'], 'post_publication': terminal['elapsed_after_publication'], 'outer_stdout': stdout['elapsed_seconds']},
        'original_source_resources_products_evidence_unchanged': True,
        'failure_json_absent_in_complete_original_namespace': True,
        'raw_archive': {'bytes': custody['archive_bytes'], 'sha256': custody['archive_sha256'], 'members': custody['members'], 'member_crc_sha_verified_on_source_host': True},
        'raw_evidence': {name: {'bytes': size, 'sha256': sha} for name, (size, sha) in PINS.items()},
        'separate_prior_executions': {'library_passed': 1323, 'integration_passed_before_repair': 6, 'original_ignored_unexecuted': 2, 'rerun_in_this_gate': 0, 'prior_outer_failures_retained': True},
        'current118_qualification': False,
        'saved_review': {'method': 'SHA-bound saved JSON/XML/terminal readback; no execution replay', 'rust_calls': 0, 'model_calls': 0, 'provider_calls': 0},
    }

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('originals', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    value = review(a.originals)
    a.output.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
