"""Bounded native qualification using an isolated copy of verified warm inputs.

Run with hepta-stats-update-3f50-input.json.gz beside this script. The input binds all three local
crates and the repository build commands to the public parent commit. The
inherited Git checkout is only a formatting aid, not the source identity.
"""

import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

EVIDENCE = Path('/home/qian-qi/hepta-stats-update-3f50-evidence')
SOURCE = Path('/home/qian-qi/hepta-stats-update-3f50-native-source')
TARGET = Path('/home/qian-qi/hepta-stats-update-3f50-target')
SEED = Path('/home/qian-qi/hepta-neuron-subtraction-48de-v1-source')
CACHE = Path('/home/qian-qi/hepta-circuit-recovery-17dd-target')
TOOLCHAIN = Path('/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin')
assert not EVIDENCE.exists(), 'create-only evidence directory'
EVIDENCE.mkdir()
packet_bytes = Path(__file__).with_name('hepta-stats-update-3f50-input.json.gz').read_bytes()
(EVIDENCE / 'input.json.gz').write_bytes(packet_bytes)
(EVIDENCE / 'native_runner.py').write_bytes(Path(__file__).read_bytes())
packet = json.loads(gzip.decompress(packet_bytes))
assert packet['base'] == '09940ea674207a7d9a37514f94b2d07f9fa63604'
assert not SOURCE.exists() and not TARGET.exists(), 'create-only independent paths'
env = {**os.environ, 'PATH': str(TOOLCHAIN) + ':/home/qian-qi/.cargo/bin:' + os.environ.get('PATH', ''),
       'CARGO_TARGET_DIR': str(TARGET), 'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0',
       'CARGO_PROFILE_DEV_DEBUG': '0', 'RUSTUP_TOOLCHAIN': '1.96.0'}
receipt = {'schema': 'cell-statistics-update-native-v1', 'base': packet['base'],
           'packet_sha256': hashlib.sha256(packet_bytes).hexdigest(),
           'source': str(SOURCE), 'target': str(TARGET),
           'source_scope': 'Complete hepta-neuron/hepta-types/hepta-infer-core files plus pinned build inputs; inherited unrelated workspace sources are not qualified.',
           'resource_request': {'cpu_quota_percent': 100, 'memory_max_bytes': 4294967296, 'whole_job_timeout_seconds': 600},
           'phases': [], 'complete': False}


def save():
    (EVIDENCE / 'RECEIPT.json').write_text(json.dumps(receipt, indent=2) + '\n')


def run(name, argv, cwd=None):
    started = time.perf_counter_ns()
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=500)
    for stream in ('stdout', 'stderr'):
        (EVIDENCE / (name + '.' + stream)).write_bytes(getattr(result, stream))
    entry = {'name': name, 'argv': [str(x) for x in argv], 'exit_code': result.returncode,
             'wall_ns': time.perf_counter_ns() - started,
             **{stream + '_sha256': hashlib.sha256(getattr(result, stream)).hexdigest()
                for stream in ('stdout', 'stderr')}}
    receipt['phases'].append(entry)
    save()
    print(json.dumps(entry), flush=True)
    if result.returncode:
        raise RuntimeError('phase failed: ' + name)
    return result.stdout.decode(errors='replace').strip()


def verify(root, expected, label):
    for relative, identity in expected.items():
        path = root / relative
        assert path.is_file() and not path.is_symlink(), relative
        raw = path.read_bytes()
        mode = '100755' if path.stat().st_mode & 0o111 else '100644'
        assert hashlib.sha256(raw).hexdigest() == identity['sha256'], label + ': ' + relative
        assert mode == identity['mode'], label + ' mode: ' + relative
    receipt[label] = {'files': len(expected), 'all_match': True}
    save()


def inventory(label):
    paths = sorted(set(packet['base_manifest']) | set(packet['dependencies']) | set(packet['files']))
    actual = {p: hashlib.sha256((SOURCE / p).read_bytes()).hexdigest() for p in paths}
    raw = (json.dumps(actual, sort_keys=True, indent=2) + '\n').encode()
    (EVIDENCE / (label + '.json')).write_bytes(raw)
    receipt[label + '_sha256'] = hashlib.sha256(raw).hexdigest()
    save()
    return actual


try:
    verify(SEED, packet['base_manifest'], 'seed_crate_identity')
    verify(SEED, packet['dependencies'], 'seed_build_identity')
    for crate in ('hepta-neuron', 'hepta-types', 'hepta-infer-core'):
        prefix = 'codex-rs/' + crate + '/'
        expected = {p for p in packet['base_manifest'] if p.startswith(prefix)}
        actual = {str(p.relative_to(SEED)) for p in (SEED / 'codex-rs' / crate).rglob('*') if p.is_file()}
        assert expected == actual, 'unexpected/missing crate file: ' + crate
    run('copy_source', ['cp', '-a', '--reflink=auto', SEED, SOURCE])
    run('copy_cache', ['cp', '-a', '--reflink=auto', CACHE, TARGET])
    receipt['inherited_git_head'] = run('inherited_git_head', ['git', 'rev-parse', 'HEAD'], SOURCE)
    verify(SOURCE, packet['base_manifest'], 'copied_crate_identity')
    verify(SOURCE, packet['dependencies'], 'copied_build_identity')
    for relative, content in packet['files'].items():
        raw = content.encode('utf-8')
        assert hashlib.sha256(raw).hexdigest() == packet['candidate_sha256'][relative]
        path = SOURCE / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    run('stage_candidate', ['git', 'add', '--', *sorted(packet['files'])], SOURCE)
    inventory('input_inventory')
    run('rustc_identity', [TOOLCHAIN / 'rustc', '--version', '--verbose'], SOURCE)
    run('pretest_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    before = inventory('before_test_inventory')
    run('test', ['just', 'test', '-p', 'codex-hepta-neuron', '--offline', '--test-threads', '2'], SOURCE / 'codex-rs')
    after = inventory('after_test_inventory')
    assert after == before, 'test changed source inputs'
    run('fix', ['just', 'fix', '-p', 'codex-hepta-neuron', '--offline'], SOURCE / 'codex-rs')
    inventory('after_fix_inventory')
    run('final_fmt', ['just', 'fmt'], SOURCE / 'codex-rs')
    final = inventory('final_inventory')
    verify(SOURCE, packet['dependencies'], 'final_build_identity')
    receipt['changes_after_test'] = [p for p in before if before[p] != final[p]]
    run('diff_check', ['git', 'diff', '--check'], SOURCE)
    receipt['complete'] = True
except BaseException as error:
    receipt['error'] = repr(error)
    raise
finally:
    if SOURCE.exists():
        for relative in packet['files']:
            path = SOURCE / relative
            if path.is_file():
                dest = EVIDENCE / 'final_source' / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(path.read_bytes())
    save()
    print(json.dumps({'evidence': str(EVIDENCE), 'complete': receipt['complete']}), flush=True)
