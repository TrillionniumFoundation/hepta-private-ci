#!/usr/bin/env python3
"""Read existing HOST evidence only; do not execute tests or models."""
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/daf91a501abb/release027')
checks, streams = [], []

def check(name, actual, expected):
    checks.append(dict(name=name, passed=actual == expected, actual=actual, expected=expected))

def identity(path, rec, label):
    b = Path(path).read_bytes()
    got = dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    check(label, got, {k: rec[k] for k in ('bytes', 'sha256')})
    if 'git_blob_sha' in rec:
        check(label + ':git', hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest(), rec['git_blob_sha'])
    return b

def report(rel, size, sha):
    p = ROOT / rel
    return p, json.loads(identity(p, dict(bytes=size, sha256=sha), rel))

def flags(obj, prefix, expected):
    for key, value in expected.items():
        check(prefix + ':' + key, obj[key], value)

np, n = report('native-host-execution-r5-a4/RESULT.json', 28978,
    '6456ac0709a8e63f2dd10a8d4b2493d5d7f9bcc05ec286c683ca7edf0dec2839')
flags(n, 'native', dict(passed=True, phone_operations=0, qnn_backend_linked=False,
    actual_host_uid=1000, actual_host_euid=1000, synthetic_uid_fixture=True,
    actual_kernel_uid_admission_qualified=False, inputs_unchanged=True))
flags(n['sanitizer_scope'], 'native:sanitizer', dict(address_sanitizer=True,
    undefined_behavior_sanitizer=True, leak_detection_requested=False,
    leak_detection_qualified=False, explicit_host_ptrace_variant=True))
for i, rec in enumerate(n['inputs']):
    identity(rec['path'], rec, 'native:input:' + str(i))
check('native:command-count', len(n['commands']), 15)
for c in n['commands']:
    flags(c, 'native:' + c['label'], dict(rc=0, command_reaped=True))
    for stream in ('stdout', 'stderr'):
        p = np.parent / (c['label'] + '.' + stream)
        rec = dict(bytes=c[stream + '_bytes'], sha256=c[stream + '_sha256'])
        identity(p, rec, 'native:stream:' + p.name)
        streams.append(dict(kind='native', relative=p.name, **rec))

for key, label, total, count_key, count in [
    ('native_contract', 'native-contract', 253, 'checks', 1028),
    ('asan_contract', 'native-contract-asan-no-lsan', 253, 'checks', 1028),
    ('jni_contract', 'jni-contract', 37, 'assertions', 165)]:
    rows = [json.loads(s) for s in (np.parent / (label + '.stdout')).read_text().splitlines()]
    summaries = [r for r in rows if r.get('summary') is True]
    receipts = [r for r in rows if 'receipt' in r]
    check(label + ':summary', summaries, [n[key]['summary']])
    check(label + ':receipt-count', len(receipts), total)
    check(label + ':' + count_key, summaries[0][count_key], count)
    check(label + ':zero-live-backends', summaries[0]['live_backends'], 0)
    check(label + ':case-labels', sorted({r['case'] for r in receipts}), n[key]['cases'])
    violations = []
    for r in receipts:
        x = r['receipt']
        if 'HOST_SYNTHETIC' not in r.get('fixture', ''):
            violations.append('missing-fixture-label')
        for flag in ('authority_granted', 'business_state_committed', 'cpu_dense_fallback'):
            if x.get(flag) is not False:
                violations.append(flag)
        raw = x.get('raw_receipt')
        if isinstance(raw, dict) and raw.get('hardware_precision_observed') is not False:
            violations.append('hardware-precision')
    check(label + ':synthetic-no-authority', violations, [])
    check(label + ':uid-fixture-warning', (np.parent / (label + '.stderr')).read_text(),
        'HOST_TEST_ONLY_GETUID_FIXTURE actual_ruid=1000 actual_euid=1000 returned_uid=10000\n')

wp, w = report('scoped-native-parameter-writer-r1/qualification-r1/RESULT.json', 56621,
    'b0d0857039e1338a9d8435ad179ae1cec307879d54d5129f51c1afb0ce0e6fdf')
