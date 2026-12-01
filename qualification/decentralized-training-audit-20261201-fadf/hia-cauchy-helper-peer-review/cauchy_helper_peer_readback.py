"""Independent byte/receipt audit only; no imported research code or model execution."""
import argparse
import hashlib
import json
import pathlib
import re
import struct
import zipfile

if not __debug__:
    raise SystemExit('Assertions must remain enabled for this artifact-only peer reader.')

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('evidence', type=pathlib.Path)
parser.add_argument('--output', type=pathlib.Path)
args = parser.parse_args()
p = args.evidence
raw = (p / 'ORIGINAL.zip').read_bytes()
assert len(raw) == 4124017
assert hashlib.sha256(raw).hexdigest() == '071ca1b185bae337155517d0984624d6c103babfcfdaafa467615ced59ec934d'
with zipfile.ZipFile(p / 'ORIGINAL.zip') as z:
    names = z.namelist()
    assert len(names) == len(set(names))
    files = {n: z.read(n) for n in names}
m = json.loads(files['MANIFEST.json'])['files']
gap = set(m) - set(files)
assert gap == {'SUBJECT_SOURCE/codex-rs/.cargo/config.toml'}
assert set(files) - set(m) == {'MANIFEST.json'}
for name, expected in m.items():
    b = files[name] if name in files else (p / 'SOURCE_RECOVERY_CARGO_CONFIG.toml').read_bytes()
    assert len(b) == expected['bytes'] and hashlib.sha256(b).hexdigest() == expected['sha256'], name
    if name in gap:
        recovered_blob = hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()
        assert recovered_blob == '8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44'
        files[name] = b
source = json.loads(files['SOURCE.json'])
assert source['files'] == json.loads(files['SOURCE_AFTER.json'])
assert source['research_commit'] == '3c3de2b65f1fa309e693c32fe3f6ee81f5494c6c'
assert source['research_tree'] == 'ddb8fbb31680ae021271a5c6fedfd3280651009d'
for key, value in source['files'].items():
    assert hashlib.sha256(files['SUBJECT_SOURCE/' + key]).hexdigest() == value
for prefix in ['research', 'subject', 'hia']:
    assert files['logs/' + prefix + '-head.log'] == files['logs/' + prefix + '-final-head.log']
    assert files['logs/' + prefix + '-tree.log'] == files['logs/' + prefix + '-final-tree.log']
protocol = json.loads(files['frozen/PROTOCOL.json'])
numeric = json.loads(files['NUMERICAL_RESULT.json'])
assert len(numeric['observations']) == 10
counts = {'baseline': 0, 'helper': 0}
rows = []

def digest(v, feature):
    domain = b'hepta.neuron.shared-encoder.' + (b'feature' if feature else b'input') + b'.q24.v1'
    return hashlib.sha256(domain + len(v).to_bytes(8, 'big') + b''.join(struct.pack('>q', w) for w in v)).hexdigest()

