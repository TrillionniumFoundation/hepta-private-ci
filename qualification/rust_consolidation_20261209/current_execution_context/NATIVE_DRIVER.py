import gzip
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import time

ROOT = pathlib.Path('/Users/qianqi/hepta-planner-context-native-60d150e3-v3')
REPO = pathlib.Path('/Users/qianqi/hepta-rust-audit-20261209-60d150e3')
WORK = ROOT / 'worktree'
LOGS = ROOT / 'evidence'
TARGET = ROOT / 'target'
TMP = pathlib.Path('/private/tmp/hpcgn360d150e3')
BASE = '984dddb6159565bbe5268d273375211973ee6c94'
SOURCE = 'b4c0546984fd6b7edd9ab9e7de074d5ff4d69624'
EXPECTED_TREE = '88117df9e05c1edb44061fcd87e152adfcff046c'
KEY = 'hepta-60d150e3-planner-current-context-green-mac-v3'
ENV = dict(os.environ,
    PATH='/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin',
    RUSTUP_TOOLCHAIN='1.96.0', CARGO_TARGET_DIR=str(TARGET),
    CARGO_BUILD_JOBS='2', CARGO_PROFILE_DEV_DEBUG='0',
    CARGO_PROFILE_TEST_DEBUG='0', CARGO_INCREMENTAL='0', TMPDIR=str(TMP), GIT_NO_LAZY_FETCH='1')
ROOT.mkdir(exist_ok=False)
LOGS.mkdir()
TMP.mkdir(mode=0o700, exist_ok=False)
RUNS = []

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save_json(name, value):
    (LOGS / name).write_text(json.dumps(value, indent=2) + '\n')

def run(label, args, cwd=WORK, stdin=None):
    args = [str(a) for a in args]
    if args[0] == 'git':
        args[1:1] = ['-c', 'protocol.allow=never']
    start = time.monotonic()
    with (LOGS / (label + '.stdout')).open('wb') as out, (LOGS / (label + '.stderr')).open('wb') as err:
        p = subprocess.run(args, cwd=cwd, env=ENV, stdin=stdin, stdout=out, stderr=err)
    row = dict(label=label, command=args, cwd=str(cwd), returncode=p.returncode,
        elapsed_seconds=time.monotonic() - start,
        stdout_sha256=sha((LOGS / (label + '.stdout')).read_bytes()),
        stderr_sha256=sha((LOGS / (label + '.stderr')).read_bytes()))
    RUNS.append(row)
    save_json('RUN_RESULT.json', RUNS)
    print(json.dumps(row), flush=True)
    if p.returncode != 0:
        raise RuntimeError('{} returned {}; original streams retained'.format(label, p.returncode))
    return (LOGS / (label + '.stdout')).read_bytes()

def git(*args):
    return subprocess.check_output(['git', '-c', 'protocol.allow=never', *args], cwd=WORK, env=ENV)

