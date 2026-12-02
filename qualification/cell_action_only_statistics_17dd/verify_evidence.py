"""Verify retained bytes and qualification scope; does not execute native tests."""
from pathlib import Path
import gzip
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

def sha(data):
    return hashlib.sha256(data).hexdigest()

receipt = json.loads((HERE / 'receipt.json').read_text())
assert receipt['complete'] is True and 'failure' not in receipt
for phase in receipt['phases']:
    assert phase['exit_code'] == 0
    for stream in ('stdout', 'stderr'):
        assert sha((HERE / (phase['name'] + '.' + stream + '.log')).read_bytes()) == phase[stream + '_sha256']
assert sha((HERE / 'source_input.patch.gz').read_bytes()) == receipt['input_patch_gzip_sha256']
base_raw = gzip.decompress((HERE / 'inventory_base.json.gz').read_bytes())
base = json.loads(base_raw)
base_files = {x['path']: x for x in base['files']}
deltas = json.loads((HERE / 'inventory_deltas.json').read_text())
for label, delta in deltas.items():
    files = base_files.copy()
    for p in delta['removed_paths']:
        del files[p]
    files.update({x['path']: x for x in delta['overrides']})
    m = base.copy()
    m['files'] = [files[p] for p in sorted(files)]
    raw = json.dumps(m, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    assert sha(raw) == delta['inventory_sha256'] == receipt[label]['inventory_sha256']
    assert len(files) == receipt[label]['materialized_files']
    assert len(m['sparse_omitted']) == receipt[label]['sparse_omitted_count']
readback = json.loads((HERE / 'read_verification.json').read_text())
for label in ('before_test', 'after_test', 'after_fix', 'after_fmt'):
    info = readback['inventories'][label]
    assert info['sha256'] == sha(base_raw) == receipt[label]['inventory_sha256']
    assert info['size'] == len(base_raw)
manifest = json.loads((HERE / 'export_manifest.json').read_text())
source_count = 0
for name, meta in manifest.items():
    if name.startswith('source/'):
        p = name.removeprefix('source/')
        assert p.startswith('codex-rs/hepta-neuron/')
        data = (REPO / p).read_bytes()
        assert sha(data) == base_files[p]['sha256']
        source_count += 1
    else:
        assert name.startswith('evidence/')
        data = (HERE / name.removeprefix('evidence/')).read_bytes()
    assert len(data) == meta['bytes'] and sha(data) == meta['sha256']
patch = gzip.decompress((HERE / 'before_test.patch.gz').read_bytes())
assert sha(patch) == receipt['before_test']['patch_sha256']
# Match the native repository's nine-digit object abbreviation explicitly.
local = subprocess.check_output(['git', 'diff', '--abbrev=9', '--binary', receipt['base'],
                                 '--', 'codex-rs/hepta-neuron'], cwd=REPO)
assert local == patch
log = (HERE / 'test.stderr.log').read_text()
assert re.search(r'Summary \[\s*16\.238s\] 320 tests run: 320 passed, 0 skipped', log)
controls = [line.strip() for line in log.splitlines() if 'statistics::action_only::tests::' in line]
assert len(controls) == 5 and all(line.startswith('PASS ') for line in controls)
print(json.dumps({'native_tests_passed': 320, 'native_tests_skipped': 0,
    'native_source_overlay_files_verified': source_count,
    'materialized_files': len(base['files']), 'sparse_omitted': len(base['sparse_omitted']),
    'before_test_through_final_inventory_sha256': sha(base_raw),
    'qualified_source_patch_sha256': sha(patch), 'added_controls': controls}, indent=2))
