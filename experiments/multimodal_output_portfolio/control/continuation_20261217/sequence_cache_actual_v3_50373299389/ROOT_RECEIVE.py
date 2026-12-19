"""ROOT-owned byte/ZIP/JSON/XML receipt inspection; never executes repository code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path('/tmp/hepta-ndu-root-20261218-recovered')
packet = json.loads((ROOT / 'cache_v3_actual_packet.json').read_text())
d = packet['delivery']
base = Path(d['local_directory'])
checks = []

def check(name, ok, detail=None):
    checks.append({'name': name, 'ok': bool(ok), 'detail': detail})

def identity(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}

def match(name, b, expected):
    got = identity(b)
    for k in ('bytes', 'sha256', 'git_blob'):
        value = expected.get(k, expected.get('git_blob_sha') if k == 'git_blob' else None)
        check(name + ':' + k, got[k] == value)
    return got

def unwrap(x):
    for _ in range(8):
        if isinstance(x, dict) and x.get('structuredContent') is not None:
            x = x['structuredContent']
        elif isinstance(x, dict) and isinstance(x.get('content'), str):
            x = json.loads(x['content'])
        elif isinstance(x, dict) and isinstance(x.get('content'), list):
            x = json.loads(''.join(c.get('text', '') for c in x['content'] if c.get('type') == 'text'))
        else:
            return x
    raise ValueError('API nesting beyond bound')

check('payload_count', len(d['files']) == d['payload_count'] == 23)
check('payload_total_bytes', sum(x['bytes'] for x in d['files']) == d['payload_bytes'] == 2487420)
for entry in d['files']:
    match('payload:' + entry['name'], (base / entry['name']).read_bytes(), entry)
original_zip = base / 'original_artifact.zip'
with zipfile.ZipFile(original_zip) as z:
    names = z.namelist()
    check('zip_unique_names', len(names) == len(set(names)) == 319)
    check('zip_regular_relative_paths', all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and not n.endswith('/') for n in names))
    check('zip_crc_all_members', z.testzip() is None)
    check('zip_uncompressed_bytes', sum(x.file_size for x in z.infolist()) == 5894317)
    manifest = json.loads(z.read('gate/artifact_manifest.json'))
    expected_names = {'gate/' + n for n in manifest['files']}
    outer = set(names) - expected_names - {'gate/artifact_manifest.json'}
    check('manifest_exact_member_set', len(manifest['files']) == 313 and len(outer) == 5 and expected_names.issubset(set(names)))
    check('outer_exact_set', outer == {'workflow_context.json', 'workflow_steps.json', 'workflow_metadata.sha256', 'setup/rustup.stdout', 'setup/rustup.stderr'})
    for name, expected in manifest['files'].items():
        match('manifest:' + name, z.read('gate/' + name), expected)
    for entry in d['files']:
        if entry['name'].startswith('originals/'):
            check('local_original_equals_zip:' + entry['name'], (base / entry['name']).read_bytes() == z.read(entry['name'][10:]))
    for line in z.read('workflow_metadata.sha256').decode().splitlines():
        digest, name = line.split(None, 1)
        check('workflow_metadata:' + Path(name).name, hashlib.sha256(z.read(Path(name).name)).hexdigest() == digest)
    r = json.loads(z.read('gate/execution_receipt.json'))
    check('fixed_source_and_event', (r['source_commit'], r['source_tree'], r['engineering_event_sha'], r['format_base']) == (d['source_commit'], d['source_tree'], d['engineering_event_sha'], d['format_base']))
    context = json.loads(z.read('workflow_context.json'))
    check('workflow_context', context == {'sha': d['engineering_event_sha'], 'run_id': str(d['run_id']), 'run_attempt': '1', 'source_commit': d['source_commit'], 'format_base': d['format_base']})
    source_pins = [p for p in r['verified_pins'] if p['scope'] == 'source']
    engineering_pins = [p for p in r['verified_pins'] if p['scope'] == 'engineering']
    check('source_pin_count_bytes', len(source_pins) == 34 and sum(p['bytes'] for p in source_pins) == 778174)
    check('engineering_pin_count', len(engineering_pins) == 2)
    for p in r['verified_pins']:
        match('pin:' + p['scope'] + ':' + p['path'], z.read('gate/' + p['scope'] + '/' + p['path']), p)
    tree = {}
    for item in z.read('gate/logs/15_source_pinned_tree.stdout').split(b'\0'):
        if item:
            metadata, path = item.split(b'\t', 1)
            mode, kind, sha = metadata.decode().split()
            tree[path.decode()] = (mode, kind, sha)
    for p in source_pins:
        check('actual_tree_pin:' + p['path'], tree.get(p['path']) == ('100644', 'blob', p['git_blob']))
    check('snapshot_names', set(r['snapshots']) == {'before_build', 'before_test', 'after_test', 'final'})
    for stage, snapshot in r['snapshots'].items():
        check('snapshot_scope:' + stage, set(snapshot['files']) == {p['path'] for p in source_pins})
        check('snapshot_clean:' + stage, snapshot['pinned_bytes_unchanged'] and snapshot['worktree_clean'] and not snapshot['tracked_changed'] and not snapshot['untracked'])
        match('snapshot_patch:' + stage, z.read('gate/stages/' + stage + '/source.patch'), snapshot['patch'])
        check('snapshot_patch_empty:' + stage, snapshot['patch']['bytes'] == 0)
        for p in source_pins:
            b = z.read('gate/stages/' + stage + '/files/' + p['path'])
            match('snapshot_file:' + stage + ':' + p['path'], b, p)
            check('snapshot_before_after:' + stage + ':' + p['path'], snapshot['files'][p['path']]['before'] == snapshot['files'][p['path']]['after'] == identity(b))
    check('commands_count', len(r['commands']) == 42)
    for i, command in enumerate(r['commands']):
        label = f'{i:02d}_' + command['label']
        check('command_original:' + label, json.loads(z.read('gate/logs/' + label + '.json')) == command)
        check('command_quiescent:' + label, command['group_absent'] is True)
        for stream in ('stdout', 'stderr'):
            match('command_stream:' + label + ':' + stream, z.read('gate/' + command[stream]['path']), command[stream])
    bad = [c for c in r['commands'] if c['exit_code'] != 0]
    check('only_actual_fix_timeout', len(bad) == 1 and bad[0] == r['phases']['just_fix'] and bad[0]['state'] == 'timed_out' and bad[0]['exit_code'] == 143 and bad[0]['timeout_seconds'] == 600)
    check('build_and_test_zero', all(r['phases'][p]['state'] == 'completed' and r['phases'][p]['exit_code'] == 0 for p in ('build_codex', 'just_test')))
    check('fmt_not_started', r['phases']['just_fmt'] == {'exit_code': None, 'state': 'not_started'} and not any(c['label'] == 'just_fmt' for c in r['commands']))
    junit = z.read('gate/junit.xml')
    match('junit_original', junit, r['junit'])
    xml = ET.fromstring(junit)
    tests = list(xml.iter('testcase'))
    check('junit_236_unique', len(tests) == 236 and len({(t.attrib.get('classname'), t.attrib.get('name')) for t in tests}) == 236)
    check('junit_no_fail_error_skip', not any(t.find(tag) is not None for t in tests for tag in ('failure', 'error', 'skipped')))
    check('junit_suite_counts', sum(int(s.attrib.get('tests', 0)) for s in xml.iter('testsuite')) == 236 and all(int(s.attrib.get(tag, 0)) == 0 for s in xml.iter('testsuite') for tag in ('failures', 'errors', 'skipped')))
    check('required_test_count', len(r['junit']['required_tests']) == 7)
    for required, observed in r['junit']['required_tests'].items():
        matched = [t for t in tests if t.attrib['name'].split('::')[-1] == required.split('::')[-1]]
        check('required_actual_leaf:' + required, len(matched) == 1 and matched[0].attrib == observed['attributes'] and [x.tag for x in matched[0]] == observed['child_tags'] == [])
    check('binary_before_equals_after', r['codex_binary']['before_test'] == r['codex_binary']['final'] and r['codex_binary']['source_commit'] == d['source_commit'] and r['codex_binary']['reported_version'] == 'codex-cli 0.0.0')
    check('actual_outcomes_not_upgraded', r['tests_passed'] and r['codex_build_passed'] and not r['fix_exit_zero'] and not r['fmt_exit_zero'] and not r['gate_passed'])
    check('no_test_or_execution_overclaim', r['postprocessed_content_tested'] is False and r['production_authority'] is False and r['scientific_trial'] is False and r['gate_command_replays'] == 0)
    check('resource_observation_not_enforcement', r['physical_memory_or_aggregate_cpu_limit_claimed'] is False and r['peak_RSS_values_not_additive'] is True)
    cpu = sum(v['user_cpu_seconds'] + v['system_cpu_seconds'] for v in r['usage_before_publication'].values())
    check('cpu_sum', abs(cpu - r['aggregate_reaped_cpu_seconds']) < 1e-9)

api = json.loads((base / 'API_ORIGINALS.json').read_text())
run, jobs, artifacts = (unwrap(api[k]) for k in ('run', 'jobs', 'artifacts'))
check('actual_run_identity', run['id'] == d['run_id'] and run['head_sha'] == d['engineering_event_sha'] and run['run_attempt'] == 1 and run['event'] == 'push')
check('actual_run_failed', run['status'] == 'completed' and run['conclusion'] == 'failure')
job = next(j for j in jobs['jobs'] if j['id'] == d['job_id'])
check('actual_job_failed', job['status'] == 'completed' and job['conclusion'] == 'failure')
artifact = next(a for a in artifacts['artifacts'] if a['id'] == d['artifact_id'])
check('actual_artifact_identity', artifact['name'] == d['artifact_name'] and artifact['size_in_bytes'] == original_zip.stat().st_size and artifact['workflow_run']['id'] == d['run_id'])
suite_counts = {s.attrib['name']: int(s.attrib['tests']) for s in xml.iter('testsuite')}
report = {'schema': 'hepta.root.cache-v3.actual-byte-reception.v1', 'delivery_git': packet['delivery_git'],
          'run_id': d['run_id'], 'job_id': d['job_id'], 'source_commit': d['source_commit'], 'source_tree': d['source_tree'],
          'event_sha': d['engineering_event_sha'], 'checks': checks, 'check_count': len(checks),
          'failed_checks': [c for c in checks if not c['ok']], 'suite_counts': suite_counts,
          'actual_testcases': 236, 'actual_passed': 236, 'fix_timed_out_seconds': 600,
          'fmt_started': False, 'engineering_gate_passed': False,
          'cpu_seconds_self_plus_reaped': cpu, 'wall_seconds_before_publication': r['pre_publication_elapsed_seconds'],
          'usage_original': r['usage_before_publication'], 'stage_timings': {k: v.get('elapsed_seconds') for k, v in r['phases'].items()},
          'inspector_history': ['One preliminary shape read used nonexistent gate/receipt.json; corrected to original gate/execution_receipt.json.', 'The initial receiver expected setup-rustup filenames; the original ZIP stores setup/rustup. That receiver-only expectation was corrected after printing the exact original five-member outer set. No original evidence was modified and no CI/science executed or repeated.'],
          'scope': {'all_23_payloads_hashed': True, 'all_319_zip_members_crc_checked': True, 'all_313_gate_manifest_entries_hashed': True,
                    'all_34_source_pins_and_four_snapshots_hashed': True, 'all_42_command_originals_and_streams_checked': True,
                    'original_CLI_binary_downloaded_or_locally_hashed': False, 'candidate_or_agent_reader_executed': False,
                    'tests_reexecuted': False, 'postprocessed_content_tested': False, 'scientific_result': False}}
(ROOT / 'cache_v3_actual_ROOT_RECEPTION.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ('check_count', 'failed_checks', 'suite_counts', 'stage_timings', 'cpu_seconds_self_plus_reaped')}, ensure_ascii=False))
if report['failed_checks']:
    raise SystemExit(1)
