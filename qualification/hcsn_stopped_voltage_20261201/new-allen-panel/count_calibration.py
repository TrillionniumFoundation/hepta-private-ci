"""Donor-resampled calibration ratios of total expected and observed crossings."""
import json
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
r=json.loads((root/'results.json').read_bytes());ids=sorted(r['sources']);p=r['twenty_ms_price_heads']['native_prices']['0.0']['donors'];h=r['twenty_ms_hazard']['donors'];age=r['ten_ms_conditional']['native_prices']
rng=np.random.default_rng(20261201);ix=rng.integers(len(ids),size=(20000,len(ids)),dtype=np.int32)
def ratio(expected,observed):
    a=np.array(expected);b=np.array(observed);z=a[ix].sum(1)/b[ix].sum(1)
    return dict(pooled_ratio=float(a.sum()/b.sum()),donor_resampled_ratio_95=np.quantile(z,[.025,.975]).tolist())
rep={'onset_price':ratio([p[d][2] for d in ids],[p[d][3] for d in ids]),'onset_ph22':ratio([h[d]['expected'] for d in ids],[h[d]['observed'] for d in ids])}
for k in ('restart','transport'):
    rep['remaining_'+k]=ratio([age[k]['donors'][d][2] for d in ids],[age[k]['donors'][d][3] for d in ids])
(root/'count-calibration.json').write_text(json.dumps(rep,indent=2)+'\n')