def archive_evidence(validation, failed):
    files = {p.relative_to(LOGS).as_posix(): p.read_bytes() for p in sorted(LOGS.rglob('*')) if p.is_file()}
    manifest = dict(files=[dict(name=n, size=len(b), sha256=sha(b)) for n, b in sorted(files.items())])
    files['MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
    payload = gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)
    (ROOT / 'complete-evidence.tar.gz').write_bytes(payload)
    receipt = dict(validation=validation, failed=failed,
        archive=dict(members=len(files), size=len(payload), sha256=sha(payload)))
    (ROOT / 'PACKAGE.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt), flush=True)

validation = None
failed = None
try:
    transfer = pathlib.Path('/Users/qianqi/hepta-planner-context-green-60d150e3/source-transfer.pack')
    raw = transfer.read_bytes()
    assert len(raw) == 1124444 and sha(raw) == '8df53b358eab10e48aa5bd99ecc4400a25fdd637283cf03657c35dbcd2f499f4'
    assert not pathlib.Path('/Users/qianqi/hepta-planner-context-green-60d150e3/worktree').exists()
    save_json('SOURCE_TRANSFER.json', dict(path=str(transfer), bytes=len(raw), sha256=sha(raw),
        source=SOURCE, tree=EXPECTED_TREE, base='93508b1a3681c97b6213fd0236f164b428e72e56',
        prior_fetch_job='1a25b57d481-e37d-236cf', prior_fetch_status='cancelled', prior_fetch_exit_code=-15,
        prior_fetch_tests_started=False, prior_fetch_terminal_publication_confirmed=True))
    prior = pathlib.Path('/Users/qianqi/hepta-planner-context-native-60d150e3-v2/evidence')
    recovered = json.loads((prior / 'RECOVERED_IMPORT.json').read_text())
    assert recovered['index_pack_returncode'] == 0 and recovered['source'] == SOURCE
    for name in ['BASE_OBJECT_RECOVERY.json', 'RECOVERED_IMPORT.json', 'OBJECT_AVAILABILITY.json',
                 'object-inventory.stdout', 'object-inventory.stderr', 'import-source-pack.stdout',
                 'import-source-pack.stderr', 'recovered-import.stdout', 'recovered-import.stderr']:
        (LOGS / ('prior-' + name)).write_bytes((prior / name).read_bytes())
    (LOGS / 'PRIOR_IMPORT_FAILURE.tar.gz').write_bytes((prior.parent / 'complete-evidence.tar.gz').read_bytes())
    run('verified-source-object', ['git', 'cat-file', '-e', SOURCE + '^{commit}'], cwd=REPO)
    run('worktree-create', ['git', 'worktree', 'add', '--detach', '--no-checkout', WORK, SOURCE], cwd=REPO)
    run('sparse-init', ['git', 'sparse-checkout', 'init', '--cone'])
    run('sparse-set', ['git', 'sparse-checkout', 'set', 'codex-rs', 'scripts', 'docs/modules'])
    run('checkout', ['git', 'checkout', '--detach', SOURCE])
    assert git('rev-parse', 'HEAD^{tree}').decode().strip() == EXPECTED_TREE
    assert not git('status', '--porcelain').strip()
    run('compiler', ['rustc', '-Vv'])
    run('fmt', ['just', 'fmt', '--base', BASE], cwd=WORK / 'codex-rs')
    run('scoped-fix', ['just', 'fix', '-p', 'codex-hepta-control-plane'], cwd=WORK / 'codex-rs')
    run('final-fmt', ['just', 'fmt', '--base', BASE], cwd=WORK / 'codex-rs')
    (LOGS / 'FORMATTING_AND_LINT.patch').write_bytes(git('diff', '--binary'))
    changed = git('diff', '--name-only').decode().splitlines()
    assert all(p.startswith('codex-rs/hepta-control-plane/') for p in changed), changed
    run('diff-check', ['git', 'diff', '--check'])
    run('stage', ['git', 'add', 'codex-rs/hepta-control-plane'])
    run('commit', ['git', '-c', 'user.name=Hepta Rust audit',
        '-c', 'user.email=hepta-rust-audit@users.noreply.github.com', 'commit', '--allow-empty',
        '-m', 'style(planner): format and lint explicit current-context execution'])
    head = git('rev-parse', 'HEAD').decode().strip()
    tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
    paths = git('diff', '--name-only', BASE, head).decode().splitlines()
    assert all(p.startswith('codex-rs/hepta-control-plane/') for p in paths), paths
    blobs = {p: git('rev-parse', head + ':' + p).decode().strip() for p in paths}
    save_json('TESTED_SOURCE.json', dict(base=BASE, candidate=SOURCE, head=head, tree=tree, blobs=blobs))
    (LOGS / 'SOURCE.patch').write_bytes(git('diff', '--binary', BASE, head))
    pack = subprocess.check_output(['git', 'pack-objects', '--stdout', '--revs'], cwd=WORK, env=ENV,
        input=(head + '\n^' + BASE + '\n').encode())
    (ROOT / 'history.pack').write_bytes(pack)
    run('full-package', ['just', 'test', '--locked', '-p', 'codex-hepta-control-plane'], cwd=WORK / 'codex-rs')
    test_log = (LOGS / 'full-package.stderr').read_text()
    summaries = re.findall(r'Summary\s*\[.*?\]\s*(.*)', test_log)
    assert summaries and '0 skipped' in summaries[-1] and 'failed' not in summaries[-1], summaries
    assert not git('status', '--porcelain').strip(), 'source changed after final validation'
    validation = dict(base=BASE, candidate=SOURCE, final_head=head, final_tree=tree, blobs=blobs,
        native_host='macOS aarch64 mac', job_key=KEY, test_summary=summaries[-1],
        source_unchanged_after_validation=True, fresh_worktree=str(WORK), independent_target=str(TARGET),
        history_pack=dict(size=len(pack), sha256=sha(pack)),
        original_red_launch=dict(job='1a25b36314a-e37d-2352a',
            request_digest='cb7e4d0aeb28eb8a6188cf38c99e1b5c37286e11c0e9e7e982fa22e358394079',
            future_original_launch_fenced=True, historical_execution_outcome='unknown',
            current_process_quiescence_verified=False, original_not_replayed=True,
            observed_red_test_results=False),
        source_transfer_sha256='8df53b358eab10e48aa5bd99ecc4400a25fdd637283cf03657c35dbcd2f499f4',
        prior_fetch_job='1a25b57d481-e37d-236cf', prior_fetch_status='cancelled before checkout and testing',
        prior_import_job='1a25b679eeb-e37d-2385c', prior_import_status='failed before checkout and testing',
        base_object_recovery_job='1a25b745233-e37d-2397c', base_objects_recovered=38,
        production_owner_adapter_qualification=False)
    save_json('VALIDATION.json', validation)
except Exception as error:
    failed = dict(error_type=type(error).__name__, message=str(error), commands_recorded=len(RUNS))
    save_json('FAILURE.json', failed)
finally:
    archive_evidence(validation, failed)
if failed:
    sys.exit(1)

