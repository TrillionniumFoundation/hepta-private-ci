import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import resource
import stat
import subprocess
import sys
import time

ROOT = pathlib.Path('/home/qian-qi/hepta-final-answer-dcd208d0bfcd')
SOURCE = ROOT / 'source'
ATTEMPT = ROOT / 'test-attempt-01'
LOCK = pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/runner.lock')
CACHE = '/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1'
EXPECTED = {'codex-rs/hepta-infer-worker-host/src/native_app_server.rs': 'b5356425c456c682af07fb2a5b98306a2828f4a65063da2bd000f10c15fdcc99', 'codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs': '8bf2f28b600d5e7e2d5eb36f7e4e3e9fdc5a10e71cab2e496e2240a214340b92', 'codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs': '66d46d52b2538198da00d74ba16e7c399215356ba8e69b0cbde3774225dcd410', 'codex-rs/hepta-infer-worker-host/src/native_turn_capture_tests.rs': '625ebc7c3362b83134c2ab126e8f25de771751661cd32952999a6a4618a7cb47', 'codex-rs/hepta-infer-worker-host/src/native_final_answer.rs': '8fa233f3a55f959113f366ff2f909c4c38f14b836948a596f848a036c79eaf72', 'codex-rs/hepta-infer-worker-host/src/native_final_answer_tests.rs': '5e1e42da9c867208a6163dbde2df0c26d1df0bbb6164235bccd299ed20928af3', 'codex-rs/hepta-infer-worker-host/tests/native_final_answer_capture.rs': 'ce3f7e10c38e290a8316cc7c05714bf71ca690cd29bdbc87bc8861d5cac30c1e'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def sources():
    return {name: sha(SOURCE / name) for name in EXPECTED}

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def save(name, value):
    path = ATTEMPT / name
    with path.open('w') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())

def git_status():
    return subprocess.check_output(['git', 'status', '--porcelain=v1', '-z'], cwd=SOURCE).decode()

def unexpected_paths(status_text):
    return [entry[3:] for entry in status_text.split('\0') if entry and entry[3:] not in EXPECTED]

ATTEMPT.mkdir(mode=0o700)
before = sources()
if before != EXPECTED:
    save('receipt.json', {'state': 'blocked', 'reason': 'frozen source mismatch', 'actual': before, 'expected': EXPECTED, 'tests_started': False})
    raise SystemExit(2)
initial_status = git_status()
if unexpected_paths(initial_status):
    save('receipt.json', {'state': 'blocked', 'reason': 'unexpected initial source change', 'git_status': initial_status, 'tests_started': False})
    raise SystemExit(2)

lock_fd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW)
identity = os.fstat(lock_fd)
if not stat.S_ISREG(identity.st_mode) or (identity.st_dev, identity.st_ino) != (2050, 55876396):
    save('receipt.json', {'state': 'blocked', 'reason': 'runner lock identity mismatch', 'tests_started': False})
    raise SystemExit(2)
try:
    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    save('receipt.json', {'state': 'blocked', 'reason': 'original runner lock busy', 'tests_started': False})
    raise SystemExit(75)

