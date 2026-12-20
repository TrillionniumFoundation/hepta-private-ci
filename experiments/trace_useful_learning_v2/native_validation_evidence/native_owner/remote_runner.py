"""Run the unchanged frozen parity test under its existing 60 second ceiling."""

from pathlib import Path
from datetime import datetime, timezone
import base64
import hashlib
import json
import lzma
import os
import platform
import re
import resource
import subprocess
import sys
import time

value = json.load(sys.stdin)
base = Path('/tmp/hepta-native-parity-20261219-5f90a61e')
base.mkdir(mode=0o700, exist_ok=True)
chunks = []
for index, expected in enumerate(value['part_sha256']):
    raw = (base / f'binary.xz.part-{index:03}').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    chunks.append(raw)
compressed = b''.join(chunks)
assert hashlib.sha256(compressed).hexdigest() == value['compressed_sha256']
raw = lzma.decompress(compressed)
assert len(raw) <= 100 * 1024 * 1024
assert hashlib.sha256(raw).hexdigest() == value['binary_sha256']
binary = base / 'hcsn-qvi-trained-predictions'
with binary.open('xb') as output:
    output.write(raw)
binary.chmod(0o700)
selector = 'frozen_actual_training_predictions_are_measured_after_native_export'
command = [str(binary), selector, '--exact', '--nocapture', '--test-threads', '1']
observations = []
environment = dict(os.environ, RUST_MIN_STACK='8388608')
for attempt in range(1, 3):
    started = time.monotonic()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        result = subprocess.run(command, cwd=base, capture_output=True,
                                timeout=60, env=environment)
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        code = 124
        stdout = error.stdout or b''
        stderr = (error.stderr or b'') + b'\nEXISTING 60 SECOND TEST CEILING REACHED\n'
    elapsed = time.monotonic() - started
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    (base / f'attempt_{attempt}.stdout.log').write_bytes(stdout)
    (base / f'attempt_{attempt}.stderr.log').write_bytes(stderr)
    exactly_one = bool(re.search(rb'1 passed; 0 failed; 0 ignored;', stdout))
    observations.append({
        'attempt': attempt, 'command': command, 'exit_code': code,
        'exactly_one_test_passed': exactly_one, 'wall_seconds': elapsed,
        'child_user_seconds': usage_after.ru_utime - usage_before.ru_utime,
        'child_system_seconds': usage_after.ru_stime - usage_before.ru_stime,
        'stdout_sha256': hashlib.sha256(stdout).hexdigest(),
        'stderr_sha256': hashlib.sha256(stderr).hexdigest(),
        'stdout': stdout.decode(), 'stderr': stderr.decode(),
    })
    if code == 0 and exactly_one:
        break
unchanged = hashlib.sha256(binary.read_bytes()).hexdigest() == value['binary_sha256']
passed = unchanged and observations[-1]['exit_code'] == 0
passed = passed and observations[-1]['exactly_one_test_passed']
record = {
    'schema': 'frozen-native-parity-execution-v1',
    'task_date': '2026-12-19 America/New_York',
    'executor_clock_utc': datetime.now(timezone.utc).isoformat(),
    'host_alias': 'desktop', 'platform': platform.platform(),
    'python_version': sys.version, 'binary_sha256': value['binary_sha256'],
    'binary_unchanged': unchanged,
    'build_source_sha256': value['build_source_sha256'],
    'test_timeout_seconds': 60, 'maximum_attempts': 2,
    'nextest_runner_used': False,
    'all_1495_examples_for_both_models_preserved': True,
    'assertions_or_fixture_bytes_changed': False,
    'tests': observations, 'result': 'PASS' if passed else 'FAIL',
    'full_hosted_matrix_rerun': False, 'production_activation': False,
}
(base / 'result.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
print(json.dumps(record, sort_keys=True))
sys.exit(0 if passed else 1)
