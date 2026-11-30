from pathlib import Path
from hashlib import sha256
import numpy as np,json
base=Path(__file__).parent/'results'
s=json.loads((base/'selection.json').read_text())
assert sha256(Path(__file__).with_name('run.py').read_bytes()).hexdigest()==s['script_sha256']
assert all(v['alpha']==0 and v['pure_k']==.25 for v in s['selection'].values())
for name in ['first','second','third']:
    r=json.loads((base/(name+'.json')).read_text());p=base/(name+'.npz')
    assert sha256(p.read_bytes()).hexdigest()==r['per_image_sha256']
    assert r['raw_reference_replay_max_error']<1e-12
    with np.load(p) as d:
        for k in d.files:assert np.allclose(d[k].mean(axis=0),r['scores'][k])
        assert np.array_equal(d['equity'],d['raw'])
print('Preselected scores, 3 sealed galleries, per-image recall and raw replay verified')
