"""Designed byte/mask controls; not a model-quality experiment."""
import json
import numpy as np
from alias_core import exact_rows, key

rows = np.array([[0., 1.], [-0., 1.], [0., 1.], [0., 2.]], dtype='<f8')
assert exact_rows(rows, rows[0]) == [0, 2]
mask = [True, True, False, False, False, False]
other = [True, False, True, False, False, False]
assert key(rows[0], mask) == key(rows[2], mask)
assert key(rows[0], mask) != key(rows[1], mask)
assert key(rows[0], mask) != key(rows[2], other)
bad = rows.copy(); bad[0, 0] = np.nan
try:
    exact_rows(bad, rows[0])
except ValueError:
    pass
else:
    raise AssertionError('nonfinite hidden accepted')
print(json.dumps({'status': 'PASS_SIGNED_ZERO_MASK_AND_NONFINITE_CONTROLS',
                  'scope': 'Synthetic representation-identity controls only',
                  'new_Actor': 0, 'new_optimizer': 0, 'new_worlds': 0}, sort_keys=True))
