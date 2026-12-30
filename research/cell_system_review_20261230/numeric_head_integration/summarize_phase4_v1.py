"""Read completed qualification evidence and list ignored tests without running them."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

root = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


record_path = root / 'PHASE4_VALIDATION_V1.json'
record = json.loads(record_path.read_text())
assert record['source_unchanged_after_tests']
assert len(record['runs']) == 4 and all(run['exit_code'] == 0 for run in record['runs'])
for path, digest in record['source_sha256'].items():
    assert sha(root / 'source' / path) == digest, path
logs = {}
counts = {}
summaries = {}
probes = []
passed_names = []
for run in record['runs']:
    log = Path(run['log'])
    assert sha(log) == run['log_sha256']
    text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text())
    logs[run['label']] = text
    pass_lines = [line for line in text.splitlines() if re.match(r'\s*PASS\s+\[', line)]
    counter = Counter()
    for line in pass_lines:
        match = re.search(r'\)\s+(codex-hepta-[^\s:]+)(?:::\S+)?\s+(\S+)', line)
        assert match, line
        counter[match.group(1)] += 1
        passed_names.append(match.group(2))
    counts[run['label']] = dict(counter)
    summaries[run['label']] = [line.strip() for line in text.splitlines() if 'Summary [' in line]
    probes.extend(line.strip() for line in text.splitlines() if 'HEPTA_HEAD_CODEC_ALLOCATION ' in line or 'HEPTA_TYPED_' in line)
original = json.loads((root / 'delivery/numeric_head_integration/ORIGINAL_TESTS.json').read_text())
coverage = []
for file in original['files']:
    for name in file['tests']:
        found = [full for full in passed_names if full == name or full.endswith('::' + name)]
        assert len(found) == 1, (name, found)
        coverage.append({'source_path': file['path'], 'original_test': name, 'passed_test': found[0]})
assert len(coverage) == 30

target = root / 'build-target/debug'
packages = ['codex-hepta-agentd', 'codex-hepta-infer-worker-host', 'codex-hepta-neuron', 'codex-hepta-intelligence']
binaries = []
for directory in (target / '.fingerprint').iterdir():
    package = next((name for name in packages if directory.name.startswith(name + '-')
                    and re.fullmatch(r'[0-9a-f]{16}', directory.name[len(name) + 1:])), None)
    if package is None:
        continue
    for marker in directory.iterdir():
        match = re.fullmatch(r'test-(lib|bin|integration-test)-(.+)', marker.name)
        if match is None or '.' in marker.name:
            continue
        artifact = target / 'deps' / (match.group(2).replace('-', '_') + '-' + directory.name.rsplit('-', 1)[1])
        if not artifact.exists():
            continue
        stat = artifact.lstat()
        assert artifact.is_file() and not artifact.is_symlink()
        if not stat.st_mode & 0o111:
            continue
        binaries.append({'path': str(artifact), 'package': package, 'kind': match.group(1),
                         'target_name': match.group(2), 'fingerprint_marker': str(marker),
                         'sha256': sha(artifact), 'bytes': stat.st_size, 'inode': stat.st_ino,
                         'links': stat.st_nlink, 'mtime_ns': stat.st_mtime_ns,
                         'allocated_bytes': stat.st_blocks * 512})
assert len({item['path'] for item in binaries}) == len(binaries)
expected_ignored = {
    'cognitive_product_e2e': {
        'real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends',
        'two_real_agentd_app_servers_never_cross_recall',
        'real_agentd_loopback_provider_read_only_smoke',
        'real_agentd_external_gpt53_spark_read_only_smoke',
    },
    'optional_module_restart': {'optional_module_process_entrypoint'},
    'terminal_cell_owner': {'durable_owner_history_and_concurrent_training_profile'},
}
ignored = []
for name, expected in expected_ignored.items():
    matches = [binary for binary in binaries if binary['target_name'] == name]
    assert len(matches) == 1, name
    binary = matches[0]
    command = [binary['path'], '--list', '--ignored']
    result = subprocess.run(command, cwd=root / 'source/codex-rs', capture_output=True, text=True, check=True)
    actual = {line[:-6] for line in result.stdout.splitlines() if line.endswith(': test')}
    assert actual == expected, (name, actual)
    ignored.append({'binary': binary, 'argv': command, 'exit_code': result.returncode,
                    'stdout': result.stdout, 'stderr': result.stderr, 'ignored_tests': sorted(actual),
                    'executed_tests': 0})
summary = {
    'phase4_record_sha256': sha(record_path), 'source_file_count': len(record['source_sha256']),
    'source_unchanged_after_tests': True, 'counts_by_run': counts, 'nextest_summaries': summaries,
    'all_30_original_numeric_tests_observed_passed': coverage, 'probe_stdout_lines': probes,
    'ignored_readback': ignored, 'test_binary_identity': binaries,
    'filesystem_available_bytes': shutil.disk_usage(root).free, 'completed_unix': time.time(),
}
path = root / 'PHASE4_SUMMARY_V1.json'
path.write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({'summary_path': str(path), 'summary_sha256': sha(path), 'counts': counts,
                  'nextest_summaries': summaries, 'numeric_tests_observed': len(coverage),
                  'ignored_test_count': sum(len(item['ignored_tests']) for item in ignored),
                  'test_binary_count': len(binaries), 'filesystem_available_bytes': summary['filesystem_available_bytes']}, indent=2))
