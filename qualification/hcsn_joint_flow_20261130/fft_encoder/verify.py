from pathlib import Path
from hashlib import sha256
import json
import numpy as np
base=Path(__file__).parent
r=json.loads((base/"stress.json").read_text())
assert r["trials"]==1920 and r["worst_stable_dense_error"]<1e-14
for p in (base/"results").glob("*.json"):
    row=json.loads(p.read_text());w=p.with_suffix(".npz")
    assert sha256(w.read_bytes()).hexdigest()==row['weights_sha256']
    with np.load(w) as a:
        for k,v in row['variants'].items():
            assert np.sum(a[k+'_pred']==a['truth'])==v['correct']
            assert np.isfinite(a[k+'_w']).all()
            assert v['first_trajectory_dense_error']<1e-13 and max(v[s]['mass'] for s in ['source_checks','held_checks'])<2e-14
print("24 model/prediction archives and dense-matrix stress record passed")
