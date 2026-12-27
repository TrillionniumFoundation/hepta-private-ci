"""Create-only source/old-return materialization; AST only, no candidate imports."""
from pathlib import Path, PurePosixPath
import ast
import base64
import gzip
import hashlib
import io
import json
import os
import resource
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-text-q13-split-metadata-29c21622-v2')
PACKET_SHA = '68da24cc508114adc47468329bca9f79f338a94f72da3ab36f87a2cca77f84f8'
MANIFEST_SHA = '497945854c68c6d46a1693ec2c50bfb61a748d5fb33f602c17b7bbd96e1ed967'
EXPECTED_FILES = 24
EXPECTED_AST = 6
EXPECTED_SIDECARS = {'ROOT_BINDING.json': {'bytes': 852, 'sha256': '0de7fb51e734d6dc392097ee730664d6df6ef32186124d600cdb49c76ecb9bee'}}
STARTED = time.monotonic()


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    syncdir(path.parent)
    if path.read_bytes() != raw:
        raise IOError('Full create-only byte readback failed')
    return pin(raw)


def bounded():
    if time.monotonic()-STARTED > 90:
        raise TimeoutError('Source-only wall cap')


def main():
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
    wire = sys.stdin.buffer.read((1 << 20)+1)
    if len(wire) > 1 << 20:
        raise ValueError('Bounded one-MiB source transfer')
    compressed = base64.b64decode(wire, validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode='rb') as f:
        raw = f.read((4 << 20)+1)
        if len(raw) > 4 << 20 or f.read(1):
            raise ValueError('Bounded complete gzip source packet')
    if len(raw) > 4 << 20 or pin(raw)['sha256'] != PACKET_SHA:
        raise ValueError('Complete fixed source packet')
    packet = json.loads(raw)
    decoded = {}
    for item in packet['files']:
        name = item['name']; rel = PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or str(rel) != name or name in decoded:
            raise ValueError('Unique safe source-relative path')
        body = base64.b64decode(item['base64'], validate=True)
        if pin(body) != {'bytes': item['bytes'], 'sha256': item['sha256']}:
            raise ValueError('Source packet member complete identity')
        decoded[name] = body
    if len(decoded) != EXPECTED_FILES or sum(map(len, decoded.values())) > 3 << 20:
        raise ValueError('Bounded fixed source closure')
    mf = decoded['SOURCE_MANIFEST.json']
    if pin(mf)['sha256'] != MANIFEST_SHA:
        raise ValueError('Fixed source manifest identity')
    entries = json.loads(mf)['members']
    if set(decoded) != {r['path'] for r in entries} | {'SOURCE_MANIFEST.json'}:
        raise ValueError('Complete source namespace')
    for row in entries:
        if pin(decoded[row['path']]) != {'bytes': row['bytes'], 'sha256': row['sha256']}:
            raise ValueError('Manifest member identity')
    sidecars = {}
    for item in packet['sidecars']:
        name = item['name']
        if name not in EXPECTED_SIDECARS or name in sidecars:
            raise ValueError('Only the exact ROOT_BINDING sidecar')
        body = base64.b64decode(item['base64'], validate=True)
        if pin(body) != EXPECTED_SIDECARS[name] or pin(body) != {k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('Original control or authorization sidecar identity')
        sidecars[name] = body
    if set(sidecars) != set(EXPECTED_SIDECARS) or sum(map(len, sidecars.values())) > 65536:
        raise ValueError('Complete bounded metadata sidecar')
    job = os.environ.get('HEPTA_RUNTIME_JOB_ID')
    if not job or not job.isascii() or len(job) > 128 or any(c.isspace() for c in job):
        raise ValueError('Actual original normal runtime parent job required')
    if (not ROOT.parent.is_dir() or ROOT.parent.stat().st_uid != os.geteuid()
            or any(p.is_symlink() for p in (ROOT, *ROOT.parents))):
        raise ValueError('Existing owned parent without symlink')
    ROOT.mkdir(mode=0o700, exist_ok=False); syncdir(ROOT.parent)
    package = ROOT/'source_package'; package.mkdir(mode=0o700, exist_ok=False)
    output = ROOT/'source_preparation_v2'; output.mkdir(mode=0o700, exist_ok=False); syncdir(ROOT)
    checked, sidecar_checked, python_files, error, archive = {}, {}, [], None, None
    try:
        write(output/'SOURCE_PACKET.original.json', raw)
        for name in sorted(sidecars):
            bounded(); target = ROOT/name
            write(target, sidecars[name])
            returned = target.read_bytes()
            if returned != sidecars[name]:
                raise IOError('Complete original metadata sidecar readback')
            sidecar_checked[name] = pin(returned)
        for name in sorted(decoded):
            bounded(); target = package/name
            for parent in reversed(target.parents):
                if parent == package or package in parent.parents:
                    if not parent.exists():
                        parent.mkdir(mode=0o700, exist_ok=False); syncdir(parent.parent)
                    if parent.is_symlink() or not parent.is_dir():
                        raise ValueError('Source namespace')
            write(target, decoded[name])
            returned = target.read_bytes()
            if returned != decoded[name]:
                raise IOError('Complete source member readback')
            checked[name] = pin(returned)
            if name.endswith('.py'):
                tree = ast.parse(returned, filename=str(target))
                compile(tree, str(target), 'exec', dont_inherit=True)
                python_files.append(name)
        if len(python_files) != EXPECTED_AST:
            raise ValueError('Exact AST closure')
        write(output/'SOURCE_AFTER.json', encode(checked))
        write(output/'CONTROL_AFTER.json', encode(sidecar_checked))
        write(output/'STATIC_REPORT.json', encode({'passed': True, 'source_manifest_sha256': MANIFEST_SHA,
            'files': EXPECTED_FILES, 'sidecars': sidecar_checked, 'AST_compile_only': python_files, 'candidate_imports': 0,
            'new_math_model_native_codec_target_calls': 0, 'old_input_original_copied_not_evaluated': True,
            'normal_job': job}))
        members = {'source_package/'+n: pin(b) for n,b in decoded.items()}
        members.update({n: pin(b) for n,b in sidecars.items()})
        for path in sorted(output.iterdir()):
            members['source_preparation_v2/'+path.name] = pin(path.read_bytes())
        write(output/'FILE_MANIFEST.json', encode({'files': members}))
        members['source_preparation_v2/FILE_MANIFEST.json'] = pin((output/'FILE_MANIFEST.json').read_bytes())
        path = ROOT/'SOURCE_PREPARATION.original.zip'
        with path.open('xb') as f:
            with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
                for name in sorted(members):
                    bounded(); z.write(ROOT/name, name)
            f.flush(); os.fsync(f.fileno())
        syncdir(ROOT)
        if path.stat().st_size > 16 << 20:
            raise ValueError('Source-only ZIP cap')
        with zipfile.ZipFile(path) as z:
            if z.namelist() != sorted(members):
                raise ValueError('Whole source-only archive member set')
            for info in z.infolist():
                bounded(); h=hashlib.sha256(); size=0
                with z.open(info) as f:
                    for block in iter(lambda:f.read(1 << 16), b''):
                        size += len(block); h.update(block)
                        if size > members[info.filename]['bytes']:
                            raise ValueError('Member size bound')
                if {'bytes':size,'sha256':h.hexdigest()} != members[info.filename]:
                    raise IOError('Whole archive SHA/CRC/EOF')
        archive = {'path': str(path), **pin(path.read_bytes()), 'members': len(members), 'full_SHA_CRC_EOF': True}
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    result = {'passed': error is None, 'error': error, 'source_manifest_sha256': MANIFEST_SHA,
        'checked': checked, 'sidecars_checked': sidecar_checked, 'AST_compile_only': python_files, 'archive': archive,
        'candidate_imports': 0, 'math_model_native_target_calls': 0, 'auto_retry': False,
        'wall_seconds': time.monotonic()-STARTED,
        'normal_job': job}
    write(output/'PROCESS.json', encode(result))
    print(json.dumps({'passed': result['passed'], 'files': len(checked), 'sidecars': len(sidecar_checked), 'AST': len(python_files),
        'source_manifest_sha256': MANIFEST_SHA, 'archive': archive, 'error': error,
        'candidate_imports': 0, 'scientific_calls': 0}, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
