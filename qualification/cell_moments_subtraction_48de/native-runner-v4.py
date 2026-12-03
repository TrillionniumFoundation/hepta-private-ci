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
PACKET_SHA256 = "d889112bd7d5a2db2341d34340b12de5a31751d2ce04279afa6c67cefcf53e20"
SEED = Path('/home/qian-qi/hepta-circuit-shared-head-17dd-source-v1')
SOURCE = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v1-source')
EVIDENCE = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v4-evidence')
TARGET = Path('/home/qian-qi/hepta-circuit-recovery-17dd-target')
TOOLCHAIN = Path('/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin')
assert SOURCE.is_dir() and not EVIDENCE.exists(), 'verified v1 source must exist and v4 evidence must be absent'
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
(EVIDENCE / 'full_candidate.patch').write_text(packet['candidate_patch'])
env = {**os.environ,
       'PATH': str(TOOLCHAIN) + ':/home/qian-qi/.cargo/bin:' + os.environ.get('PATH', ''),
       'CARGO_TARGET_DIR': str(TARGET), 'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0',
       'CARGO_PROFILE_DEV_DEBUG': '0', 'RUSTUP_TOOLCHAIN': '1.96.0'}
receipt = {'schema': 'neuron-native-subtraction-qualification-v4', 'source': str(SOURCE),
           'target': str(TARGET), 'base': packet['base'], 'audited_source_commit': packet['audited_source_commit'],
           'input_sha256': PACKET_SHA256, 'source_file_count': len(packet['source_sha256']),
           'environment': {k: env[k] for k in ('PATH', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS',
                         'CARGO_INCREMENTAL', 'CARGO_PROFILE_DEV_DEBUG', 'RUSTUP_TOOLCHAIN')},
           'previous_failed_jobs': ['1a239b088fc-e37d-22bb', '1a239b2e073-e37d-22ca', '1a239bbd55e-e37d-231d'], 'baseline_git_scope': 'Inherited unrelated base blobs are absent; missing-ok retains those references, all Neuron source files are pinned and validated before compilation', 'whole_job_timeout_seconds': 600, 'cpu_quota_percent': 100, 'phases': [], 'complete': False}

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
    out = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v4-qualified.tar.gz')
    out.write_bytes(data)
    print(json.dumps({'archive': str(out), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                      'complete': receipt['complete'], 'files': len(contents)}), flush=True)

try:
    assert run('verify_original_head', ['git', 'rev-parse', 'HEAD'], SOURCE) == packet['previous_expected_head']
    def verify_manifest(name, expected, index_expected=None):
        if index_expected is None:
            index_expected = expected
        tracked_text = run(name + '_index', ['git', 'ls-files', '--stage', '--', 'codex-rs/hepta-neuron'], SOURCE)
        actual_index = {}
        for line in tracked_text.splitlines():
            metadata, path = line.split('\t', 1)
            mode, oid, stage = metadata.split()
            assert stage == '0', 'nonzero index stage: ' + path
            actual_index[path] = {'mode': mode, 'git_blob': oid}
        assert set(actual_index) == set(expected), 'tracked path set differs from pinned source'
        actual_files = {str(path.relative_to(SOURCE)) for path in (SOURCE / 'codex-rs/hepta-neuron').rglob('*') if path.is_file()}
        assert actual_files == set(expected), 'worktree path set differs from pinned source'
        actual_manifest = {}
        for path, pinned in expected.items():
            assert actual_index[path] == {key: index_expected[path][key] for key in ('mode', 'git_blob')}, path
            file = SOURCE / path
            assert not file.is_symlink(), 'source symlink: ' + path
            data = file.read_bytes()
            value = {'mode': '100755' if file.stat().st_mode & 0o111 else '100644',
                     'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest(),
                     'sha256': hashlib.sha256(data).hexdigest()}
            assert value == pinned, 'source bytes or mode differ: ' + path
            actual_manifest[path] = value
        (EVIDENCE / (name + '.json')).write_text(json.dumps(actual_manifest, sort_keys=True, indent=2) + '\n')
        receipt[name + '_files'] = len(actual_manifest)
        save()
    verify_manifest('previous_source_identity', packet['previous_source_manifest'], packet['previous_index_manifest'])
    receipt['qualification_baseline_commit'] = packet['previous_expected_head']
    run('explicit_test_macro_imports', ['git', 'apply', str(EVIDENCE / 'subtraction.patch')], SOURCE)
    run('stage_exact_candidate_paths', ['git', 'add', '--', *packet['changed_paths']], SOURCE)
    verify_manifest('input_source_identity', packet['source_manifest'])
    candidate_paths = run('candidate_changed_paths', ['git', 'diff', '--cached', '--name-only', 'HEAD', '--', 'codex-rs/hepta-neuron'], SOURCE).splitlines()
    assert candidate_paths == packet['changed_paths'], 'candidate changed path set differs'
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
