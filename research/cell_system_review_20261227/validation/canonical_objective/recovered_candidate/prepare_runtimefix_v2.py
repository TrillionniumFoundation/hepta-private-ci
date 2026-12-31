"""Freeze the observed failure classification and one valid expired WAL fixture."""
from pathlib import Path
import ast
import copy
import difflib
import hashlib
import json
import os
import resource
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path('/home/qian-qi/hepta-cell-audit-222d-20261227')
PREVIOUS = ROOT / 'objective-validation-compilefix-c8f882-v1'
SOURCE = PREVIOUS / 'source'
PATCH_SHA = 'c8f88207ae0a9022fb78fe4febde1a7de2e2d4fa5d083ef1136fab4b768a3752'
IDENTITY_SHA = '3b4fe123f6486060b89de6a269016629956301287bbfed34daaa2d276e4010bf'
MANIFEST_SHA = '4ac04f4b682f37512c9dc8450ea51a9a0d63c741fa948d053fe040c4afa93c04'
TARGET_FILE = 'codex-rs/hepta-agentd/src/state_isolation_tests.rs'
REQUIRED_EXPIRED_TEST = 'current_durable_run_start_requires_live_owner_trust'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def identity(path):
    assert not path.is_symlink() and path.is_file(), str(path)
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': digest(data)}

def write_new(path, data):
    with path.open('xb') as stream:
        stream.write(data)

def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()

