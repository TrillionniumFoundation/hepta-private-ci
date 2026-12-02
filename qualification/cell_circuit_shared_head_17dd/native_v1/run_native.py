"""One bounded native qualification in a new worktree; retain every phase."""
import base64
import gzip
import hashlib
import json
import io
import tarfile
import os
from pathlib import Path
import subprocess
import sys
import time

SOURCE = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-source-v1')
EVIDENCE = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-evidence-v1')
SEED = Path('/home/qian-qi/hepta-cell-preflight-17dd-source')
TARGET = '/home/qian-qi/hepta-circuit-recovery-17dd-target'
BASE = '976a066054d7ced46319d8a3d60373b250a46859'
INPUT_HEAD = '36cb03fb663e5edc8c5930c721d7fad5ba2b8e29'
INPUT_SHA = '4bb22e00bfaa30f7a1eb964518950fb8676ad7d4670320688c64545541239488'
assert not SOURCE.exists(), 'new independent source must be absent'
EVIDENCE.mkdir(parents=True, exist_ok=False)
started = time.monotonic_ns()
receipt = {'base': BASE, 'input_head': INPUT_HEAD, 'input_patch_gzip_sha256': INPUT_SHA,
           'source': str(SOURCE), 'target': TARGET, 'phases': [], 'complete': False}
env = os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:' + env['PATH'], CARGO_TARGET_DIR=TARGET,
           CARGO_BUILD_JOBS='2', CARGO_INCREMENTAL='0', CARGO_PROFILE_DEV_DEBUG='0')