env = os.environ.copy()
env.update({
    'PATH': '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env.get('PATH', ''),
    'RUSTUP_TOOLCHAIN': '1.96.0',
    'CARGO_TARGET_DIR': CACHE,
    'CARGO_BUILD_JOBS': '2',
    'CARGO_INCREMENTAL': '0',
    'CARGO_PROFILE_DEV_DEBUG': '0',
    'RUSTFLAGS': '',
    'CARGO_ENCODED_RUSTFLAGS': '',
    'GIT_OPTIONAL_LOCKS': '0',
    'HEPTA_COGNITIVE_TEST_CODEX_EXE': CACHE + '/debug/codex',
})
assert sha(pathlib.Path(CACHE) / 'debug/codex') == 'd9d167943ecbe9efad7c5e412212713b932b6d6abcaf120d0a93df9c58fb342d'
receipt = {
    'schema': 'hepta.native.final-answer-validation.v1',
    'source_baseline_commit': '22e1d3ddd5817519451fcd27f14a05970a0958dd',
    'source_projection_commit': '58c1ca25fc5b0ac92787a37e740943ad791c6a09',
    'source_projection_commit_is_upstream': False,
    'source': str(SOURCE),
    'source_before': before,
    'lock_identity': [identity.st_dev, identity.st_ino],
    'started_utc': utc(),
    'stages': [],
    'codex_executable_sha256': 'd9d167943ecbe9efad7c5e412212713b932b6d6abcaf120d0a93df9c58fb342d',
    'tests_started': False,
    'tests_not_rerun_after_fix_or_fmt': True,
}
save('started.json', receipt)
print(json.dumps({'state': 'running', 'lock_identity': receipt['lock_identity'], 'source': str(SOURCE)}), flush=True)

commands = [('fmt-before', ['just', 'fmt', '--base', 'HEAD']), ('worker-tests', ['just', 'test', '--locked', '--offline', '-p', 'codex-hepta-infer-worker-host', '--lib', '--test', 'native_final_answer_capture', '-E', 'test(final_answer_) or test(native_driver_captures_live_final_items) or test(native_app_server::tests::capture_tests)', '--test-threads', '2', '--retries', '0']), ('fix', ['just', 'fix', '-p', 'codex-hepta-infer-worker-host', '--locked', '--offline', '--lib', '--test', 'native_final_answer_capture']), ('fmt-after', ['just', 'fmt', '--base', 'HEAD'])]
exit_code = 0
try:
    for phase, command in commands:
        print(json.dumps({'phase': phase, 'command': command, 'state': 'started'}), flush=True)
        if phase == 'worker-tests':
            receipt['tests_started'] = True
            save('tested-source.json', {name: (SOURCE / name).read_text() for name in EXPECTED})
        started = time.monotonic()
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (ATTEMPT / (phase + '.stdout.log')).open('wb') as stdout, (ATTEMPT / (phase + '.stderr.log')).open('wb') as stderr:
            process = subprocess.run(command, cwd=SOURCE / 'codex-rs', env=env, stdout=stdout, stderr=stderr)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        status_text = git_status()
        stage = {
            'phase': phase, 'command': command, 'exit_code': process.returncode,
            'wall_seconds': time.monotonic() - started,
            'child_user_seconds': usage_after.ru_utime - usage_before.ru_utime,
            'child_system_seconds': usage_after.ru_stime - usage_before.ru_stime,
            'source_after': sources(), 'git_status': status_text,
            'unexpected_source_paths': unexpected_paths(status_text),
            'logs': {name: {'bytes': (ATTEMPT / name).stat().st_size, 'sha256': sha(ATTEMPT / name)} for name in (phase + '.stdout.log', phase + '.stderr.log')},
        }
        receipt['stages'].append(stage)
        save(phase + '.receipt.json', stage)
        print(json.dumps(stage), flush=True)
        if process.returncode != 0:
            exit_code = process.returncode
            receipt['reason'] = phase + ' failed'
            break
        if stage['unexpected_source_paths']:
            exit_code = 2
            receipt['reason'] = phase + ' changed files outside the seven-file scope; preserved for review'
            break
    receipt.update({'state': 'completed' if exit_code == 0 else 'blocked', 'exit_code': exit_code, 'finished_utc': utc(), 'source_after': sources(), 'git_status': git_status()})
    (ATTEMPT / 'final-tracked.diff').write_bytes(subprocess.check_output(['git', 'diff', '--binary', 'HEAD'], cwd=SOURCE))
    save('receipt.json', receipt)
    print(json.dumps(receipt), flush=True)
finally:
    fcntl.flock(lock_fd, fcntl.LOCK_UN)
    os.close(lock_fd)
raise SystemExit(exit_code)
