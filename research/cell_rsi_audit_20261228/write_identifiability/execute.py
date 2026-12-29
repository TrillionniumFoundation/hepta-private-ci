"""Run the frozen existing-byte calculation once, retaining exact process output."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


base = Path(__file__).resolve().parent
output = base / 'run_1'
if output.exists():
    raise ValueError('The original run already exists; choose a separate manual reproduction directory.')
argv = [sys.executable, str(base / 'analyze_existing.py'), '--output', str(output)]
start = time.perf_counter()
result = subprocess.run(argv, capture_output=True, timeout=60, check=False)
(base / 'run_1.stdout.json').write_bytes(result.stdout)
(base / 'run_1.stderr.txt').write_bytes(result.stderr)
receipt = {
    'schema': 'hepta.write-identifiability.process-receipt.v1',
    'argv_relative': ['python3', 'analyze_existing.py', '--output', 'run_1'],
    'returncode': result.returncode,
    'elapsed_seconds': time.perf_counter() - start,
    'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(),
    'stderr_sha256': hashlib.sha256(result.stderr).hexdigest(),
    'stdout_bytes': len(result.stdout), 'stderr_bytes': len(result.stderr),
    'new_training_steps': 0, 'new_test_samples': 0, 'new_native_calls': 0,
}
(base / 'RUN_RECEIPT.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
print(json.dumps(receipt, sort_keys=True))
raise SystemExit(result.returncode)
