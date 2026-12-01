"""Exploratory donor-stratified paired native-minus-hazard time NLL, no refitting."""
import gzip, hashlib, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

directory=Path(__file__).resolve().parent
meta_path=Path(sys.argv[1])
metadata={int(r['specimen__id']):r for r in json.load(gzip.open(meta_path))['msg']}
result=json.loads((directory/'results.json').read_text())
groups=defaultdict(list)
rows={}
all_deltas=[]
for donor,source in sorted(result['sources'].items()):
    record=metadata[source['specimen']]
    assert str(record['donor__id'])==donor
    native=result['twenty_ms_price_heads']['native_prices']['0.0']['donors'][donor][1]
    hazard=result['twenty_ms_hazard']['donors'][donor]
    diff=native-hazard['time']
    row=dict(specimen=source['specimen'],dendrites=record['tag__dendrite_type'],layer=record['structure__layer'],observed=int(hazard['observed']),delta_nats_per_window=diff)
    rows[donor]=row
    for group in ('morphology/'+str(row['dendrites']),'layer/'+str(row['layer']),'observed_events/'+('positive' if row['observed'] else 'zero')):
        groups[group].append(diff)
    all_deltas.append(diff)
def summarize(ints):
    v=np.array(ints);rng=np.random.default_rng(20261201)
    summary=dict(donors=len(v),mean=float(v.mean()),negative=int(np.sum(v<0)))
    if len(v)>=4:
        samples=v[rng.integers(len(v),size=(20000,len(v)))].mean(axis=1)
        summary['percentile_95']=np.quantile(samples,[.025,.975]).tolist()
    return summary
out=dict(status='exploratory_not_adjusted_for_multiplicity',metadata_sha256=hashlib.sha256(meta_path.read_bytes()).hexdigest(),rows=rows,groups={k:summarize(v) for k,v in sorted(groups.items())},remove_k_most_favorable={str(k):float(np.mean(sorted(all_deltas)[k:])) for k in range(6)})
(directory/'anatomy.json').write_text(json.dumps(out,indent=2)+'\n')
print(out['groups'],out['remove_k_most_favorable'])
