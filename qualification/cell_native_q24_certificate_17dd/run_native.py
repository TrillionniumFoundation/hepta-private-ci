"""One bounded gate in the prior 324-test source path; no model training."""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import time
import zlib

SOURCE = Path('/home/qian-qi/hepta-action-batch-17dd-source-v1')
TARGET = '/home/qian-qi/hepta-cell-preflight-17dd-target'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def interrupted(signum, frame):
    raise InterruptedError(f'original runtime signal {signum}; do not redispatch')


payload = Path(sys.argv[1]).read_bytes()
assert sha(payload) == sys.argv[2]
data = json.loads(zlib.decompress(payload))
source_commit = data['source_commit']
assert len(source_commit) == 40 and all(c in '0123456789abcdef' for c in source_commit)
EVIDENCE = Path(f'/home/qian-qi/hepta-native-q24-{source_commit[:12]}-17dd-evidence')
ARCHIVE = Path(f'/home/qian-qi/hepta-native-q24-{source_commit[:12]}-17dd.tar.gz')
BASE_INVENTORY = data['expected_inventory_sha256']
signal.signal(signal.SIGTERM, interrupted)
EVIDENCE.mkdir(exist_ok=False)
(EVIDENCE / 'inventories').mkdir()
started = time.monotonic_ns()
receipt = {'source': str(SOURCE), 'target': TARGET, 'phases': [], 'complete': False,
           'profile': 'native-q24-certificate-one-scoped-gate-v1',
           'expected_pre_overlay_inventory_sha256': BASE_INVENTORY,
           'model_training_jobs': 0, 'encoder_fixture': 'synthetic projection, real owner/batch API'}
env = dict(os.environ, CARGO_TARGET_DIR=TARGET, CARGO_BUILD_JOBS='2',
           CARGO_INCREMENTAL='0', CARGO_PROFILE_DEV_DEBUG='0')
env['PATH'] = '/home/qian-qi/.cargo/bin:' + env['PATH']
receipt['explicit_environment'] = {key: env[key] for key in (
    'PATH', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_PROFILE_DEV_DEBUG')}


def save():
    receipt['elapsed_nanos'] = time.monotonic_ns() - started
    (EVIDENCE / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')


def run(name, argv, cwd):
    phase = {'name': name, 'argv': argv, 'cwd': str(cwd), 'started_nanos': time.monotonic_ns()}
    receipt['phases'].append(phase)
    save()
    out, err = EVIDENCE / (name + '.stdout.log'), EVIDENCE / (name + '.stderr.log')
    try:
        with out.open('wb') as stdout, err.open('wb') as stderr:
            result = subprocess.run(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr)
        phase['exit_code'] = result.returncode
    finally:
        phase['elapsed_nanos'] = time.monotonic_ns() - phase['started_nanos']
        for kind, path in (('stdout', out), ('stderr', err)):
            if path.exists():
                phase[kind + '_sha256'] = sha(path.read_bytes())
        save()
    print(json.dumps(phase), flush=True)
    if result.returncode:
        raise RuntimeError(f'{name} failed; original logs retained')


def inventory(label):
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '-z'], cwd=SOURCE).decode().split('\0')
    files, missing = [], []
    for relative in sorted(set(paths) - {''}):
        path = SOURCE / relative
        if path.is_symlink():
            files.append({'path': relative, 'symlink': os.readlink(path)})
        elif path.is_file():
            data = path.read_bytes()
            files.append({'path': relative, 'bytes': len(data), 'sha256': sha(data)})
        else:
            missing.append(relative)
    raw = json.dumps({'scope': 'materialized git-index files; sparse omissions explicit',
                      'files': files, 'sparse_omitted': missing},
                     sort_keys=True, separators=(',', ':')).encode() + b'\n'
    digest = sha(raw)
    destination = EVIDENCE / 'inventories' / (digest + '.json.gz')
    if not destination.exists():
        destination.write_bytes(gzip.compress(raw, mtime=0))
    receipt[label] = {'inventory_sha256': digest, 'materialized_files': len(files),
                      'sparse_omitted_count': len(missing)}
    save()
    return digest


def package():
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w') as tar:
        for path in sorted(EVIDENCE.rglob('*')):
            if path.is_file():
                content = path.read_bytes()
                info = tarfile.TarInfo(str(path.relative_to(EVIDENCE)))
                info.size, info.mtime, info.mode = len(content), 0, 0o644
                tar.addfile(info, io.BytesIO(content))
    blob = gzip.compress(buffer.getvalue(), mtime=0)
    with ARCHIVE.open('xb') as handle:
        handle.write(blob)
    print(json.dumps({'archive': str(ARCHIVE), 'bytes': len(blob), 'sha256': sha(blob),
                      'complete': receipt['complete']}), flush=True)


try:
    receipt['source_commit'] = data['source_commit']
    receipt['rust_source_pins'] = [{k: v for k, v in item.items() if k != 'content'} for item in data['files']]
    (EVIDENCE / 'input.zlib').write_bytes(payload)
    (EVIDENCE / 'runner.py').write_bytes(Path(__file__).read_bytes())
    assert inventory('before_overlay') == BASE_INVENTORY, 'prior source snapshot changed'
    for item in data['files']:
        path = SOURCE / item['path']
        assert item['path'].startswith('codex-rs/hepta-neuron/src/') and path.suffix == '.rs'
        before = sha(path.read_bytes()) if path.exists() else None
        assert before == item['before_sha256'], (item['path'], before)
        assert sha(item['content'].encode()) == item['after_sha256']
    for item in data['files']:
        (SOURCE / item['path']).write_text(item['content'])
    run('index_overlay', ['git', 'add', '--'] + [item['path'] for item in data['files']], SOURCE)
    run('toolchain', ['rustc', '--version', '--verbose'], SOURCE / 'codex-rs')
    assert 'rustc 1.96.' in (EVIDENCE / 'toolchain.stdout.log').read_text()
    run('pretest_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    for item in data['files']:
        assert sha((SOURCE / item['path']).read_bytes()) == item['after_sha256'], 'pretest source drift'
    inventory('before_test')
    run('test', ['just', 'test', '-p', 'codex-hepta-neuron', '--offline', '--test-threads', '2'], SOURCE / 'codex-rs')
    inventory('after_test')
    run('fix', ['just', 'fix', '-p', 'codex-hepta-neuron', '--offline'], SOURCE / 'codex-rs')
    inventory('after_fix')
    run('fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    inventory('after_fmt')
    receipt['complete'] = True
except BaseException as error:
    receipt['failure'] = repr(error)
    try:
        inventory('after_failure')
    except BaseException as secondary:
        receipt['inventory_failure'] = repr(secondary)
    raise
finally:
    save()
    for item in receipt.get('rust_source_pins', []):
        path = SOURCE / item['path']
        if path.is_file():
            saved = EVIDENCE / 'source' / item['path']
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(path.read_bytes())
    try:
        package()
    except BaseException as error:
        print(json.dumps({'export_failure': repr(error)}), flush=True)