def main():
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    manifest_path = ROOT / 'objective-validation-inputs-compilefix-c8f88207ae0a.json'
    assert identity(manifest_path)['sha256'] == MANIFEST_SHA
    previous_manifest = json.loads(manifest_path.read_text())
    old_identity_path = ROOT / 'candidate-compilefix-c8f88207ae0a.json'
    assert identity(old_identity_path)['sha256'] == IDENTITY_SHA
    old_identity = json.loads(old_identity_path.read_text())
    assert old_identity['patch_sha256'] == PATCH_SHA
    old_patch = ROOT / 'patch-compilefix-c8f88207ae0a.patch'
    assert identity(old_patch) == {'bytes': 75488, 'sha256': PATCH_SHA}
    for name, expected in old_identity['files'].items():
        assert identity(SOURCE / name) == expected, name
    original_diff = subprocess.run(['git', 'diff', '--binary', '--abbrev=10', 'HEAD'],
                                  cwd=SOURCE, capture_output=True, check=True).stdout
    assert digest(original_diff) == PATCH_SHA
    result_path = PREVIOUS / 'evidence/RESULT.json'
    result = json.loads(result_path.read_text())
    assert result['status'] == 'failed'
    assert result['candidate_patch_sha256'] == PATCH_SHA
    assert result['dependencies_unchanged'] is True
    tests = [s for s in result['stages'] if s['name'] == 'test']
    assert len(tests) == 1 and tests[0]['exit_code'] == 100
    archive = PREVIOUS / 'evidence.tar.gz'
    assert identity(archive) == {'bytes': 57709, 'sha256': '3dd3e6b116b9fd8b980840c9e4f83d74c981284fa598d52bb674f71c22ed7b64'}
    supplement = ROOT / 'objective-runtime-failure-c8f882-v1/evidence.tar.gz'
    assert identity(supplement) == {'bytes': 85651, 'sha256': '4027506bcc49f878429b410cd3dc8949b6611b1e8eed9dcdc4f0de556639c163'}
    junit_path = ROOT / 'objective-runtime-failure-c8f882-v1/evidence/test.junit.xml'
    assert identity(junit_path) == {'bytes': 137949, 'sha256': 'a27bfd8c98aeab7b561c8e62cdbefd589758a14e26097b2d4bb2580b102a2924'}
    cases = ET.parse(junit_path).getroot().findall('.//testcase')
    def failed(case):
        return case.find('failure') is not None or case.find('error') is not None
    failures = [c for c in cases if failed(c)]
    assert len(cases) == 331 and len(failures) == 35
    assert sum(c.find('skipped') is not None for c in cases) == 0
    required_outcomes = []
    for required in previous_manifest['required_test_names']:
        matched = [c for c in cases if c.attrib.get('name', '').split('::')[-1] == required]
        assert len(matched) == 1, required
        case = matched[0]
        text = ''.join(case.itertext())
        required_outcomes.append({
            'name': required, 'full_name': case.attrib.get('name'),
            'classname': case.attrib.get('classname'), 'seconds': case.attrib.get('time'),
            'status': 'failed' if failed(case) else 'passed',
            'skipped': case.find('skipped') is not None, 'contains_SUN_LEN': 'SUN_LEN' in text,
        })
    assert len(required_outcomes) == 8
    ignored_specs = [
        ('tests/cognitive_product_e2e.rs',
         'real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends',
         'Explicit qualification-cognitive-write feature required; default local profile keeps writes disabled.'),
        ('tests/cognitive_product_e2e.rs', 'two_real_agentd_app_servers_never_cross_recall',
         'Explicit qualification-cognitive-write feature required; default local profile keeps writes disabled.'),
        ('tests/cognitive_product_e2e.rs', 'real_agentd_loopback_provider_read_only_smoke',
         'Requires explicit loopback provider URL and model; no provider selected by this gate.'),
        ('tests/cognitive_product_e2e.rs', 'real_agentd_external_gpt53_spark_read_only_smoke',
         'Requires explicit external auth input; no credentials accessed or provisioned by this gate.'),
        ('tests/optional_module_restart.rs', 'optional_module_process_entrypoint',
         'Ignored top-level subprocess entrypoint; original parent regression invokes it with --ignored --exact.'),
        ('tests/terminal_cell_owner.rs', 'durable_owner_history_and_concurrent_training_profile',
         'Explicit local-host history/concurrent training measurement; not part of default gate or an SLO.'),
    ]
    ignored = []
    for relative, name, reason in ignored_specs:
        path = SOURCE / 'codex-rs/hepta-agentd' / relative
        contents = path.read_text()
        assert 'fn ' + name + '(' in contents, name
        assert not any(c.attrib.get('name', '').split('::')[-1] == name for c in cases), name
        ignored.append({'name': name, 'source': str(path.relative_to(SOURCE)),
                        'source_identity': identity(path), 'reason': reason,
                        'junit_presence': False, 'introduced_by_candidate': False})
    parent_name = 'forty_first_service_survives_faults_replacement_retirement_and_real_process_restart'
    parent = [c for c in cases if c.attrib.get('name', '').split('::')[-1] == parent_name]
    assert len(parent) == 1 and not failed(parent[0])
    groups = {'unix_socket_SUN_LEN': [], 'missing_real_codex_binary': [],
              'expired_fixture_invalid_WAL_admission_interval': [], 'unresolved_mock_received_zero': []}
    for case in failures:
        text = ''.join(case.itertext())
        name = case.attrib.get('name')
        if 'SUN_LEN' in text:
            group = 'unix_socket_SUN_LEN'
        elif 'Cargo binary was not found' in text and 'name: "codex"' in text:
            group = 'missing_real_codex_binary'
        elif name.split('::')[-1] == REQUIRED_EXPIRED_TEST and 'InvalidSnapshot("admission")' in text:
            group = 'expired_fixture_invalid_WAL_admission_interval'
        elif name.split('::')[-1] == 'runtime_codex_product_caller_commits_one_authorized_terminal_turn' and 'Number of matched incoming requests: 0' in text:
            group = 'unresolved_mock_received_zero'
        else:
            raise AssertionError('unclassified actual failure: ' + name)
        groups[group].append({'name': name, 'classname': case.attrib.get('classname')})
    assert [len(groups[k]) for k in groups] == [30, 3, 1, 1]
    classification = {
        'schema': 'hepta-objective-runtime-failure-classification-v1',
        'candidate_patch_sha256': PATCH_SHA, 'job_id': '1a2b7afeaf5-d253-3df2e',
        'standard_test_stage': tests[0], 'selected_tests': 331, 'test_binaries': 23,
        'passed': 296, 'failed': 35, 'default_ignored_in_nextest_summary': 6,
        'junit_testcases': 331, 'junit_skipped_nodes': 0,
        'ignored_cases_are_absent_not_passing': True,
        'original_six_ignored': ignored, 'eight_required_outcomes': required_outcomes,
        'failure_groups': groups,
        'optional_module_parent_regression': {'name': parent_name, 'status': 'passed'},
        'unresolved_mock_cause': 'Not established; preserve until actual reproduction or diagnostic evidence.',
        'source_or_test_skip_changes_for_classification': False,
        'junit': {'path': str(junit_path), **identity(junit_path)},
        'original_evidence_archive': {'path': str(archive), **identity(archive)},
        'supplemental_evidence_archive': {'path': str(supplement), **identity(supplement)},
    }
    classification_path = ROOT / 'C8_RUNTIME_CLASSIFICATION.json'
    write_new(classification_path, json_bytes(classification))
    wrapper = ROOT / 'remote_validate_runtime_resume_v1.py'
    assert identity(wrapper) == {'bytes': 9867, 'sha256': 'fceb98ddee5e8a948c961b1cdf9644ba0b6c04ed09b193fdc22c2bfeb1e95d8d'}
    ast.parse(wrapper.read_text())
    assert "SHORT_TMP = Path('/tmp/h222d-obj4')" in wrapper.read_text()
    staging = ROOT / 'objective-runtimefix-preparation-v2'
    staging.mkdir()
    old = (SOURCE / TARGET_FILE).read_text()
    needle = '    expired.admission.deadline_unix_micros = now_ms * 1_000;\n'
    assert old.count(needle) == 1
    insertion = ('    expired.admission.observed_at_unix_micros =\n'
                 '        now_ms.checked_sub(1).expect("positive host time") * 1_000;\n')
    new = old.replace(needle, insertion + needle)
    assert new.replace(insertion, '') == old
    delta = 'diff --git a/' + TARGET_FILE + ' b/' + TARGET_FILE + '\n'
    delta += ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                        fromfile='a/' + TARGET_FILE, tofile='b/' + TARGET_FILE))
    delta_path = ROOT / 'expired-admission-fixture-v1.patch'
    write_new(delta_path, delta.encode())
    env = dict(os.environ, GIT_INDEX_FILE=str(staging / 'candidate.index'))
    commands = []
    def git(*args):
        begin = time.monotonic()
        completed = subprocess.run(['git', *args], cwd=SOURCE, env=env, capture_output=True)
        commands.append({'command': ['git', *args], 'exit_code': completed.returncode,
                         'wall_seconds': time.monotonic() - begin})
        if completed.returncode:
            raise RuntimeError(completed.stderr.decode(errors='replace'))
        return completed.stdout
    local_head = git('rev-parse', 'HEAD').decode().strip()
    assert local_head == result['local_archive_snapshot_commit']
    git('read-tree', 'HEAD')
    git('apply', '--cached', '--check', str(old_patch))
    git('apply', '--cached', str(old_patch))
    git('apply', '--cached', '--check', str(delta_path))
    git('apply', '--cached', str(delta_path))
    git('diff', '--cached', '--check')
    patch = git('diff', '--cached', '--binary', '--abbrev=10', 'HEAD')
    patch_sha = digest(patch)
    assert patch_sha == '3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c'
    files = copy.deepcopy(old_identity['files'])
    files[TARGET_FILE] = {'bytes': len(new.encode()), 'sha256': digest(new.encode())}
    assert len(files) == 17
    assert set(git('diff', '--cached', '--name-only', 'HEAD').decode().splitlines()) == set(files)
    for name, expected in files.items():
        data = git('show', ':' + name)
        assert {'bytes': len(data), 'sha256': digest(data)} == expected, name
    tree = git('write-tree').decode().strip()
    for name, expected in old_identity['files'].items():
        assert identity(SOURCE / name) == expected, name
    assert identity(archive)['sha256'] == classification['original_evidence_archive']['sha256']
    patch_path = ROOT / ('patch-runtimefix-' + patch_sha[:12] + '.patch')
    write_new(patch_path, patch)
    correction = {
        'patch': {'path': str(delta_path), **identity(delta_path)},
        'changed_files': [TARGET_FILE], 'insertions': 2, 'deletions': 0,
        'reason': 'Original expired fixture had observed_at equal to deadline; WAL correctly rejected it before the deadline guard.',
        'fixture_change': 'observed_at=(now_ms-1)*1000; deadline remains now_ms*1000',
        'production_changes': False, 'assertions_changed': False,
        'real_authbus_WAL_and_original_rejection_guards_preserved': True,
        'dependency_changes': False,
    }
    candidate = {
        'schema': 'hepta-objective-runtime-fixture-source-v1',
        'base_commit': previous_manifest['base_commit'],
        'patch_sha256': patch_sha, 'files': files, 'candidate_tree': tree,
        'previous_candidate_patch_sha256': PATCH_SHA,
        'previous_validation_job': '1a2b7afeaf5-d253-3df2e',
        'previous_validation_status': 'compiled_then_296_passed_35_failed',
        'local_archive_baseline_commit': local_head,
        'correction': correction, 'validation_status': 'not_yet_executed',
    }
    candidate_path = ROOT / ('candidate-runtimefix-' + patch_sha[:12] + '.json')
    write_new(candidate_path, json_bytes(candidate))
    manifest = copy.deepcopy(previous_manifest)
    manifest['schema'] = 'hepta-owned-host-runtime-validation-inputs-v1'
    for key, path in [('patch', patch_path), ('candidate_identity', candidate_path),
                      ('resume_wrapper', wrapper), ('runtime_fixture_delta', delta_path),
                      ('prior_runtime_classification', classification_path)]:
        manifest['inputs'][key] = {'file': path.name, **identity(path)}
    manifest['observed_runtime_failure'] = {
        'run_name': PREVIOUS.name, 'result': identity(result_path),
        'evidence_archive': identity(archive), 'supplemental_evidence_archive': identity(supplement),
        'junit': identity(junit_path),
        'terminal_job': {'job_id': '1a2b7afeaf5-d253-3df2e', 'state': 'failed',
                         'exit_code': 1, 'timed_out': False},
    }
    manifest['runtime_fixture_correction'] = correction
    manifest['required_test_names'].append(REQUIRED_EXPIRED_TEST)
    assert len(manifest['required_test_names']) == 9
    manifest['cli_prerequisite'] = {
        'command': ['cargo', 'build', '--locked', '--profile', 'dev-small', '-p', 'codex-cli', '--bin', 'codex'],
        'cwd_relative_to_source': 'codex-rs',
        'source_and_dependency_policy': 'Same exact candidate and original workspace manifests/lock, shared warm target.',
    }
    manifest['short_tmpdir'] = '/tmp/h222d-obj4'
    new_manifest_path = ROOT / ('objective-validation-inputs-runtimefix-' + patch_sha[:12] + '.json')
    write_new(new_manifest_path, json_bytes(manifest))
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    prepared = {
        'status': 'prepared_not_tested', 'base_commit': candidate['base_commit'],
        'previous_candidate_patch_sha256': PATCH_SHA, 'candidate_patch_sha256': patch_sha,
        'candidate_tree': tree, 'candidate_files': len(files),
        'patch': {'path': str(patch_path), **identity(patch_path)},
        'candidate_identity': {'path': str(candidate_path), **identity(candidate_path)},
        'input_manifest': {'path': str(new_manifest_path), **identity(new_manifest_path)},
        'fixture_delta': {'path': str(delta_path), **identity(delta_path)},
        'resume_wrapper': {'path': str(wrapper), **identity(wrapper)},
        'prior_failure_classification': {'path': str(classification_path), **identity(classification_path)},
        'original_source_and_evidence_unchanged': True, 'commands': commands,
        'wall_seconds': time.monotonic() - started,
        'child_user_cpu_seconds': after.ru_utime - before.ru_utime,
        'child_system_cpu_seconds': after.ru_stime - before.ru_stime,
    }
    write_new(staging / 'PREPARED.json', json_bytes(prepared))
    print(json.dumps({'prepared': prepared, 'required_outcomes': required_outcomes,
                      'ignored': ignored, 'fixture_delta_text': delta}, sort_keys=True), flush=True)

if __name__ == '__main__':
    main()
