"""Freeze only the temporal qualification; this command submits no work."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib


TEMPLATE = r'''import os
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import base64
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import platform
import sys
import time
import traceback
import zipfile
import zlib

PAYLOAD = __PAYLOAD_LITERAL__
EXPECTED_PAYLOAD = '__PAYLOAD_SHA256__'
packed = base64.b64decode(PAYLOAD, validate=True)
if hashlib.sha256(packed).hexdigest() != EXPECTED_PAYLOAD:
    raise RuntimeError('payload identity mismatch')
payload = json.loads(zlib.decompress(packed))
source = Path('hcsn_temporal_source').resolve()
source.mkdir(exist_ok=False)
for name, row in payload['files'].items():
    relative = PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts or relative.suffix not in ('.py', '.md'):
        raise ValueError('invalid public source member')
    raw = base64.b64decode(row['base64'], validate=True)
    if hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise RuntimeError('member identity mismatch')
    target = source.joinpath(*relative.parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as handle:
        handle.write(raw)

start = time.perf_counter()
errors = {}
result = None
environment = dict(python=platform.python_version())
try:
    import numpy as np
    import scipy
    import mpmath
    environment.update(numpy=np.__version__, scipy=scipy.__version__, mpmath=mpmath.__version__,
        platform=platform.platform(), machine=platform.machine(), device='cpu',
        float64_bytes=np.dtype(np.float64).itemsize)
    entry = source / payload['entry']
    sys.path.insert(0, str(entry.parent))
    name = 'hcsn_cloud_temporal_qualification'
    spec = importlib.util.spec_from_file_location(name, entry)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    result = module.qualify()
except Exception:
    errors['temporal_qualification'] = traceback.format_exc()

bindings = {}
loaded = {}
modules = {Path(name).stem: name for name in payload['files']
           if name.endswith('.py') and name != payload['entry']}
modules['hcsn_cloud_temporal_qualification'] = payload['entry']
for name, relative in modules.items():
    module = sys.modules.get(name)
    actual = Path(module.__file__).resolve() if module is not None else None
    same = actual == source / relative
    digest = hashlib.sha256(actual.read_bytes()).hexdigest() if same else None
    bindings['module:' + name] = same and digest == payload['files'][relative]['sha256']
    loaded[name] = dict(relative_source=relative, expected_module_location=bool(same), sha256=digest)
if result is not None:
    bindings['receipt_members_complete'] = set(result['source_hashes']) == set(payload['files'])
    for relative, digest in result['source_hashes'].items():
        bindings['receipt:' + relative] = relative in payload['files'] and digest == payload['files'][relative]['sha256']
    bindings['expected_thirty_checks'] = len(result['checks']) == 30
if not bindings or not all(bindings.values()):
    errors['source_bindings'] = 'Actual module, source receipt, or frozen check count mismatch.'
report = dict(schema='hepta.hcsn.colab.temporal-qualification.v1',
    recorded_at_utc=datetime.now(timezone.utc).isoformat(),
    source_commit=payload['source_commit'], payload_sha256=EXPECTED_PAYLOAD,
    runner_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    source_hashes={name: row['sha256'] for name, row in payload['files'].items()},
    passed=not errors and result is not None and bool(result['passed']),
    source_binding_checks=bindings, loaded_source_identities=loaded,
    environment=environment, temporal=result, errors=errors,
    elapsed_seconds=time.perf_counter()-start,
    scope=dict(prior_v2_qualifications_reexecuted=False, scaled_cascade_included=False,
        real_dataset_examples=0, pretrained_model_used=False, measured_training_speedup=False))
members = []
for path, value in ((Path('qualification.json'), report), (Path('temporal_qualification.json'), result)):
    if value is None:
        continue
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write('\n')
    members.append(path)
manifest = {str(path): dict(bytes=path.stat().st_size,
    sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in members}
with zipfile.ZipFile('qualification_artifacts.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
    for path in members:
        archive.write(path, str(path))
    archive.writestr('ARTIFACT_MANIFEST.json', json.dumps(manifest, indent=2))
print(json.dumps(dict(passed=report['passed'], checks=len(result['checks']) if result else 0,
    source_binding_checks=len(bindings), errors=list(errors), elapsed_seconds=report['elapsed_seconds'])))
if not report['passed']:
    raise SystemExit(1)
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--hcsn-root', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    expected = json.loads(args.inputs.read_text())
    root = args.hcsn_root.resolve(strict=True)
    records = {}
    for row in expected['files']:
        name = row['path']
        relative = Path(name)
        path = root / relative
        if relative.is_absolute() or '..' in relative.parts or path.is_symlink():
            raise ValueError('invalid source path')
        if not path.is_file() or not path.resolve().is_relative_to(root) or relative.suffix not in ('.py', '.md'):
            raise ValueError('invalid source type')
        raw = path.read_bytes()
        if len(raw) > 200_000 or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('frozen source changed: ' + name)
        if relative.suffix == '.py':
            compile(raw, name, 'exec')
        records[name] = dict(sha256=row['sha256'], base64=base64.b64encode(raw).decode('ascii'))
    payload = dict(source_commit=expected['source_commit'], entry=expected['entry'], files=records)
    packed = zlib.compress(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode(), 9)
    digest = hashlib.sha256(packed).hexdigest()
    source = TEMPLATE.replace('__PAYLOAD_LITERAL__', repr(base64.b64encode(packed).decode('ascii')))
    source = source.replace('__PAYLOAD_SHA256__', digest).encode()
    compile(source, str(args.output), 'exec')
    manifest = dict(schema='hepta.hcsn.temporal-cloud-source.v1', source_commit=expected['source_commit'],
        source_sha256=hashlib.sha256(source).hexdigest(), source_bytes=len(source), payload_sha256=digest,
        entry=expected['entry'], files={name: row['sha256'] for name, row in records.items()},
        expected_artifacts=['qualification.json', 'qualification_artifacts.zip'])
    if args.output.exists() or args.manifest.exists():
        raise FileExistsError('fresh output paths required')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(source)
    with args.manifest.open('x') as handle:
        json.dump(manifest, handle, indent=2)
        handle.write('\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
