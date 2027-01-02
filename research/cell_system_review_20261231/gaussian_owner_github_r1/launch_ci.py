"""One aggregate cgroup-bounded CI gate, with original unit result retained."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import time
import source_guard as guard

def bind_command_path(environment):
    """Bind tools installed into the isolated Cargo home before systemd handoff."""
    bound = dict(environment)
    cargo_bin = (Path(bound['CARGO_HOME']) / 'bin').resolve(strict=True)
    guard.require(cargo_bin.is_dir() and bound.get('PATH'), 'installed Cargo bin and original PATH')
    original_path = bound['PATH']
    bound['PATH'] = str(cargo_bin) + os.pathsep + original_path
    tools = []
    for name in ('just', 'cargo-nextest', 'cargo', 'rustc'):
        selected = shutil.which(name, path=bound['PATH'])
        guard.require(selected is not None, 'installed executable missing: ' + name)
        path = Path(selected).resolve(strict=True)
        guard.require(os.access(path, os.X_OK), 'executable tool: ' + name)
        if name in ('just', 'cargo-nextest'):
            guard.require(path == (cargo_bin / name).resolve(strict=True),
                          'original isolated Cargo install: ' + name)
        raw = guard.read(path, 64 * 1024**2)
        tools.append({'name': name, 'selected_path': selected, 'resolved_path': str(path),
                      'bytes': len(raw), 'sha256': guard.sha(raw)})
    return bound, {'original_path': original_path, 'qualified_path': bound['PATH'], 'tools': tools}


package = Path(__file__).resolve().parent
evidence = Path(os.environ['GAUSSIAN_OWNER_EVIDENCE']).resolve(strict=True)
unit = 'hepta-gaussian-owner-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
guard.require(os.environ['GITHUB_RUN_ATTEMPT'] == '1', 'single attempt')
guard.require(os.environ['GITHUB_RUN_ID'].isdecimal(), 'numeric original GitHub run identity')
plan = guard.strict_json(guard.read(package / 'PROTOCOL.json', 1024**2))
env_names = ('HOME', 'PATH', 'RUSTUP_HOME', 'RUSTUP_TOOLCHAIN', 'CARGO_HOME', 'CARGO_TARGET_DIR',
 'CARGO_BUILD_JOBS', 'CARGO_NET_RETRY', 'CARGO_PROFILE_DEV_DEBUG', 'CARGO_PROFILE_TEST_DEBUG',
 'CARGO_INCREMENTAL', 'GAUSSIAN_OWNER_BASE', 'GAUSSIAN_OWNER_COMPILER', 'GAUSSIAN_OWNER_EVIDENCE',
 'GAUSSIAN_OWNER_RESOURCE_ROOT', 'CODEX_HIA_NATIVE_LIB_DIR', 'CODEX_HIA_TOOLCHAIN_JSON',
 'DOTSLASH_CACHE', 'TMPDIR', 'TMP', 'TEMP', 'PYTHONDONTWRITEBYTECODE',
 'GAUSSIAN_REAL_BAZEL', 'BAZEL_OUTPUT_USER_ROOT', 'BAZEL_REPO_CONTENTS_CACHE',
 'BAZEL_REPOSITORY_CACHE', 'BAZEL_DISK_CACHE', 'GIT_OPTIONAL_LOCKS', 'CARGO_HTTP_TIMEOUT',
 'EXPECTED_CONTROL_SHA', 'QUALIFICATION_KEY',
 'HEPTA_NEXTTEST_FULL_METADATA', 'NEXTEST_PROFILE', 'RUSTY_V8_ARCHIVE', 'RUSTY_V8_SRC_BINDING_PATH',
 'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_ACTIONS', 'RUNNER_OS', 'RUNNER_ENVIRONMENT')
env = {key: os.environ[key] for key in env_names if key in os.environ}
env.update(CARGO_NET_OFFLINE='true', RUST_BACKTRACE='1', LANG='C.UTF-8', LC_ALL='C.UTF-8')
env, tool_binding = bind_command_path(env)
guard.save(evidence / 'TOOL_PATH_BINDINGS.json', tool_binding)
additional = []
for name in ('python3', 'ld', 'ar', 'objcopy', 'cc', 'dotslash', 'bazel'):
    selected = shutil.which(name, path=env['PATH'])
    guard.require(selected is not None, 'required existing tool: ' + name)
    path = Path(selected).resolve(strict=True)
    if name in ('dotslash', 'bazel'):
        guard.require(path == Path(env['GAUSSIAN_OWNER_RESOURCE_ROOT']) / 'bin' / name,
                      'private pinned tool entrypoint: ' + name)
    raw = guard.read(path, 192 * 1024**2)
    additional.append({'name': name, 'selected_path': selected, 'resolved_path': str(path),
                       'bytes': len(raw), 'sha256': guard.sha(raw)})
real_bazel = Path(env['GAUSSIAN_REAL_BAZEL']).resolve(strict=True)
raw = guard.read(real_bazel, 64 * 1024**2)
guard.require(len(raw) == plan['tools']['bazel_bytes'] and guard.sha(raw) == plan['tools']['bazel_sha256'],
              'official fixed Bazel artifact')
additional.append({'name': 'bazel-real', 'selected_path': str(real_bazel),
                   'resolved_path': str(real_bazel), 'bytes': len(raw), 'sha256': guard.sha(raw)})
guard.save(evidence / 'ADDITIONAL_TOOL_BINDINGS.json', additional)
for key in ('RUSTY_V8_ARCHIVE', 'RUSTY_V8_SRC_BINDING_PATH'):
    guard.require(key in env and Path(env[key]).is_file(), 'complete original verified V8 pair')
guard.save(evidence / 'QUALIFICATION_ENVIRONMENT.json', env)
argv = ['sudo', '-n', 'systemd-run', '--wait', '--pipe', '--unit=' + unit,
 '--slice=system.slice',
 '--uid=' + str(os.getuid()), '--gid=' + str(os.getgid()),
 '--working-directory=' + os.environ['GAUSSIAN_OWNER_BASE'] + '/codex-rs',
 '--property=MemoryMax=12884901888', '--property=MemorySwapMax=0', '--property=CPUQuota=200%',
 '--property=TasksMax=4096', '--property=RuntimeMaxSec=7200', '--property=TimeoutStopSec=15',
 '--property=KillMode=control-group', '--property=OOMPolicy=stop',
 '/usr/bin/env', '-i', *[key + '=' + value for key, value in sorted(env.items())],
 sys.executable, str(package / 'qualify_ci.py')]
guard.save(evidence / 'OUTER_INTENT.json', {'argv': argv, 'unit': unit, 'retry': 0,
 'wall_trigger_seconds': 7200, 'outer_wait_seconds': 7240, 'scope': 'new CI identity'})
started = time.monotonic()
code = None
failure = None
try:
    with (evidence / 'OUTER.stdout').open('xb') as out, (evidence / 'OUTER.stderr').open('xb') as err:
        result = subprocess.run(argv, stdout=out, stderr=err, timeout=7240, check=False)
        code = result.returncode
        for stream in (out, err):
            stream.flush()
            os.fsync(stream.fileno())
except BaseException as error:
    failure = {'type': type(error).__name__, 'error': str(error)}
finally:
    observation = subprocess.run(['sudo', '-n', 'systemctl', 'show', unit,
       '--property=Result,ExecMainCode,ExecMainStatus,ActiveState,SubState,ControlGroup,MemoryPeak,CPUUsageNSec,TasksCurrent'],
       capture_output=True, timeout=15, check=False)
    guard.save(evidence / 'UNIT.stdout', observation.stdout)
    guard.save(evidence / 'UNIT.stderr', observation.stderr)
    properties = dict(line.split('=', 1) for line in observation.stdout.decode().splitlines() if '=' in line)
    closed = properties.get('ActiveState') in ('inactive', 'failed') and properties.get('SubState') in ('dead', 'failed')
    group = properties.get('ControlGroup', '')
    expected_group = '/system.slice/' + unit + '.service'
    group_empty = False
    if group == expected_group or (not group and closed):
        events = Path('/sys/fs/cgroup') / expected_group.lstrip('/') / 'cgroup.events'
        if events.exists():
            guard.save(evidence / 'CGROUP.events', events.read_bytes())
            group_empty = 'populated 0' in events.read_text().splitlines()
        else:
            group_empty = closed
    gate = evidence / 'gate'
    result_file = gate / 'RESULT.json'
    accepted = (code == 0 and failure is None and observation.returncode == 0 and closed and group_empty
       and properties.get('Result') == 'success' and properties.get('ExecMainStatus') == '0'
       and result_file.is_file() and guard.strict_json(guard.read(result_file, 16*1024**2)).get('status') == 'passed'
       and not (gate/'FAILURE.json').exists() and not (gate/'CUSTODY_FAILURE.json').exists())
    guard.save(evidence / 'OUTER_RESULT.json', {'accepted': accepted, 'returncode': code,
      'failure': failure, 'unit_query_returncode': observation.returncode,
      'unit_properties': properties, 'cgroup_closed': closed, 'cgroup_observed_empty': group_empty,
      'elapsed_before_publication_seconds': time.monotonic()-started,
      'complete_acceptance_also_requires_artifact_upload_success': True})
if not accepted:
    raise SystemExit(code if isinstance(code, int) and 0 < code < 126 else 1)
