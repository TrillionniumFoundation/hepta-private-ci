from pathlib import Path
import ast
import base64
import hashlib
import json
import sys
import zlib

root = Path('/home/qian-qi/HeptaRuntimeTasks/objective-qwen-managed-profile-4379-v4')
template = sys.stdin.buffer.read()
assert hashlib.sha256(template).hexdigest() == '19c8bde18514a9cab113a01e35df40f3d0bd48d1393d738e1a8d2cceb6d3f143'
metadata_result = json.loads((root / 'METADATA_RESTORE.json').read_text())
assert metadata_result['ok'] and metadata_result['bytes_read'] == 35040
constants = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(template).body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ['ASSETS', 'REPOSITORY', 'REVISION', 'PACKAGES', 'INPUT_PROFILE', 'OUTPUT_PROFILE']}
assert constants['REPOSITORY'] == metadata_result['pins']['repository']
assert constants['REVISION'] == metadata_result['pins']['revision']
payload = {}
for row in metadata_result['pins']['files']:
    assert row in constants['ASSETS']
    raw = (root / 'hf_metadata' / row['filename']).read_bytes()
    assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    payload[row['filename']] = base64.b64encode(zlib.compress(raw, 9)).decode('ascii')
assert set(payload) == {'LICENSE', 'README.md', 'tokenizer_config.json'}
source = template.replace(b'__PINNED_HF_METADATA_V4__', json.dumps(payload, separators=(',', ':'), sort_keys=True).encode())
assert len(source) < 262144
compile(source, 'qwen_profile_restore_v4.py', 'exec')
result = {'schema': 'hepta.qwen-frozen-preinstalled-backend.v4', 'source_bytes': len(source), 'source_sha256': hashlib.sha256(source).hexdigest(), 'template_sha256': hashlib.sha256(template).hexdigest(), 'payload_file_count': len(payload), 'payload_raw_bytes': metadata_result['bytes_read'], 'asset_count': len(constants['ASSETS']), 'backend_pins': constants['PACKAGES'], 'network': False, 'pip_installs': 0, 'asset_identity_required_before_model_load': True, 'fixture_limit': 1, 'zlib_compile_version': zlib.ZLIB_VERSION, 'zlib_runtime_version': zlib.ZLIB_RUNTIME_VERSION, 'python': sys.version}
with (root / 'qwen_profile_restore_v4.py').open('xb') as stream:
    stream.write(source)
with (root / 'SOURCE_FREEZE.json').open('x') as stream:
    json.dump(result, stream, indent=2)
    stream.write('\n')
print(json.dumps(result))
