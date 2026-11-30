from pathlib import Path
from hashlib import sha256
import numpy as np,json
base=Path(__file__).parent/'results'
r=json.loads((base/'analysis.json').read_text());v=base/'witnesses.npz'
assert r['arrays_sha256']==sha256(v.read_bytes()).hexdigest()
assert len(r['structure_grid'])==81 and r['unique_contracts']==1215
with np.load(v) as d:
    a=d['sweep'];assert a.shape==(1215,14)
    assert abs(a[:,10:12]-a[:,12:14]).max()<2e-10
    for bit in [8,12,16]:
        cr=d[str(bit)+'_C'];z=np.isfinite(cr)
        assert abs(np.median(abs(cr[z]-d['C'][z]))-r['quantized'][str(bit)][0]['valid_median_abs_C_error'])<1e-12
threshold=r['baseline']['psi_near_contact_limit']
assert abs(r['small_margin'][0]['psi_over_x_squared']/threshold-1)<4e-5
assert max(abs(a['B']-r['baseline']['B']) for a in r['equal_wall_original_prices'])<1e-12
assert all(a['psi_min']>0 and a['positive_increments']==96 for a in r['structure_grid'] if a['rho']>=0.)
print('1,215 direct independent repricings, 81 contract structures, quantized witnesses and wall asymptote verified')
