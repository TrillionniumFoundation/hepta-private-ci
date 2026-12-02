"""Losslessly package the completed native evidence and final source overlay."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import subprocess
import tarfile

E = Path('/home/qian-qi/hepta-action-stats-17dd-evidence-v1')
S = Path('/home/qian-qi/hepta-action-stats-17dd-source-v1')
receipt = json.loads((E / 'receipt.json').read_text())
assert receipt['complete'] and all(p['exit_code'] == 0 for p in receipt['phases'])
labels = ['input_before_format', 'before_test', 'after_test', 'after_fix', 'after_fmt']
base_bytes = (E / 'before_test.inventory.json').read_bytes()
base = json.loads(base_bytes)
by = {x['path']: x for x in base['files']}
deltas = {}
for label in labels:
    raw = (E / (label + '.inventory.json')).read_bytes()
    manifest = json.loads(raw)
    assert {k: v for k, v in manifest.items() if k != 'files'} == {k: v for k, v in base.items() if k != 'files'}
    current = {x['path']: x for x in manifest['files']}
    changes = [v for p, v in sorted(current.items()) if by.get(p) != v]
    removed = sorted(by.keys() - current.keys())
    restored = base.copy()
    r = by.copy()
    for p in removed:
        del r[p]
    r.update({x['path']: x for x in changes})
    restored['files'] = [r[p] for p in sorted(r)]
    rebuilt = json.dumps(restored, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    assert rebuilt == raw
    deltas[label] = {'overrides': changes, 'removed_paths': removed,
                     'inventory_sha256': hashlib.sha256(raw).hexdigest()}
payload = {
    'evidence/receipt.json': (E / 'receipt.json').read_bytes(),
    'evidence/inventory_base.json.gz': gzip.compress(base_bytes, mtime=0),
    'evidence/inventory_deltas.json': (json.dumps(deltas, indent=2) + '\n').encode(),
    'evidence/source_input.patch.gz': (E / 'source_input.patch.gz').read_bytes(),
    'evidence/input_before_format.patch.gz': (E / 'input_before_format.patch.gz').read_bytes(),
    'evidence/before_test.patch.gz': (E / 'before_test.patch.gz').read_bytes(),
}
for p in E.glob('*.log'):
    payload['evidence/' + p.name] = p.read_bytes()
paths = subprocess.check_output(['git', 'diff', '--name-only', 'HEAD', '--', '.'], cwd=S, text=True).splitlines()
assert all(p.startswith('codex-rs/hepta-neuron/') for p in paths), paths
for p in paths:
    payload['source/' + p] = (S / p).read_bytes()
manifest = {p: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
            for p, data in sorted(payload.items())}
payload['export_manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode='w') as t:
    for p, data in sorted(payload.items()):
        info = tarfile.TarInfo(p)
        info.size = len(data)
        info.mtime = 0
        info.mode = 0o644
        t.addfile(info, io.BytesIO(data))
blob = gzip.compress(buf.getvalue(), compresslevel=9, mtime=0)
out = Path('/home/qian-qi/hepta-action-stats-qualified-17dd-v1.tar.gz')
assert not out.exists() or out.read_bytes() == blob
out.write_bytes(blob)
print(json.dumps({'path': str(out), 'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(),
                  'source_files': len(paths), 'entries': len(payload)}))
print('\n'.join(x for x in (E / 'test.stderr.log').read_text().splitlines()
                if 'statistics::action_only::tests' in x))
