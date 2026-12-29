"""Direct source-consumer chunk continuity, separate from NumPy parity checks."""

import hashlib
import json
from pathlib import Path
import sys
import time

source = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2])
sys.path.insert(0, str(source / 'research/cell_rsi_audit_20261228/stem_aliasing'))
from diagnostic import PLAN, TorchStem, dataset
import numpy as np

start = time.perf_counter()
stem = TorchStem()
x, _, _, info = dataset(PLAN['tasks'][2], 3, 151, 5)
whole = stem.forward(x)
prefix = stem.forward(x[:, :3])
tail = stem.forward(x[:, 3:], prefix['state'])
errors = {'hidden': float(np.max(np.abs(whole['hidden'][:, 3:] - tail['hidden'])))}
errors.update({f'head_{n}': float(np.max(np.abs(whole['heads'][n][:, 3:] - tail['heads'][n])))
               for n in whole['heads']})
for i, (a, b) in enumerate(zip(whole['state'], tail['state'])):
    for j, (v, w) in enumerate(zip(a, b)):
        errors[f'state_{i}_{j}'] = float(np.max(np.abs(v - w)))
assert max(errors.values()) < 5e-6, errors
reset = stem.forward(x[:, -1:])
assert np.array_equal(reset['hidden'][0::2], reset['hidden'][1::2])
kept = float(np.max(np.abs(whole['hidden'][:, -1] - reset['hidden'][:, -1])))
assert kept > 0
report = dict(schema='hepta.stem-aliasing.actual-torch-continuation.v1',
    backend='torch', torch_version=stem.receipt['torch_version'], device='cpu',
    source_consumer_sha256=stem.receipt['consumer_source_sha256'],
    checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    examples=6, input=info, source_consumer_forward_calls=4,
    maximum_absolute_errors=errors, reset_pair_identical=True,
    retained_vs_reset_hidden_max_abs=kept, elapsed_seconds=time.perf_counter() - start,
    limit='Bounded numeric continuation check; no session identity or artifact ownership is inferred from a raw tensor tuple.')
output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps(report, sort_keys=True))
stem.temporary.cleanup()
