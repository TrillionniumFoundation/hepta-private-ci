"""Materialize fourteen owned sources; verify five installed contexts without rewriting them."""
import os
from pathlib import Path
import platform
import shutil
import sys
import source_guard as guard

package = Path(__file__).resolve().parent
plan = guard.strict_json(guard.read(package / 'PROTOCOL.json', 1024**2))
guard.require(plan['status'] == 'frozen_for_root_review_and_single_execution', 'unbound draft is not executable')
guard.require(guard.strict_json(guard.read(package / 'EXPECTED_TESTS.json', 1024**2)) == plan['required_tests'], 'exact reviewed test list')
base = Path(sys.argv[1]).resolve(strict=True)
root = Path(os.environ['RUNNER_TEMP']) / ('gaussian-selected-lifecycle19-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT'])
guard.require(os.environ['GITHUB_RUN_ATTEMPT'] == '1', 'fresh first attempt only')
guard.require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Linux x86-64')
guard.require(not root.exists(), 'create-only independent CI root')
root.mkdir(mode=0o700)
evidence = root / 'evidence'
evidence.mkdir(mode=0o700)
for name in ('target', 'cargo-home', 'tmp', 'dotslash-cache', 'bin', 'tools'):
    (root / name).mkdir(mode=0o700)
try:
    manifest = guard.strict_json(guard.read(package / 'DELIVERY_MANIFEST.json', 1024**2))
    for row in manifest['files']:
        raw = guard.read(package / row['name'], 4 * 1024**2)
        guard.require(len(raw) == row['bytes'] and guard.sha(raw) == row['sha256'], 'complete control payload identity')
    guard.save(evidence / 'DELIVERY_MANIFEST.json', (package / 'DELIVERY_MANIFEST.json').read_bytes())
    guard.save(evidence / 'PROTOCOL.json', (package / 'PROTOCOL.json').read_bytes())
    guard.require(os.environ.get('EXPECTED_CONTROL_SHA') == os.environ['GITHUB_SHA'], 'approved exact control commit')
    guard.require(os.environ.get('QUALIFICATION_KEY') == plan['qualification_key'], 'independent qualification key')
    disk = {label: shutil.disk_usage(path)._asdict() for label, path in [('workspace', base), ('resources', root)]}
    guard.save(evidence / 'INITIAL_DISK.json', disk)
    guard.require(all(row['free'] >= plan['resources']['initial_min_free_bytes'] for row in disk.values()),
                  'cold CI initial free capacity; no cache or feature fallback')
    memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    total = int(memory['MemTotal'].split()[0]) * 1024
    guard.require(total >= 14 * 1024**3, '12 GiB gate needs at least 14 GiB actual host memory')
    guard.save(evidence / 'RUNNER.json', {'platform': platform.platform(), 'python': sys.version,
        'python_executable': sys.executable, 'memory_total_bytes': total,
        'available_cpus': sorted(os.sched_getaffinity(0)), 'source_revision': plan['fixed_source_commit'],
        'workflow_commit': os.environ['GITHUB_SHA'], 'run_id': os.environ['GITHUB_RUN_ID'],
        'run_attempt': os.environ['GITHUB_RUN_ATTEMPT'], 'old_remote_task_reused': False})
    guard.prepare(base, package / 'SOURCE_CAPSULE.json', plan, evidence)
    env = {
        'SELECTED_LIFECYCLE_BASE': str(base), 'SELECTED_LIFECYCLE_EVIDENCE': str(evidence),
        'SELECTED_LIFECYCLE_RESOURCE_ROOT': str(root),
        'CARGO_HOME': str(root / 'cargo-home'), 'CARGO_TARGET_DIR': str(root / 'target'),
        'DOTSLASH_CACHE': str(root / 'dotslash-cache'),
        'TMPDIR': str(root / 'tmp'), 'TMP': str(root / 'tmp'), 'TEMP': str(root / 'tmp'),
        'HEPTA_NEXTTEST_FULL_METADATA': '1', 'CARGO_BUILD_JOBS': '2', 'CARGO_NET_RETRY': '0',
        'CARGO_PROFILE_DEV_DEBUG': '0', 'CARGO_PROFILE_TEST_DEBUG': '0', 'CARGO_INCREMENTAL': '0',
        'PYTHONDONTWRITEBYTECODE': '1', 'GIT_OPTIONAL_LOCKS': '0',
        'CARGO_HTTP_TIMEOUT': '60', 'RUSTUP_TOOLCHAIN': '1.96.0', 'NEXTEST_PROFILE': 'local'}
    guard.save(evidence / 'ENVIRONMENT_PLAN.json', env)
    with Path(os.environ['GITHUB_ENV']).open('a') as stream:
        for key, value in sorted(env.items()):
            guard.require(not any(c in value for c in '\r\n\0'), 'single-line original environment value')
            stream.write(key + '=' + value + '\n')
    guard.save(evidence / 'PREPARE_RESULT.json', {'status': 'prepared', 'Cargo': 0, 'tests': 0,
                                               'HIA_compile_VM_native': 0})
except BaseException as error:
    guard.save(evidence / 'PREPARE_FAILURE.json', {'type': type(error).__name__, 'error': str(error)})
    raise