receipt['explicit_environment'] = {key: env[key] for key in (
    'PATH', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_PROFILE_DEV_DEBUG')}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save():
    receipt['elapsed_nanos'] = time.monotonic_ns() - started
    (EVIDENCE / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')

def run(name, args, cwd):
    phase_start = time.monotonic_ns()
    out, err = EVIDENCE / (name + '.stdout.log'), EVIDENCE / (name + '.stderr.log')
    with out.open('wb') as stdout, err.open('wb') as stderr:
        result = subprocess.run(args, cwd=cwd, env=env, stdout=stdout, stderr=stderr)
    phase = {'name': name, 'argv': args, 'cwd': str(cwd), 'exit_code': result.returncode,
             'elapsed_nanos': time.monotonic_ns() - phase_start,
             'stdout_sha256': sha(out.read_bytes()), 'stderr_sha256': sha(err.read_bytes())}
    receipt['phases'].append(phase)
    save()
    print(json.dumps({'phase': name, 'exit_code': result.returncode,
                      'seconds': phase['elapsed_nanos'] / 1e9}), flush=True)
    if result.returncode:
        raise RuntimeError(f'{name} failed with {result.returncode}; original logs retained')

def inventory(label):
    files = subprocess.check_output(['git', 'ls-files', '--cached', '-z'], cwd=SOURCE).decode().split('\0')
    records, absent = [], []
    for relative in sorted(set(files) - {''}):
        p = SOURCE / relative
        if p.is_symlink():
            records.append({'path': relative, 'symlink': os.readlink(p)})
        elif p.is_file():
            data = p.read_bytes()
            records.append({'path': relative, 'bytes': len(data), 'sha256': sha(data)})
        else:
            absent.append(relative)
    payload = json.dumps({'scope': 'materialized git-index files; sparse omissions explicit',
                          'files': records, 'sparse_omitted': absent}, sort_keys=True,
                         separators=(',', ':')).encode() + b'\n'
    (EVIDENCE / (label + '.inventory.json')).write_bytes(payload)
    patch = subprocess.check_output(['git', 'diff', '--abbrev=9', '--binary', 'HEAD', '--', '.'], cwd=SOURCE)
    (EVIDENCE / (label + '.patch.gz')).write_bytes(gzip.compress(patch, mtime=0))
    receipt[label] = {'inventory_sha256': sha(payload), 'materialized_files': len(records),
                      'sparse_omitted_count': len(absent), 'patch_sha256': sha(patch)}
    save()

def package():
    payload = {}
    labels = sorted(p.name.removesuffix('.inventory.json') for p in EVIDENCE.glob('*.inventory.json'))
    base_label = 'before_test' if 'before_test' in labels else labels[0]
    base_raw = (EVIDENCE / (base_label + '.inventory.json')).read_bytes()
    base = json.loads(base_raw); by = {x['path']: x for x in base['files']}; deltas = {}
    for label in labels:
        raw = (EVIDENCE / (label + '.inventory.json')).read_bytes(); current = json.loads(raw)
        assert {k:v for k,v in current.items() if k != 'files'} == {k:v for k,v in base.items() if k != 'files'}
        rows = {x['path']: x for x in current['files']}
        changed = [v for p,v in sorted(rows.items()) if by.get(p) != v]
        removed = sorted(by.keys() - rows.keys()); restored = by.copy()
        for name in removed: del restored[name]
        restored.update({x['path']:x for x in changed}); rebuilt = base.copy()
        rebuilt['files'] = [restored[p] for p in sorted(restored)]
        assert json.dumps(rebuilt, sort_keys=True, separators=(',', ':')).encode() + b'\n' == raw
        deltas[label] = {'overrides': changed, 'removed_paths': removed, 'inventory_sha256': sha(raw)}
    payload['evidence/inventory_base.json.gz'] = gzip.compress(base_raw, mtime=0)
    payload['evidence/inventory_deltas.json'] = (json.dumps(deltas, indent=2) + '\n').encode()
    for p in EVIDENCE.iterdir():
        if p.is_file() and p.name != 'source_input.patch' and not p.name.endswith('.inventory.json'):
            payload['evidence/' + p.name] = p.read_bytes()
    paths = subprocess.check_output(['git', 'diff', '--name-only', 'HEAD', '--', '.'], cwd=SOURCE, text=True).splitlines()
    assert all(p.startswith(('codex-rs/hepta-neuron/', 'codex-rs/hepta-agentd/', 'codex-rs/hepta-automation/')) for p in paths), paths
    for p in paths: payload['source/' + p] = (SOURCE / p).read_bytes()
    manifest = {p: {'bytes': len(data), 'sha256': sha(data)} for p,data in sorted(payload.items())}
    payload['export_manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as t:
        for name,data in sorted(payload.items()):
            info = tarfile.TarInfo(name); info.size = len(data); info.mtime = 0; info.mode = 0o644
            t.addfile(info, io.BytesIO(data))
    blob = gzip.compress(buf.getvalue(), mtime=0)
    out = Path('/home/qian-qi/hepta-circuit-shared-head-qualified-17dd-v1.tar.gz')
    assert not out.exists()
    temp = out.with_suffix('.pending'); temp.write_bytes(blob); temp.replace(out)
    print(json.dumps({'archive': str(out), 'bytes': len(blob), 'sha256': sha(blob), 'complete': receipt['complete']}), flush=True)

try:
    import fcntl
    process_lines = subprocess.check_output(['ps', '-eo', 'pid,comm,args'], text=True).splitlines()
    active = [line for line in process_lines[1:] if len(line.split()) > 1 and line.split()[1] in ('cargo', 'rustc', 'clippy-driver')]
    receipt['rust_processes_before'] = active
    assert not active, 'shared target must not overlap another Rust owner'
    with open(Path(TARGET) / 'debug/.cargo-lock', 'r+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        receipt['target_lock_acquired_before'] = True
        fcntl.flock(lock, fcntl.LOCK_UN)
    save()
    blob = b''.join(base64.b64decode(chunk) for chunk in sys.argv[1:])
    assert sha(blob) == INPUT_SHA
    patch = gzip.decompress(blob)
    (EVIDENCE / 'source_input.patch.gz').write_bytes(blob)
    (EVIDENCE / 'source_input.patch').write_bytes(patch)
    run('prepare_worktree', ['git', 'worktree', 'add', '--no-checkout', '--detach', str(SOURCE), BASE], SEED)
    run('prepare_sparse', ['git', 'sparse-checkout', 'set', '--cone', 'codex-rs', 'scripts', 'patches', 'bazel', 'docs/modules'], SOURCE)
    run('prepare_checkout', ['git', 'checkout', BASE], SOURCE)
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SOURCE).decode().strip() == BASE
    run('apply_overlay', ['git', 'apply', '--index', str(EVIDENCE / 'source_input.patch')], SOURCE)
    inventory('input_before_format')
    run('pretest_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    inventory('before_test')
    run('automation_test', ['just', 'test', '-p', 'codex-hepta-automation', '--offline', '--test-threads', '2'], SOURCE / 'codex-rs')
    inventory('after_automation_test')
    run('agentd_test', ['just', 'test', '-p', 'codex-hepta-agentd', '--offline', '-E', 'test(~cell_circuit_runtime_tests) | test(~real_shared_owner) | test(~real_shared_indeterminate) | test(~previously_used_batch)', '--test-threads', '2'], SOURCE / 'codex-rs')
    inventory('after_test')
    run('automation_fix', ['just', 'fix', '-p', 'codex-hepta-automation', '--offline'], SOURCE / 'codex-rs')
    run('agentd_fix', ['just', 'fix', '-p', 'codex-hepta-agentd', '--offline'], SOURCE / 'codex-rs')
    inventory('after_fix')
    run('fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    inventory('after_fmt')
    receipt['complete'] = True
    save()
    package()
except BaseException as error:
    receipt['failure'] = repr(error)
    if (SOURCE / '.git').exists():
        try:
            inventory('after_failure')
        except BaseException as secondary:
            receipt['inventory_failure'] = repr(secondary)
    save()
    try:
        package()
    except BaseException as secondary:
        print(json.dumps({'export_failure': repr(secondary)}), flush=True)
    raise
