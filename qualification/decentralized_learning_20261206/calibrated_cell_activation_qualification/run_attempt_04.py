import os, sys, json, pathlib, subprocess, time, fcntl, hashlib, resource, stat

root = pathlib.Path('/home/qian-qi/hepta-cell-activation-dcd208d0bfcd')
source = root / 'source'
out = root / 'attempt_04'
out.mkdir()
projection = '415b8f42cbc1f35e2ae942e3cae91d1db35653e2'
receipt = {
    'source_baseline_commit': '9c0dd24a40723fb1b4529530eb35d4c2bf11928f',
    'local_projection_commit': projection,
    'status': 'starting',
    'purpose': 'restore only two unrelated automatic fixes, retain exact adapter, and execute eight native tests',
    'prior_attempt': 'attempt_03',
    'prior_result': 'just fix and fmt succeeded; source scope guard stopped before tests',
    'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
}

def save():
    (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha(path):
    return sha_bytes(path.read_bytes())

def blob_bytes(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def blob(path):
    data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
    return blob_bytes(data)

start = time.monotonic()
save()
try:
    if sha(root / 'attempt_03/receipt.json') != '8c866981522a6612d60118845dea462596270d54ec578c7a98ce1b7fb255fb66':
        raise RuntimeError('prior receipt changed')
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip() != projection:
        raise RuntimeError('local projection commit changed')
    expected = {
        'codex-rs/hepta-agentd/src/calibrated_cell_activation.rs': '5cae6b9e4d9f59471d5a01f0ccfe814c2e42d208b30fe675b89640b35a4f0a7c',
        'codex-rs/hepta-agentd/src/calibrated_cell_activation_tests.rs': 'ceb9c6b10430d333e4b6642ac1dc0872724271472b498457703fe69114816279',
        'codex-rs/hepta-agentd/src/calibrated_cell_activation_learning_tests.rs': '70fcf5fcff1201385184d6565d76efbb2068292d56f9c1213489401c98acb330',
        'codex-rs/hepta-agentd/src/lib.rs': '8ed2b29e23370ec6a4c28a8f85fc6a698b0eadc70b99f9c07933880ceeb41fd1',
    }
    for path, digest in expected.items():
        if sha(source / path) != digest:
            raise RuntimeError('adapter source changed: ' + path)
    manifest = json.loads((root / 'attempt_02/SOURCE_PROJECTION.json').read_text())
    baseline = {row['path']: row for row in manifest['entries']}
    reverted = [
        'codex-rs/hepta-agentd/src/cell_split_owner_tests.rs',
        'codex-rs/hepta-agentd/src/cognitive_context.rs',
    ]
    changed = [path for path, row in baseline.items() if blob(source / path) != row['git_blob_sha1']]
    if set(changed) != set(reverted) | {'codex-rs/hepta-agentd/src/lib.rs'}:
        raise RuntimeError('unexpected source changes before restoring automatic fixes')
    patch = subprocess.check_output(['git', 'diff', '--', *reverted], cwd=source)
    if sha_bytes(patch) != '6d8e702766f65734c7eb767355a20a235fdda5a5590b84f2c3aab373421b43e0':
        raise RuntimeError('unrelated automatic fix diff changed')
    (out / 'UNRELATED_FIX_BEFORE_RESTORE.patch').write_bytes(patch)
    cache = pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
    fd = os.open(cache.parent / 'runner.lock', os.O_RDONLY | os.O_NOFOLLOW)
    metadata = os.fstat(fd)
    if (metadata.st_dev, metadata.st_ino) != (2050, 55876396) or not stat.S_ISREG(metadata.st_mode):
        raise RuntimeError('original runner lock changed')
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('blocked: original runner lock is busy; no source mutation')
    receipt['lock_identity'] = [metadata.st_dev, metadata.st_ino]
    receipt['restored_files'] = []
    for path in reverted:
        before = (source / path).read_bytes()
        data = subprocess.check_output(['git', 'show', projection + ':' + path], cwd=source)
        if blob_bytes(data) != baseline[path]['git_blob_sha1']:
            raise RuntimeError('projection differs from upstream baseline: ' + path)
        saved = out / 'reverted' / pathlib.Path(path).name
        saved.parent.mkdir(exist_ok=True)
        saved.write_bytes(before)
        (source / path).write_bytes(data)
        if sha(source / path) != sha_bytes(data):
            raise RuntimeError('restored source differs: ' + path)
        receipt['restored_files'].append({'path': path, 'automatic_fix_sha256': sha_bytes(before), 'restored_sha256': sha_bytes(data), 'restored_git_blob': blob_bytes(data)})
    env = os.environ.copy()
    env.update({
        'PATH': '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env['PATH'],
        'RUSTUP_TOOLCHAIN': '1.96.0', 'CARGO_TARGET_DIR': str(cache),
        'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0', 'CARGO_PROFILE_DEV_DEBUG': '0',
        'RUSTFLAGS': '', 'CARGO_ENCODED_RUSTFLAGS': '',
    })
    receipt['rustc'] = subprocess.check_output(['rustc', '--version'], env=env, text=True).strip()
    commands = [
        ['just', 'fmt'],
        ['just', 'test', '--locked', '--offline', '-p', 'codex-hepta-agentd', '--lib', '-E', 'test(calibrated_cell_)', '--test-threads', '2', '--retries', '0'],
    ]
    receipt['commands'] = commands
    receipt['steps'] = []
    receipt['fix_repeated'] = False
    save()
    for index, command in enumerate(commands):
        if index == 1:
            remaining = [path for path, row in baseline.items() if blob(source / path) != row['git_blob_sha1']]
            if set(remaining) != {'codex-rs/hepta-agentd/src/lib.rs'}:
                raise RuntimeError('unrelated baseline changed before tests')
            before = {path: sha(source / path) for path in sorted(expected)}
            if before != dict(sorted(expected.items())):
                raise RuntimeError('format changed previously frozen adapter source')
            receipt['test_source_sha256'] = before
            receipt['unrelated_baseline_changes_before_tests'] = []
            save()
        t = time.monotonic()
        r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (out / f'step{index}.stdout.log').open('wb') as stdout, (out / f'step{index}.stderr.log').open('wb') as stderr:
            result = subprocess.run(command, cwd=source / 'codex-rs', env=env, stdout=stdout, stderr=stderr, check=False)
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['steps'].append({'command': command, 'exit_code': result.returncode, 'wall_seconds': time.monotonic() - t, 'user_seconds': r1.ru_utime - r0.ru_utime, 'system_seconds': r1.ru_stime - r0.ru_stime})
        save()
        if result.returncode:
            raise RuntimeError('command failed: ' + str(index))
    receipt['test_source_unchanged'] = before == {path: sha(source / path) for path in sorted(expected)}
    if not receipt['test_source_unchanged']:
        raise RuntimeError('adapter source changed during tests')
    remaining = [path for path, row in baseline.items() if blob(source / path) != row['git_blob_sha1']]
    if set(remaining) != {'codex-rs/hepta-agentd/src/lib.rs'}:
        raise RuntimeError('unrelated baseline changed during tests')
    receipt['unrelated_baseline_changes_after_tests'] = []
    receipt['status'] = 'complete'
    receipt['exit_code'] = 0
except Exception as error:
    receipt['status'] = 'blocked' if str(error).startswith('blocked:') else 'failed'
    receipt['error'] = str(error)
    receipt['exit_code'] = 1
finally:
    receipt['outer_wall_seconds'] = time.monotonic() - start
    receipt['logs'] = {path.name: {'bytes': path.stat().st_size, 'sha256': sha(path)} for path in out.glob('*.log')}
    save()
    print(json.dumps(receipt), flush=True)
sys.exit(receipt['exit_code'])
