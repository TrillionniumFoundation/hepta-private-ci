"""Read-only verification of returned compiler metadata; no Rust or model execution."""
import hashlib
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).parent
REMOTE = '/home/qian-qi/work/ndu-main-real-types-compile-29c21622-20261226-v1/'
checks = []
def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)
def hashb(b): return hashlib.sha256(b).hexdigest()
def content(v):
    if v.get('status') == 'fulfilled': v = v['value']
    if v.get('isError'): raise ValueError('Original tool error')
    return v['structuredContent'] if v.get('structuredContent') is not None else json.loads(v['content'][0]['text'])
def raw_text(v):
    if v.get('status') == 'fulfilled': v = v['value']
    return v['content'][0]['text'].encode()
def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(raw)
def get(relative): return (ROOT / 'actual_originals' / relative).read_bytes()

for batch in (1, 2):
    v = content(json.loads((ROOT / f'ACTUAL_CONTROLS_{batch:02d}_TOOL.original.json').read_bytes()))
    for f in v['files']:
        raw = f['text'].encode(); name = f['path'].removeprefix(REMOTE)
        check('returned_identity:' + name, f['path'].startswith(REMOTE) and f['eof'] and len(raw) == f['size'] and hashb(raw) == f['sha256'])
        put(ROOT / 'actual_originals' / name, raw)

observations = json.loads((ROOT / 'NORMAL_OBSERVATION_01_TOOL.original.json').read_bytes())
status = content(observations[0]); logs = content(observations[1])
put(ROOT / 'actual_originals/NORMAL_STATUS.original.json', raw_text(observations[0]))
put(ROOT / 'actual_originals/NORMAL_LOGS.original.json', raw_text(observations[1]))
check('normal_terminal', status['job_id'] == logs['job_id'] == '1a2b577fbed-d253-38c46' and status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] and status['output_durable'] and not status['timed_out'])
for stream in ('stdout', 'stderr'):
    s = logs[stream]; raw = bytes.fromhex(s['bytes_hex'])
    check('normal_stream:' + stream, s['offset'] == 0 and s['next_offset'] == s['size'] == len(raw) == status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored'] and s['eof'] and raw.decode() == s['text'] and status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
    put(ROOT / f'actual_originals/NORMAL_{stream}.original', raw)

result = json.loads(get('run_v1/RESULT.json'))
check('result_success', result['passed'] and result['error'] is None and result['finalization_errors'] == [] and result['result']['tests_passed'] == 10)
summary = json.loads(get('NORMAL_stdout.original'))
check('normal_result_binding', summary['passed'] and summary['result']['bytes'] == len(get('run_v1/RESULT.json')) and summary['result']['sha256'] == hashb(get('run_v1/RESULT.json')) and summary['finalization_errors'] == [])
for tag in ('CARGO_METADATA', 'CARGO_TEST'):
    process = json.loads(get('run_v1/' + tag + '.PROCESS.json'))
    check(tag + ':successful_return', process['exit_code'] == 0 and process['error'] is None)
    for stream in ('stdout', 'stderr'):
        raw = get('run_v1/' + tag + '.' + stream + '.original')
        check(tag + ':' + stream + ':complete_identity', process[stream]['bytes'] == len(raw) and process[stream]['sha256'] == hashb(raw))

test_out = get('run_v1/CARGO_TEST.stdout.original').decode()
source_tests = set(re.findall(r'^fn ([a-z0-9_]+)\(\) \{', (ROOT / 'new_source/interface_contract.rs').read_text(), flags=re.M))
actual_tests = set(re.findall(r'^test ([a-z0-9_]+) \.\.\. ', test_out, flags=re.M))
check('exact_ten_named_contract_tests', source_tests == actual_tests and len(actual_tests) == 10)
check('ten_passed_no_ignored', 'test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' in test_out)
messages = [json.loads(line) for line in test_out.splitlines() if line.startswith('{')]
check('cargo_build_finished', [m['success'] for m in messages if m.get('reason') == 'build-finished'] == [True])
artifacts = [m for m in messages if m.get('reason') == 'compiler-artifact']
for package, source in [('codex-hepta-types', 'hepta-types/src/lib.rs'), ('codex-hepta-ndu-research-bridge-proposal', 'bridge/runtime_envelope.rs')]:
    rows = [m for m in artifacts if '#' + package + '@' in m['package_id'] and m['target']['kind'] == ['lib']]
    check('real_compile:' + package, len(rows) == 1 and not rows[0]['fresh'] and rows[0]['target']['src_path'] == REMOTE + 'run_v1/build/' + source)

source_mf = json.loads((ROOT / 'SOURCE_MANIFEST.json').read_bytes())
before = json.loads(get('run_v1/SOURCE_BEFORE.json'))['members']
after = json.loads(get('run_v1/SOURCE_AFTER.json'))['members']
check('all_source_members_before_after', before == after and len(before) == len(source_mf['members']) == 66)
for wanted, row in zip(source_mf['members'], before):
    check('source:' + wanted['path'], {k: row[k] for k in ('path', 'bytes', 'sha256')} == wanted)
fixed = json.loads((ROOT / 'PINNED_SOURCE_MANIFEST.json').read_bytes())
for f in fixed['members']:
    raw = (ROOT / 'pinned_main' / f['path']).read_bytes()
    check('fixed_main_git_blob:' + f['path'], hashb(raw) == f['sha256'] and len(raw) == f['bytes'] and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == f['git_blob'])
for name in ('runtime_envelope.rs', 'research_contract.rs'):
    check('frozen_proposal_unmodified:' + name, (ROOT / 'proposal' / name).read_bytes() == (ROOT.parent / 'runtime_hia_main_integration_v2/proposal' / name).read_bytes())
main_lock = {(x['name'], x['version']): x for x in tomllib.loads((ROOT / 'pinned_main/codex-rs/Cargo.lock').read_text())['package']}
resolved = tomllib.loads(get('run_v1/Cargo.lock.resolved.original').decode())
registry = [x for x in resolved['package'] if 'source' in x]
check('ten_registry_packages', len(registry) == 10)
for p in registry:
    original = main_lock[(p['name'], p['version'])]
    check('main_lock_package:' + p['name'], p['source'] == original['source'] and p['checksum'] == original['checksum'])
check('offline_and_locked_test', '--offline' in result['result']['cargo_test']['argv'] and '--locked' in result['result']['cargo_test']['argv'])
check('no_scientific_or_dispatch_claim', result['result']['research_calls'] == result['result']['target_reads'] == result['result']['runtime_dispatch_calls'] == 0 and not result['result']['registered_worker'] and not result['result']['full_main_ci_claimed'] and not result['result']['scientific_qualification_claimed'])
report = {'schema': 'hepta.real-types.compiler-originals-review.v1', 'passed': True,
          'checks': checks, 'checks_count': len(checks), 'tests': sorted(actual_tests),
          'compile_calls_performed_by_this_reader': 0, 'model_or_target_calls': 0}
put(ROOT / 'LOCAL_CONTROLS_REVIEW.json', (json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n').encode())
print(json.dumps({'passed': True, 'checks': len(checks), 'tests': len(actual_tests)}))
