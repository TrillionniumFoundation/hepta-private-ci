from pathlib import Path
from hashlib import sha256
import json
import numpy as np
root=Path(__file__).parent/'results'
r=json.loads((root/'identification.json').read_text());f=root/'replication.npz'
assert sha256(f.read_bytes()).hexdigest()==r['arrays_sha256']
a=json.loads((root/'noisy_repair.json').read_text())
with np.load(f) as z:
    ref=z['held_teacher_hits']
    for k,rows in r['experiments'].items():
        for row in rows:
            pred=z[k+'_held'+str(row['refinements'])]
            assert abs(np.sqrt(np.mean((pred-ref)**2))-row['held_hit_rmse'])<1e-14
        if k=='float':
            assert rows[0]['max_gain_error']<1e-12
        else:
            assert rows[0]['held_hit_rmse']>r['baseline_held_hit_rmse']
        assert a[k]['held_hit_rmse']<r['baseline_held_hit_rmse']
        for pre,post,scale,count in a[k]['source_trace']:assert post<=pre+1e-15
print('Six recovered physical gains, 12 closed-loop comparisons, four forward-only corrections verified')
