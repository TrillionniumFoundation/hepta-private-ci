"""Bounded launcher for the approved independent saved-evidence audit."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT/'SOURCE.py'
PROTOCOL = ROOT/'PROTOCOL.json'
PINS = {SOURCE: (48549, 'dc0b9a2d3239461c33e21d2277955f2fb5d1cee98a17df664e18a8c787533c6a'),
        PROTOCOL: (5561, 'a8ade23345e64fb616257209d913e9bd93670e7fafce66825c97c1d24cbf5680')}
for path, expected in PINS.items():
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == expected
DEST = ROOT/'execution_q1'
DEST.mkdir(mode=0o700, exist_ok=False)
command = [sys.executable, '-I', '-B', str(SOURCE), str(PROTOCOL)]
request = {'schema': 'hepta.local-readonly-audit-execution.v1', 'command': command,
           'outer_timeout_seconds': 75, 'automatic_retry': False,
           'source_pins': {str(p): {'bytes': v[0], 'sha256': v[1]} for p, v in PINS.items()},
           'new_science': 0, 'new_native_calls': 0, 'new_model_calls': 0}
(DEST/'REQUEST.json').write_text(json.dumps(request, indent=2, sort_keys=True)+'\n')
start = time.monotonic()
receipt = {'schema': 'hepta.local-readonly-audit-execution-result.v1', 'status': 'running', 'request': request}
try:
    with (DEST/'stdout.log').open('xb') as out, (DEST/'stderr.log').open('xb') as err:
        result = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=75, check=False)
    receipt.update(status='completed', returncode=result.returncode)
except BaseException as exc:
    receipt.update(status='launcher_failed', error_type=type(exc).__name__, error=str(exc))
    raise
finally:
    receipt['wrapper_wall_seconds'] = time.monotonic()-start
    receipt['source_pins_after'] = {}
    for path in PINS:
        raw = path.read_bytes()
        receipt['source_pins_after'][str(path)] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    for name in ('stdout.log', 'stderr.log'):
        raw = (DEST/name).read_bytes()
        receipt[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    (DEST/'EXECUTION_RECEIPT.json').write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
    print(json.dumps(receipt, sort_keys=True))
sys.exit(result.returncode)
