"""Independently recompute decisions, metrics and participant-conditional paired differences."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

root=Path(sys.argv[1])
scores=json.loads((root/'scores.json').read_text())
rows={}
digests={}
for seed,table in scores.items():
    predfile=root/f'held-{seed}.npz'
    digests[predfile.name]=hashlib.sha256(predfile.read_bytes()).hexdigest()
    with np.load(predfile,allow_pickle=False) as pack:
        assert np.array_equal(pack['truth'],np.arange(2200)//220)
        for name,record in table.items():
            y=(pack[name]==pack['truth'])
            assert len(y)==2200 and y.mean()==record['accuracy']
            per=y.reshape(10,22,10).mean((0,2))
            assert np.array_equal(per,record['per_speaker'])
            rows.setdefault(name,[]).append(per)
    with np.load(root/f'codebooks-{seed}.npz',allow_pickle=False) as books:
        for name,record in table.items():
            if not name.startswith('dense'):
                bytecount=sum(books[k].nbytes for k in books if k.startswith(name+'_'))
                assert bytecount==record['shared_parameter_bytes']
rng=np.random.default_rng(4190007)
draw=rng.integers(22,size=(20000,22))
pairs={}
for a,b in [('predictive-6','dense-6'),('vector-6','dense-6'),('predictive-6','vector-6'),
            ('predictive-12','dense-12'),('predictive-6','dense-12')]:
    diff=np.mean(np.array(rows[a])-np.array(rows[b]),axis=0)
    pairs[a+' minus '+b]={'mean_pp':float(100*diff.mean()),'speaker_bootstrap_ci95_pp':(100*np.quantile(diff[draw].mean(1),[.025,.975])).tolist(),
                   'positive_negative_tied':[int(np.sum(diff>1e-12)),int(np.sum(diff< -1e-12)),int(np.sum(np.abs(diff)<=1e-12))]}
report={'held_prediction_hashes':digests,'validated_arms_seeds':sum(len(v) for v in rows.values()),'pairs':pairs}
(root/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(pairs,indent=2))
