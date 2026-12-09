"""Create the reproducibility manifest once, after source development."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = [
    'function_guard.py', 'build_fixtures.py', 'fixtures.json', 'test_function_guard.py',
    'run_qualification.py', 'PROTOCOL.json', 'freeze_protocol.py', 'SOURCE_AUDIT.json',
]

if __name__ == '__main__':
    payload = {
        'schema': 'hepta.function-space-qualification-freeze.v1',
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'freeze_scope': 'Exact synthetic engineering qualification; development tests already executed. Not an outcome-blind empirical study.',
        'file_sha256': {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in FILES},
    }
    destination = HERE/'FROZEN_MANIFEST.json'
    with destination.open('x', encoding='utf-8') as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write('\n')
    print(destination)
