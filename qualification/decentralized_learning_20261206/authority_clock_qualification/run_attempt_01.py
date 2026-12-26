import os, sys, json, pathlib, subprocess, time, fcntl, hashlib, resource, stat, difflib

root = pathlib.Path('/home/qian-qi/hepta-authority-clock-dcd208d0bfcd')
stage = root / 'staging'
source = pathlib.Path('/home/qian-qi/hepta-authority-frontier-dcd208d0bfcd/source')
out = root / 'attempt_01'
out.mkdir(mode=0o700)
base_commit = '9c0dd24a40723fb1b4529530eb35d4c2bf11928f'
projection_commit = '81ef576e81f1287cf8bb6dc7599f2b53f3e6ba5c'
prefix = 'codex-rs/hepta-contracts/src/'
prior = {
    prefix + 'lib.rs': '43851dc0bed38a83316ef47cc63c536d0d000738cc593e196df7a3a619a028d9',
    prefix + 'authority_frontier_file.rs': '952f5442f2b3ec7240802420828908b508d74b3a0992d7b2d9794ff5b19a29d0',
    prefix + 'authority_frontier_file_tests.rs': 'e81e03e60a62e8ffe2cfc8ad01aa22f606b712856597bf47ea17d710a3bfbee5',
}
candidate = {
    prefix + 'authority_clock_host.rs': '61c74f7e011dcc2211dd08a6dfca1f498ee943781f0f48b1efb4b30242d9c7bf',
    prefix + 'authority_clock_host_tests.rs': '46f78a9948ab81d1881a0a7e02a09b8e236493397cdb0c0fe48506b7d5bf7075',
    prefix + 'lib.rs': '5ada70ec134642c8d70ef62d5f36af1257e27aee83088f7c12e32afaf412b68d',
}
receipt = {
    'schema': 'hepta.host-clock.native-qualification.v1',
    'source_baseline_commit': base_commit,
    'source_projection_commit': projection_commit,
    'source_projection_is_upstream': False,
    'source': str(source),
    'prior_frontier_sha256': prior,
    'frozen_clock_sha256': candidate,
    'state': 'starting', 'tests_started': False,
    'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    'scope': 'nine clock tests; retained frontier overlay; no re-execution of 185 prior tests',
    'capacity_scope': 'FileFrontier 16 MiB and full-history checks; no reset, truncation, checkpoint or high-rate duration claim',
    'steps': [],
}

