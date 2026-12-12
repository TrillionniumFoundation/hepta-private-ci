"""Bounded build and one-time original-TRAIN feature extraction."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parent
READER = Path('reader-stage/qualification/fit53-fixed-reference-20261204/reader')
CARGO = '/home/qian-qi/.cargo/bin/cargo'
RUSTC = '/home/qian-qi/.cargo/bin/rustc'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(path)


def verify_staging():
    plan = json.loads((ROOT / 'STAGE_PLAN.json').read_text())
    for entry in plan['files']:
        got = pin(ROOT / entry['path'])
        assert got['bytes'] == entry['bytes'] and got['sha256'] == entry['sha256'], entry['path']
    return plan


def identity():
    base = ROOT / 'reader-stage'
    source = base / READER.relative_to('reader-stage') / 'src/source_identity.rs'
    paths = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!', source.read_text())
    assert len(paths) == 14
    digest = hashlib.sha256(b'hepta.fit53-train64-feature-reader-source.v1\0')
    files = []
    for path in paths:
        raw = (base / path).read_bytes(); name = path.encode()
        digest.update(len(name).to_bytes(8, 'little')); digest.update(name)
        digest.update(len(raw).to_bytes(8, 'little')); digest.update(raw)
        files.append({'path': path, 'bytes': len(raw), 'sha256': sha(raw)})
    return {'implementation_sha256': digest.hexdigest(), 'files': files}


def build():
    verify_staging()
    out = ROOT / 'build'; out.mkdir(mode=0o700)
    start = time.perf_counter()
    result = {'schema': 'hepta.train64.feature-build.v1', 'status': 'running', 'model_calls': 0, 'commands': []}
    try:
        available = next(int(x.split()[1]) * 1024 for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:'))
        result['memory_available_before'] = available
        assert available >= 2 * 1024**3, 'Insufficient currently free memory for small reader build'
        compiler = subprocess.run([RUSTC, '+1.95.0', '-Vv'], capture_output=True, text=True, check=True, timeout=10)
        assert compiler.stdout.startswith('rustc 1.95.0 (59807616e 2026-04-14)\n')
        result['compiler'] = compiler.stdout
        env = dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_BUILD_JOBS='1', CARGO_TARGET_DIR=str(out / 'target'))
        manifest = str(ROOT / READER / 'Cargo.toml')
        commands = [
            ('fmt', [CARGO, '+1.95.0', 'fmt', '--manifest-path', manifest]),
            ('nextest', [CARGO, '+1.95.0', 'nextest', 'run', '--manifest-path', manifest, '--locked', '--offline', '--no-fail-fast', '--test-threads', '1']),
            ('clippy', [CARGO, '+1.95.0', 'clippy', '--manifest-path', manifest, '--locked', '--offline', '--all-targets', '--', '-D', 'warnings']),
            ('release', [CARGO, '+1.95.0', 'build', '--manifest-path', manifest, '--locked', '--offline', '--release', '--jobs', '1'])]
        for name, args in commands:
            then = time.perf_counter()
            proc = subprocess.run(args, env=env, capture_output=True, timeout=120)
            (out / (name + '.stdout')).write_bytes(proc.stdout)
            (out / (name + '.stderr')).write_bytes(proc.stderr)
            result['commands'].append({'name': name, 'args': args, 'exit_code': proc.returncode, 'wall_seconds': time.perf_counter() - then})
            assert proc.returncode == 0, name + ' failed'
        result['source_identity'] = identity()
        binary = out / 'target/release/fit53-fixed-reference-native-reader'
        result['binary'] = pin(binary)
        with tarfile.open(out / 'FORMATTED_SOURCE.tar.gz', 'w:gz') as archive:
            for entry in result['source_identity']['files']:
                archive.add(ROOT / 'reader-stage' / entry['path'], arcname=entry['path'])
        result['source_archive'] = pin(out / 'FORMATTED_SOURCE.tar.gz')
        result['status'] = 'PASS'
    except BaseException as error:
        result['status'] = 'FAIL'; result['error'] = repr(error)
    result['wall_seconds'] = time.perf_counter() - start
    result['result_file'] = str(out / 'BUILD_RESULT.json')
    receipt = save(out / 'BUILD_RESULT.json', result)
    print(json.dumps({'receipt': receipt, 'status': result['status'], 'commands': result['commands'], 'error': result.get('error'), 'binary': result.get('binary'), 'source_identity': result.get('source_identity'), 'source_archive': result.get('source_archive')}, sort_keys=True))
    if result['status'] != 'PASS':
        raise SystemExit(2)


def extract():
    # The source formatter runs only during build. Bind its final bytes here,
    # before the first scientific call, rather than claiming the pre-format hash.
    plan = json.loads((ROOT / 'STAGE_PLAN.json').read_text())
    for entry in plan['files']:
        if not entry['path'].startswith('reader-stage/'):
            got = pin(ROOT / entry['path'])
            assert got['bytes'] == entry['bytes'] and got['sha256'] == entry['sha256']
    built = json.loads((ROOT / 'build/BUILD_RESULT.json').read_text())
    assert built['status'] == 'PASS' and identity() == built['source_identity']
    binary = Path(built['binary']['path'])
    assert pin(binary) == built['binary']
    model = (ROOT / 'artifacts/TRAINED_MODEL.json').read_text()
    reference = (ROOT / 'artifacts/ENVIRONMENT_REFERENCE.json').read_text()
    assert sha(model.encode()) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
    assert sha(reference.encode()) == '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
    paths = [ROOT / f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json' for i in range(64)]
    schedules = [{'public_json': p.read_text(), 'expected_public_sha256': sha(p.read_bytes())} for p in paths]
    assert len({x['expected_public_sha256'] for x in schedules}) == 64
    out = ROOT / 'extraction'; out.mkdir(mode=0o700)
    freeze = {'schema': 'hepta.train64.feature-extraction-freeze.v1', 'source_identity': built['source_identity'], 'binary': built['binary'], 'model': pin(ROOT / 'artifacts/TRAINED_MODEL.json'), 'reference': pin(ROOT / 'artifacts/ENVIRONMENT_REFERENCE.json'), 'schedules': [pin(p) for p in paths], 'model_calls': 32, 'order': list(range(64)), 'new_draws': 0, 'fresh64_test_accessed': False, 'stage_plan': pin(ROOT / 'STAGE_PLAN.json')}
    freeze_pin = save(out / 'EXECUTION_FREEZE.json', freeze)
    start, cpu_start = time.perf_counter(), time.process_time()
    result = {'schema': 'hepta.train64.feature-extraction.v1', 'status': 'running', 'freeze': freeze_pin, 'calls': [], 'rows': 0, 'worlds': 0, 'new_draws': 0, 'optimizer_calls': 0, 'owner_calls': 0}
    try:
        for i in range(0, 64, 2):
            assert time.perf_counter() - start <= 120, 'overall extraction wall budget'
            request = {'profile': 'hepta.fit53-train64-feature-reader.v1', 'expected_implementation_sha256': built['source_identity']['implementation_sha256'], 'original_json': model, 'expected_original_sha256': sha(model.encode()), 'candidate_json': model, 'expected_candidate_sha256': sha(model.encode()), 'environment_reference_json': reference, 'expected_environment_reference_sha256': sha(reference.encode()), 'worlds': schedules[i:i+2]}
            raw = (json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
            request_path = out / f'{i:02d}.request.json.gz'
            with request_path.open('xb') as stream:
                stream.write(gzip.compress(raw, compresslevel=4, mtime=0))
            then = time.perf_counter()
            proc = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=35)
            (out / f'{i:02d}.stderr').write_bytes(proc.stderr)
            response_path = out / f'{i:02d}.response.json.gz'
            with response_path.open('xb') as stream:
                stream.write(gzip.compress(proc.stdout, compresslevel=4, mtime=0))
            assert proc.returncode == 0, f'native {i}: {proc.returncode}'
            assert len(proc.stdout) <= 16 * 1024**2 + 1
            response = json.loads(proc.stdout)
            assert response['source_identity']['implementation_sha256'] == built['source_identity']['implementation_sha256']
            assert response['request_sha256'] == sha(raw)
            assert response['original_sha256'] == response['candidate_sha256'] == sha(model.encode())
            assert len(response['worlds']) == 2
            count = 0
            for offset, world in enumerate(response['worlds']):
                assert world['public_sha256'] == schedules[i+offset]['expected_public_sha256']
                for row in world['rows']:
                    assert row['feature_scores_bit_identical_to_native_node']
                    assert row['baseline_scores_f64_le_hex'] == row['candidate_scores_f64_le_hex']
                    assert row['baseline_action'] == row['candidate_action']
                    for field, width in [('public',43),('mass',33),('bank',9),('hidden',48),('out',4)]:
                        assert len(row[f'feature_{field}_f64_le_hex']) == width * 16
                    count += 1
            result['calls'].append({'ordinals': [i,i+1], 'request_sha256': sha(raw), 'response_sha256': sha(proc.stdout), 'request': pin(request_path), 'response': pin(response_path), 'rows': count, 'wall_seconds': time.perf_counter()-then, 'native_wall_seconds': response['wall_seconds'], 'exit_code': proc.returncode})
            result['worlds'] += 2; result['rows'] += count
            print(json.dumps({'completed_worlds': result['worlds'], 'rows': result['rows']}, sort_keys=True), flush=True)
        assert len(result['calls']) == 32 and result['worlds'] == 64
        result['status'] = 'PASS'
    except BaseException as error:
        result['status'] = 'FAIL'; result['error'] = repr(error)
    result['wall_seconds'] = time.perf_counter() - start
    result['parent_cpu_seconds'] = time.process_time() - cpu_start
    result['children_cpu_seconds'] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    result['source_unchanged'] = identity() == built['source_identity']
    receipt = save(out / 'RESULT.json', result)
    print(json.dumps({'status': result['status'], 'receipt': receipt, 'worlds': result['worlds'], 'rows': result['rows'], 'wall_seconds': result['wall_seconds'], 'error': result.get('error')}, sort_keys=True))
    if result['status'] != 'PASS':
        raise SystemExit(2)


if __name__ == '__main__':
    {'build': build, 'extract': extract}[sys.argv[1]]()
