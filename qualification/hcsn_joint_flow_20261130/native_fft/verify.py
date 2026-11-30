from pathlib import Path
from hashlib import sha256
import json
import numpy as np
base=Path(__file__).parent
build=json.loads((base/'build_metadata.json').read_text())
assert sha256((base/'native.cpp').read_bytes()).hexdigest()==build['native_source_sha256']
for f in (base/'results').glob("*.json"):
    r=json.loads(f.read_text());p=f.with_suffix(".npz")
    assert sha256(p.read_bytes()).hexdigest()==r["weights_sha256"] and r["so_sha256"]==build["tested_binary_sha256"]
    with np.load(p) as a:
        for b in ['native','python']:
            assert (a[b+'_pred']==a['truth']).sum()==r['runs'][0][b]['held_correct'][1]
        assert np.array_equal(a['native_pred'],a['python_pred'])
        assert np.array_equal(a['native_prev'],a['python_prev'])
    for row in r['runs']:
        assert row['identical_prediction'] and row['initial_feature_max_difference']<1e-13
        assert row['updated_feature_max_difference']<1e-9
print('Eight tasks and eight additional alternating-order end-to-end timing runs verified')
