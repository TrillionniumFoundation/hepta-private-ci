from pathlib import Path
from hashlib import sha256
import json
import numpy as np
base=Path(__file__).parent/"results"
const=json.loads((base/"constant.json").read_text())
assert len(const)==5
for row in const.values():
    v=row['variants'];assert v["native"]["max_count_error"]>.08
    assert v["quarter_wide"]["max_count_error"]<.0036
for f in base.glob("*.npz"):
    r=json.loads(f.with_suffix(".json").read_text())
    assert sha256(f.read_bytes()).hexdigest()==r['arrays_sha256']
    with np.load(f) as d:
        a=d['mc'];assert a.shape==(8,20,10)
        mean=a.mean(axis=0);hits=a[:,:,[0,5]].sum(axis=1).mean(axis=0)
        for k in r['variants']:
            h=d[k];assert np.allclose((h[:,[0,5]]).sum(axis=0)-hits,r['variants'][k]['cum_hit_bias'])
            assert abs(abs(h-mean).mean()-r['variants'][k]['mean_abs_ports'])<1e-12
        assert abs(d['quarter_wide']-mean).mean()<abs(d['native']-mean).mean()
print("5 analytic parameter regimes and all 8 two-layer waveform replications reloaded")
