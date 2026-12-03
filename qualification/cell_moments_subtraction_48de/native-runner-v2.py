import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

ENCODED_PACKET = "__PACKET_BASE64__"
PACKET_SHA256 = "3f76695afdb5a9c393f1b9b0b552a4bbe51e76a5dbbeb1512dfcf4a2a574c59c"
SEED = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-source-v1')
SOURCE = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v1-source')
EVIDENCE = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v2-evidence')
TARGET = Path('/home/qian-qi/hepta-circuit-recovery-17dd-target')
TOOLCHAIN = Path('/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin')
assert SOURCE.is_dir() and not EVIDENCE.exists(), 'verified v1 source must exist and v2 evidence must be absent'
packet_bytes = base64.b64decode(ENCODED_PACKET)
assert hashlib.sha256(packet_bytes).hexdigest() == PACKET_SHA256
packet = json.loads(gzip.decompress(packet_bytes))
assert packet['base'] == '976a066054d7ced46319d8a3d60373b250a46859'
assert len(packet['changed_paths']) == 7
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit():
        continue
    try:
        executable = Path(os.readlink(proc / 'exe')).name
    except OSError:
        continue
    assert executable not in ('cargo', 'rustc', 'cargo-nextest', 'clippy-driver'), 'another Rust gate is active'
EVIDENCE.mkdir()
(EVIDENCE / 'input.json.gz').write_bytes(packet_bytes)
(EVIDENCE / 'baseline.patch').write_text(packet['baseline_patch'])
(EVIDENCE / 'subtraction.patch').write_text(packet['patch'])
env = {**os.environ,
       'PATH': str(TOOLCHAIN) + ':/home/qian-qi/.cargo/bin:' + os.environ.get('PATH', ''),
       'CARGO_TARGET_DIR': str(TARGET), 'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0',
       'CARGO_PROFILE_DEV_DEBUG': '0', 'RUSTUP_TOOLCHAIN': '1.96.0'}
receipt = {'schema': 'neuron-native-subtraction-qualification-v2', 'source': str(SOURCE),
           'target': str(TARGET), 'base': packet['base'], 'audited_source_commit': packet['audited_source_commit'],
           'input_sha256': PACKET_SHA256, 'source_file_count': len(packet['source_sha256']),
           'environment': {k: env[k] for k in ('PATH', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS',
                         'CARGO_INCREMENTAL', 'CARGO_PROFILE_DEV_DEBUG', 'RUSTUP_TOOLCHAIN')},
           'previous_failed_job': '1a239b088fc-e37d-22bb', 'baseline_git_scope': 'Inherited unrelated base blobs are absent; missing-ok retains those references, all Neuron source files are pinned and validated before compilation', 'whole_job_timeout_seconds': 600, 'cpu_quota_percent': 100, 'phases': [], 'complete': False}

def save():
    (EVIDENCE / 'RECEIPT.json').write_text(json.dumps(receipt, indent=2) + '\n')

def run(name, argv, cwd):
    before = time.perf_counter_ns()
    result = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (EVIDENCE / (name + '.stdout')).write_bytes(result.stdout)
    (EVIDENCE / (name + '.stderr')).write_bytes(result.stderr)
    entry = {'name': name, 'argv': argv, 'cwd': str(cwd), 'exit_code': result.returncode,
             'wall_ns': time.perf_counter_ns() - before,
             'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(),
             'stderr_sha256': hashlib.sha256(result.stderr).hexdigest()}
    receipt['phases'].append(entry)
    save()
    print(json.dumps(entry), flush=True)
    if result.returncode:
        raise RuntimeError('phase failed: ' + name)
    return result.stdout.decode(errors='replace').strip()

def inventory(name):
    entries = {}
    for path in packet['source_sha256']:
        data = (SOURCE / path).read_bytes()
        entries[path] = hashlib.sha256(data).hexdigest()
    encoded = json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()
    (EVIDENCE / (name + '.json')).write_bytes(encoded + b'\n')
    receipt[name + '_sha256'] = hashlib.sha256(encoded).hexdigest()
    save()
    return entries

def export():
    contents = {str(p.relative_to(EVIDENCE)): p.read_bytes() for p in EVIDENCE.iterdir() if p.is_file()}
    for path in packet['source_sha256']:
        p = SOURCE / path
        if p.is_file():
            contents['source/' + path] = p.read_bytes()
    manifest = {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                for name, data in contents.items()}
    contents['EXPORT_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w') as archive:
        for name, data in sorted(contents.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o600
            archive.addfile(info, io.BytesIO(data))
    data = gzip.compress(buffer.getvalue(), mtime=0)
    out = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v2-qualified.tar.gz')
    out.write_bytes(data)
    print(json.dumps({'archive': str(out), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                      'complete': receipt['complete'], 'files': len(contents)}), flush=True)

try:
    assert run('verify_original_head', ['git', 'rev-parse', 'HEAD'], SOURCE) == packet['base']
    assert not run('verify_clean_worktree', ['git', 'diff', '--name-only'], SOURCE)
    original = run('verify_baseline_patch', ['git', 'diff', '--cached', packet['base'], '--', 'codex-rs/hepta-neuron'], SOURCE)
    assert original == packet['baseline_patch'].strip(), 'staged baseline differs from exact e82 overlay'
    tree = run('baseline_write_tree', ['git', 'write-tree', '--missing-ok'], SOURCE)
    commit = run('baseline_commit_tree', ['git', '-c', 'user.name=Codex', '-c', 'user.email=codex@openai.com',
                 'commit-tree', tree, '-p', packet['base'], '-m',
                 'Pin exact e82 Neuron source overlay for isolated subtraction qualification'], SOURCE)
    run('baseline_update_ref', ['git', 'update-ref', 'HEAD', commit, packet['base']], SOURCE)
    receipt['qualification_baseline_commit'] = run('baseline_identity', ['git', 'rev-parse', 'HEAD'], SOURCE)
    run('subtraction', ['git', 'apply', '--index', str(EVIDENCE / 'subtraction.patch')], SOURCE)
    assert inventory('input_inventory') == packet['source_sha256'], 'input source mismatch'
    run('rustc_identity', [str(TOOLCHAIN / 'rustc'), '--version', '--verbose'], SOURCE)
    run('pretest_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    inventory('before_test_inventory')
    run('test', ['just', 'test', '-p', 'codex-hepta-neuron', '--offline', '--test-threads', '2'], SOURCE / 'codex-rs')
    inventory('after_test_inventory')
    run('fix', ['just', 'fix', '-p', 'codex-hepta-neuron', '--offline'], SOURCE / 'codex-rs')
    inventory('after_fix_inventory')
    run('final_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    inventory('final_inventory')
    run('diff_check', ['git', 'diff', '--check'], SOURCE)
    receipt['complete'] = True
except BaseException as error:
    receipt['error'] = repr(error)
    raise
finally:
    save()
    export()