for observation in numeric['observations']:
    batch, phase = observation['batch'], observation['phase']
    label = batch + '-' + phase
    req = json.loads(files['rust/' + label + '.input.json'])
    rr = json.loads(files['rust/' + label + '.result.json'])
    assert hashlib.sha256(files['rust/' + label + '.input.json']).hexdigest() == rr['request_sha256']
    rust = rr['result']
    n = len(req['cases'])
    features = [r['features_q24'] for r in rust['records'][:n]]
    assert len(rust['records']) == n * (req['warmup'] + req['repetitions'])
    inputs = [r['features_q24'] for r in req['cases']]
    for idx, record in enumerate(rust['records']):
        assert record['input_digest'] == digest(inputs[idx % n], False)
        assert record['feature_digest'] == digest(record['features_q24'], True)
        assert record['features_q24'] == features[idx % n]
    arms, snapshots = {}, []
    for arm in ['baseline', 'helper']:
        inv = json.loads(files[arm + '/' + label + '.result.json'])
        native = inv['native']
        report = native['report']
        assert native['returncode'] == 0 and native['status'] == 'returned' and native['started'] and native['termination_confirmed']
        assert report['complete'] and report['planned_cases'] == report['completed_cases'] == 1
        assert report['artifact_sha256'] == hashlib.sha256(files[arm + '/cauchy.so']).hexdigest()
        assert report['warmup'] == req['warmup'] and report['repetitions'] == req['repetitions'] and report['measured_calls'] == req['repetitions']
        bufs = [bytes.fromhex(c['data']['bytes_hex']) for c in native['captured_buffers']]
        for c, b in zip(native['captured_buffers'], bufs, strict=True):
            assert c['byte_length'] == len(b) and c['sha256'] == hashlib.sha256(b).hexdigest()
        assert bufs[1] == bytes(w // (1 << 20) for row in inputs for w in row)
        assert list(struct.unpack('<' + 'q' * (len(bufs[2]) // 8), bufs[2])) == [w for row in features for w in row]
        assert observation['arms'][arm]['native_feature_digests'] == [digest(v, True) for v in features]
        assert observation['arms'][arm]['native_input_digests'] == [digest(v, False) for v in inputs]
        assert observation['arms'][arm]['native_cost'] == inv['cost']
        counts[arm] += n * (report['warmup'] + report['measured_calls'])
        snapshots.append(bufs)
        arms[arm] = {'ffi_us_per_row': int(report['total_native_ns']) / (n * req['repetitions'] * 1000), 'outer_wall_ns': inv['cost']['wall_ns']}
    assert snapshots[0] == snapshots[1]
    rows.append({'batch': batch, 'phase': phase, 'order': observation['order'], 'arms': arms, 'rust_driver_us_per_row': int(rust['driver_cost_measured']['elapsed_nanos']) / (n * req['repetitions'] * 1000)})
for arm in ['baseline', 'helper']:
    for name in protocol['native_negatives']:
        inv = json.loads(files[arm + '/controls/' + name + '.result.json'])['native']
        assert inv['status'] == 'trapped' and inv['returncode'] == -6 and inv['started'] and inv['termination_confirmed']
assert counts == {'baseline': 763, 'helper': 763}
log = re.sub(rb'\x1b\[[0-9;]*m', b'', files['logs/original-crate-tests.log'])
assert b'239 tests run: 239 passed, 0 skipped' in log
commands = json.loads(files['COMMANDS.json'])
assert all(x['returncode'] == 0 for x in commands)
cn = [x['name'] for x in commands]
assert cn.index('original-crate-tests') < cn.index('scoped-fix') < cn.index('final-format') < cn.index('research-final-format')
assert not any('test' in name for name in cn[cn.index('scoped-fix') + 1:])
result = {'status': 'passed', 'mode': 'independent artifact-only peer readback; no model or source wrapper executed', 'zip_bytes': len(raw), 'zip_sha256': hashlib.sha256(raw).hexdigest(), 'original_zip_members': len(names), 'manifest_entries': len(m), 'all_original_manifest_members_verified': len(m) - 1, 'separate_source_recovery': {'path': next(iter(gap)), 'bytes': 634, 'git_blob': recovered_blob}, 'actual_source_pins_verified': len(source['files']), 'paired_observations': len(rows), 'native_positive_forwards': counts, 'native_traps_per_arm': len(protocol['native_negatives']), 'original_crate_passed': 239, 'original_crate_skipped': 0, 'source_before_after_equal': True, 'no_tests_after_fix_fmt': True, 'train64': [row for row in rows if row['batch'] == 'train-64'], 'scope': 'One schedule only; FFI counts include helper calls. Rust comparison has a different validation boundary. No final, training, statistical speedup, or full-cost claim.', 'reader_preparation_note': 'First ad hoc readback stopped with TypeError on JSON string timing; this reader explicitly parses those integer timing strings. No scientific execution occurred.'}
if args.output is not None:
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
