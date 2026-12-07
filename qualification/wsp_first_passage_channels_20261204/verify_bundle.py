"""Read-only published-byte and original-plan identity verification."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
manifest = json.loads((root/'MANIFEST.json').read_text())
mapping = json.loads((root/'INPUT_MAP.json').read_text())['original_absolute_to_bundle_relative']
count = 0

def read_safe(name):
    path = (root/name).resolve()
    assert path.is_relative_to(root) and path.is_file(), name
    return path.read_bytes()

for name, pin in manifest['files'].items():
    raw = read_safe(name)
    assert len(raw) == pin['bytes']
    assert hashlib.sha256(raw).hexdigest() == pin['sha256']
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == pin['git_blob_sha1']
    count += 1

for prefix in ('', 'independent/'):
    plan_bytes = read_safe(prefix+'PLAN.json')
    plan = json.loads(plan_bytes)
    for name, pin in plan['sources'].items():
        raw = read_safe(prefix+name)
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256']
    for name, pin in plan['inputs'].items():
        raw = read_safe(mapping[pin['path']])
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], name
    result = json.loads(read_safe(prefix+'output/RESULT.json'))
    assert result['status'] == 'PASS'
    assert result['plan_sha256'] == hashlib.sha256(plan_bytes).hexdigest()
    receipt = json.loads(read_safe(prefix+'EXECUTION_RECEIPT.json'))
    assert receipt['returncode'] == 0 and receipt['timeout'] is False
    for name in ('stdout.log', 'stderr.log'):
        raw = read_safe(prefix+name)
        assert len(raw) == receipt[name]['bytes'] and hashlib.sha256(raw).hexdigest() == receipt[name]['sha256']

assert json.loads(read_safe('output/RESULT.json'))['generator_words_sha256'] == hashlib.sha256(read_safe('output/GENERATOR_WORDS.json')).hexdigest()
print(json.dumps({'status': 'PASS', 'published_files': count, 'scientific_entrypoints_invoked': 0,
                  'policy_forwards': 0, 'fits': 0, 'network_calls': 0, 'files_changed': 0}, sort_keys=True))
