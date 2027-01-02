"""Prepare one new GitHub workspace; never resume or alter an h job."""
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import source_guard as guard

PACKAGE = Path(__file__).resolve().parent
plan = guard.strict_json(guard.read(PACKAGE / 'PROTOCOL.json', 1024**2))
base = Path(sys.argv[1]).resolve(strict=True)
compiler = Path(sys.argv[2]).resolve(strict=True)
root = Path(os.environ['RUNNER_TEMP']) / ('current120-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT'])
guard.require(os.environ['GITHUB_RUN_ATTEMPT'] == '1', 'fresh first attempt only')
guard.require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Linux x86-64')
guard.require(not root.exists(), 'create-only CI root')
root.mkdir(mode=0o700)
evidence = root / 'evidence'
evidence.mkdir(mode=0o700)
for name in ('target', 'cargo-home', 'tmp', 'dotslash-cache'):
    (root / name).mkdir(mode=0o700)
try:
    manifest = guard.strict_json(guard.read(PACKAGE / 'DELIVERY_MANIFEST.json', 1024**2))
    for row in manifest['files']:
        raw = guard.read(PACKAGE / row['name'], 4 * 1024**2)
        guard.require(len(raw) == row['bytes'] and guard.sha(raw) == row['sha256'], 'delivery file identity')
    guard.save(evidence / 'DELIVERY_MANIFEST.json', (PACKAGE / 'DELIVERY_MANIFEST.json').read_bytes())
    guard.save(evidence / 'PROTOCOL.json', (PACKAGE / 'PROTOCOL.json').read_bytes())
    guard.require(guard.git(compiler, 'rev-parse', 'HEAD').decode().strip() == plan['tools']['compiler_revision'], 'exact compiler commit')
    guard.require(not guard.git(compiler, 'status', '--porcelain', '--untracked-files=normal'), 'clean compiler checkout')
    disk = {label: shutil.disk_usage(path)._asdict() for label, path in [('workspace', base), ('resources', root)]}
    guard.save(evidence / 'INITIAL_DISK.json', disk)
    guard.require(all(x['free'] >= plan['new_CI_cold_profile']['initial_min_free_bytes'] for x in disk.values()),
                  'cold CI needs 60GiB free after the fixed repository SDK cleanup; no cache/feature fallback')
    memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    total_kib = int(memory['MemTotal'].split()[0])
    guard.require(total_kib * 1024 >= 14 * 1024**3, '12GiB gate needs >=14GiB total host memory')
    guard.save(evidence / 'RUNNER.json', {'platform': platform.platform(), 'python': sys.version,
      'python_executable': sys.executable, 'memory_total_bytes': total_kib * 1024,
      'available_cpus': sorted(os.sched_getaffinity(0)), 'source_revision': plan['fixed_source_commit'],
      'workflow_commit': os.environ['GITHUB_SHA'], 'run_id': os.environ['GITHUB_RUN_ID'],
      'run_attempt': os.environ['GITHUB_RUN_ATTEMPT'], 'old_remote_task_reused': False})
    guard.prepare(base, PACKAGE / 'SOURCE_CAPSULE.json', plan['source_capsule_sha256'], evidence)
    env = {
      'CURRENT120_BASE': str(base), 'CURRENT120_COMPILER': str(compiler),
      'CURRENT120_EVIDENCE': str(evidence), 'CURRENT120_RESOURCE_ROOT': str(root),
      'CARGO_HOME': str(root / 'cargo-home'), 'CARGO_TARGET_DIR': str(root / 'target'),
      'CODEX_HIA_NATIVE_LIB_DIR': str(root / 'native'),
      'CODEX_HIA_TOOLCHAIN_JSON': str(base / 'hia/toolchain.json'),
      'DOTSLASH_CACHE': str(root / 'dotslash-cache'),
      'TMPDIR': str(root / 'tmp'), 'TMP': str(root / 'tmp'), 'TEMP': str(root / 'tmp'),
      'HEPTA_NEXTTEST_FULL_METADATA': '1', 'CARGO_BUILD_JOBS': '2', 'CARGO_NET_RETRY': '0',
      'CARGO_PROFILE_DEV_DEBUG': '0', 'CARGO_PROFILE_TEST_DEBUG': '0', 'CARGO_INCREMENTAL': '0',
      'PYTHONDONTWRITEBYTECODE': '1', 'RUSTUP_TOOLCHAIN': '1.96.0', 'NEXTEST_PROFILE': 'local',
    }
    guard.save(evidence / 'ENVIRONMENT_PLAN.json', env)
    with Path(os.environ['GITHUB_ENV']).open('a') as stream:
        for key, value in sorted(env.items()):
            guard.require(not any(c in value for c in '\r\n\0'), 'single-line environment value')
            stream.write(key + '=' + value + '\n')
    guard.save(evidence / 'PREPARE_RESULT.json', {'status': 'prepared', 'Cargo': 0, 'tests': 0})
except BaseException as error:
    guard.save(evidence / 'PREPARE_FAILURE.json', {'type': type(error).__name__, 'error': str(error)})
    raise
