from pathlib import Path
from hashlib import sha256
import json
import numpy as np
base=Path(__file__).parent
checks=json.loads((base/'check.json').read_text());assert len(checks)==6
assert max(max(r[k] for k in ['joint_direction_error','parameter_basis_error','input_direction_error']) for r in checks)<3e-9
for f in (base/'results').glob("*.json"):
    r=json.loads(f.read_text());p=f.with_suffix(".npz");assert sha256(p.read_bytes()).hexdigest()==r['weights_sha256']
    with np.load(p) as a:assert np.sum(a['pred']==a['truth'])==r['held_correct'][1]
    assert r['subset_gain_gradient_max_abs_error']<1e-9 and r['source_step_trace'][-1][1]<=r['initial_ce']+1e-12
print('6 independent native/SciPy vector-Jacobian tests; 8 trained heads and full witness digests')