flags(w, 'writer', dict(passed=True, exit_code=0, failed=[], case_count=29,
    global_pass=False, phone_calls=0, qnn_calls=0, qnn_graphs_built=False,
    signed_apk_accessed=False, business_adoption_allowed=False,
    runtime_generation_created=False, real_task_training=False,
    synthetic_targets_and_mutations=True))
check('writer:cases', [len(w['cases']), len({c['name'] for c in w['cases']}),
    all(c['passed'] is True for c in w['cases'])], [29, 29, True])
for i, rec in enumerate(w['sources']):
    identity(rec['path'], rec, 'writer:source:' + str(i))

ap, a = report('scoped-native-parameter-writer-r1/qualification-r1/writer-accepted/RESULT.json',
    17673, '0d9362d7f8e3987cbdf6437b756113d85bbb07fbb99209708bf2830aa642925f')
flags(a, 'accepted-writer', dict(status='HOST_PARAMETER_SOURCE_VERIFIED_NOT_DEPLOYABLE',
    host_passed=True, exit_code=0, global_pass=False, original_inputs_unchanged=True,
    phone_calls=0, qnn_calls=0, qnn_graphs_built=False, signed_apk_accessed=False,
    business_adoption_allowed=False, runtime_generation_created=False,
    runtime_generation_adopted=False, compiled_candidate_equals_typed_binding=True,
    training_or_heldout_ground_truth_proven=False, original_historical_generator_recovered=False))
for i, rec in enumerate(a['inputs']):
    identity(rec['path'], rec, 'accepted-writer:input:' + str(i))
for name, rec in a['artifacts'].items():
    identity(ap.parent / name, rec, 'accepted-writer:artifact:' + name)
for kind, obj, count in [('writer', w, 25), ('accepted-writer', a, 7)]:
    check(kind + ':command-count', len(obj['commands']), count)
    for c in obj['commands']:
        flags(c, kind + ':' + c['name'], dict(replayed=False, timed_out=False))
        if kind == 'accepted-writer':
            check(kind + ':exit:' + c['name'], c['returncode'], 0)
        for stream in ('stdout', 'stderr'):
            rec = c[stream]
            identity(rec['path'], rec, kind + ':' + c['name'] + ':' + stream)
            streams.append(dict(kind=kind, command=c['name'], stream=stream,
                relative=str(Path(rec['path']).relative_to(wp.parent)),
                bytes=rec['bytes'], sha256=rec['sha256']))
check('writer:accepted-result-binding', w['accepted_writer_output']['result_sha256'],
    hashlib.sha256(ap.read_bytes()).hexdigest())
binding_inputs = [x for x in a['inputs'] if x['sha256'] == a['typed_input']['binding_sha256']]
check('writer:unique-typed-binding-input', len(binding_inputs), 1)
check('writer:typed-binding-equals-artifact', (ap.parent / 'candidate.bindings.bin').read_bytes()
    == Path(binding_inputs[0]['path']).read_bytes(), True)

result = dict(schema='hepta.root-original-host-record-verification.v1',
    scope='Read original persisted HOST results, source pins, artifacts and output streams only',
    passed=all(c['passed'] for c in checks), record_check_count=len(checks),
    stream_count=len(streams), original_native_commands=15, original_writer_commands=25,
    original_accepted_writer_commands=7, test_commands_reexecuted=0,
    phone_operations=0, qnn_execution=False, android_or_application_qualification=False,
    synthetic_uid_fixture_retained=True, real_kernel_uid_qualified=False,
    leak_sanitizer_qualified=False, writer_real_training_or_utility_qualified=False,
    checks=checks, streams=streams,
    verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
target = Path(__file__).parent / 'INDEPENDENT-VERIFICATION.json'
with target.open('x') as f:
    json.dump(result, f, ensure_ascii=False, indent=2, sort_keys=True)
    f.write('\n')
print(json.dumps(dict(passed=result['passed'], record_checks=len(checks), streams=len(streams),
    result_bytes=target.stat().st_size, result_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
    failures=[c for c in checks if not c['passed']]), ensure_ascii=False))
raise SystemExit(0 if result['passed'] else 1)