def save():
    with (out / 'receipt.json').open('w') as handle:
        json.dump(receipt, handle, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def blob(path):
    data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def git_status():
    return subprocess.check_output(['git', 'status', '--porcelain=v1', '-z', '--untracked-files=all'], cwd=source, text=True)

def current_sources():
    return {path: sha(source / path) for path in sorted(set(prior) | set(candidate)) if (source / path).is_file()}

def require_frontier():
    for path, digest in prior.items():
        if path != prefix + 'lib.rs' and sha(source / path) != digest:
            raise RuntimeError('qualified frontier changed: ' + path)

def require_scope():
    permitted = set(prior) | set(candidate)
    status = git_status()
    unexpected = [entry[3:] for entry in status.split('\0') if entry and entry[3:] not in permitted]
    changed = [row['path'] for row in baseline['entries'] if row['path'] != prefix + 'lib.rs' and blob(source / row['path']) != row['git_blob_sha1']]
    if unexpected or changed:
        receipt['unexpected_source_paths'] = sorted(set(unexpected + changed))
        raise RuntimeError('source changed outside the frozen clock/frontier overlay')

def save_sources(label):
    directory = out / label
    directory.mkdir(exist_ok=True)
    for path in sorted(set(prior) | set(candidate)):
        if (source / path).is_file():
            (directory / pathlib.Path(path).name).write_bytes((source / path).read_bytes())

lock_fd = None
locked = False
started = time.monotonic()
save()
try:
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip() != projection_commit:
        raise RuntimeError('original source projection changed')
    for path, digest in prior.items():
        if sha(source / path) != digest:
            raise RuntimeError('frontier handoff differs: ' + path)
    for path, digest in candidate.items():
        if sha(stage / pathlib.Path(path).name) != digest:
            raise RuntimeError('frozen staging differs: ' + path)
        if path != prefix + 'lib.rs' and (source / path).exists():
            raise RuntimeError('new clock path already exists: ' + path)
    manifest_path = pathlib.Path('/home/qian-qi/hepta-cell-activation-dcd208d0bfcd/attempt_02/SOURCE_PROJECTION.json')
    if sha(manifest_path) != '4c1be9a1aa9965ee9e32406705eeab09bd753aad076440f626b0234b427041f5':
        raise RuntimeError('baseline manifest changed')
    baseline = json.loads(manifest_path.read_text())
    require_scope()
    cache = pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
    lock_fd = os.open(cache.parent / 'runner.lock', os.O_RDONLY | os.O_NOFOLLOW)
    lock_meta = os.fstat(lock_fd)
    if (lock_meta.st_dev, lock_meta.st_ino) != (2050, 55876396) or not stat.S_ISREG(lock_meta.st_mode):
        raise RuntimeError('original runner lock identity changed')
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked = True
    except BlockingIOError:
        raise RuntimeError('blocked: original runner lock busy; no source mutation')
    receipt['lock_identity'] = [lock_meta.st_dev, lock_meta.st_ino]
    for path, digest in prior.items():
        if sha(source / path) != digest:
            raise RuntimeError('frontier source changed before install')
    for path in candidate:
        (source / path).write_bytes((stage / pathlib.Path(path).name).read_bytes())
    require_frontier()
    require_scope()
    receipt['installed_source_sha256'] = current_sources()
    save_sources('tested-source')
    env = os.environ.copy()
    env.update({
        'PATH': '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env['PATH'],
        'RUSTUP_TOOLCHAIN': '1.96.0', 'CARGO_TARGET_DIR': str(cache),
        'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0', 'CARGO_PROFILE_DEV_DEBUG': '0',
        'RUSTFLAGS': '', 'CARGO_ENCODED_RUSTFLAGS': '', 'GIT_OPTIONAL_LOCKS': '0',
    })
    receipt['rustc'] = subprocess.check_output(['rustc', '--version'], env=env, text=True).strip()
    commands = [
        ('clock-tests', ['just', 'test', '--locked', '--offline', '-p', 'codex-hepta-contracts', '--lib', '-E', 'test(authority_clock_host::tests::)', '--test-threads', '2', '--retries', '0']),
        ('fix', ['just', 'fix', '--locked', '--offline', '-p', 'codex-hepta-contracts']),
        ('fmt', ['just', 'fmt', '--base', 'HEAD']),
    ]
    receipt['commands'] = commands
    receipt['state'] = 'running'
    save()
    for phase, command in commands:
        if phase == 'clock-tests':
            receipt['tests_started'] = True
            receipt['test_source_sha256'] = current_sources()
            save()
        t = time.monotonic()
        u0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (out / (phase + '.stdout.log')).open('wb') as stdout, (out / (phase + '.stderr.log')).open('wb') as stderr:
            process = subprocess.run(command, cwd=source / 'codex-rs', env=env, stdout=stdout, stderr=stderr, check=False)
            for handle in [stdout, stderr]:
                handle.flush()
                os.fsync(handle.fileno())
        u1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['steps'].append({'phase': phase, 'command': command, 'exit_code': process.returncode, 'wall_seconds': time.monotonic() - t, 'user_seconds': u1.ru_utime - u0.ru_utime, 'system_seconds': u1.ru_stime - u0.ru_stime, 'source_after': current_sources(), 'git_status': git_status()})
        save_sources(phase + '-source')
        save()
        if process.returncode:
            raise RuntimeError(phase + ' failed')
        require_frontier()
        require_scope()
        if phase == 'clock-tests':
            receipt['test_source_unchanged'] = current_sources() == receipt['test_source_sha256']
            if not receipt['test_source_unchanged']:
                raise RuntimeError('source changed during clock tests')
            if '9 tests run: 9 passed' not in (out / 'clock-tests.stderr.log').read_text():
                raise RuntimeError('expected exactly nine passing clock tests')
    final_hashes = current_sources()
    receipt['final_source_sha256'] = final_hashes
    receipt['post_test_source_changed'] = final_hashes != receipt['test_source_sha256']
    receipt['tests_repeated_after_fix_fmt'] = False
    for path in candidate:
        name = pathlib.Path(path).name
        before = (out / 'tested-source' / name).read_text().splitlines(keepends=True)
        after = (source / path).read_text().splitlines(keepends=True)
        (out / (name + '.post-test.diff')).write_text(''.join(difflib.unified_diff(before, after, fromfile='tested/' + name, tofile='final/' + name)))
    save_sources('final-source')
    receipt['unexpected_source_paths'] = []
    receipt['state'] = 'complete'
    receipt['exit_code'] = 0
except Exception as error:
    receipt['state'] = 'blocked' if str(error).startswith('blocked:') else 'failed'
    receipt['error'] = str(error)
    receipt['exit_code'] = 1
finally:
    receipt['outer_wall_seconds'] = time.monotonic() - started
    receipt['logs'] = {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in out.glob('*.log')}
    try:
        receipt['final_git_status'] = git_status()
        (out / 'tracked.diff').write_bytes(subprocess.check_output(['git', 'diff', '--binary', 'HEAD'], cwd=source))
    except Exception as error:
        receipt['status_capture_error'] = str(error)
    save()
    if locked:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
    if lock_fd is not None:
        os.close(lock_fd)
    print(json.dumps(receipt), flush=True)
sys.exit(receipt['exit_code'])
