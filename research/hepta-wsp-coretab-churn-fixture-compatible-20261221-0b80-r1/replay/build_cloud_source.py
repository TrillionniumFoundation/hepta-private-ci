"""Mechanical text packaging only; never imports replay or upstream modules."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys
import zlib

root = Path(__file__).resolve().parent
base = root.parent
mode = sys.argv[1]
assert mode in ('DRAFT', 'FROZEN')
p_path = root / ('PROTOCOL_DRAFT.json' if mode == 'DRAFT' else 'PROTOCOL.json')
p_raw = p_path.read_bytes()
p = json.loads(p_raw)
assert p['status'] == ('DRAFT_NOT_EXECUTABLE_REVIEW_ONLY' if mode == 'DRAFT' else 'FROZEN_APPROVED_ONCE')
source = (root / 'run_fixture_once.py').read_bytes()
assert hashlib.sha256(source).hexdigest() == p['source_sha256']
assert len(source) == p['source_bytes']
manifest_raw = (base / 'inputs/INPUT_MANIFEST.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest() == p['input_manifest_sha256']
m = json.loads(manifest_raw)
files = {'run_fixture_once.py': source, 'PROTOCOL.json': p_raw,
         'inputs/INPUT_MANIFEST.json': manifest_raw}
assert len(m['files']) == 16 and sum(f['bytes'] for f in m['files']) == 148056
for f in m['files']:
    data = (base / 'inputs' / f['path']).read_bytes()
    assert len(data) == f['bytes'] and hashlib.sha256(data).hexdigest() == f['sha256']
    files['inputs/' + f['path']] = data
payload = {'schema': 'hepta.coretab.cloud-fixed-payload.v1', 'files': [
    {'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
     'base64': base64.b64encode(data).decode()} for name, data in sorted(files.items())]}
raw = (json.dumps(payload, sort_keys=True, separators=(',', ':')) + '\n').encode()
assert len(raw) <= 512 << 10 and len(files) == 19
compressed = zlib.compress(raw, level=9)
assert len(compressed) <= 192 << 10
code = (root / 'cloud_bootstrap.py.in').read_text()
for token, value in [('__PAYLOAD_SHA256__', hashlib.sha256(raw).hexdigest()),
                     ('__COMPRESSED_PAYLOAD_SHA256__', hashlib.sha256(compressed).hexdigest()),
                     ('__PAYLOAD_BASE64__', base64.b64encode(compressed).decode()),
                     ('__PROTOCOL_SHA256__', hashlib.sha256(p_raw).hexdigest())]:
    assert code.count(token) == 1
    code = code.replace(token, value)
ast.parse(code)
assert len(code.encode()) <= 262144, 'formal Colab source byte cap'
output = root / ('cloud_entry.DRAFT.py' if mode == 'DRAFT' else 'cloud_entry.py')
assert not output.exists()
output.write_text(code)
manifest = {'mode': mode, 'encoding': 'zlib+base64 bounded to original exact JSON bytes',
            'compressed_payload_bytes': len(compressed),
            'compressed_payload_sha256': hashlib.sha256(compressed).hexdigest(), 'protocol_sha256': hashlib.sha256(p_raw).hexdigest(),
            'payload_sha256': hashlib.sha256(raw).hexdigest(), 'payload_bytes': len(raw),
            'source_sha256': hashlib.sha256(code.encode()).hexdigest(),
            'source_bytes': len(code.encode()),
            'files': [{k: v for k, v in f.items() if k != 'base64'} for f in payload['files']]}
(root / ('CLOUD_PAYLOAD_DRAFT_MANIFEST.json' if mode == 'DRAFT' else 'CLOUD_PAYLOAD_MANIFEST.json')).write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
print(json.dumps({k: v for k, v in manifest.items() if k != 'files'}, sort_keys=True))
