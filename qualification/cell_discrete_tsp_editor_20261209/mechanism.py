"""Examine recorded comparison scores only on the lineage with a changed final editor."""
from collections import Counter
import gzip,json,sys
from pathlib import Path
raw=json.loads(gzip.decompress(Path(sys.argv[1]).read_bytes()))
changed=[r for r in raw['rows'] if r['lineage']==1]
assert len(changed)==24
out={}
for role in ('rec_all','ancestry_all'):
    counts=Counter()
    for r in changed:
        for epoch,old,new,taken,a,b in r['outputs'][role]['events']:
            counts['offers']+=1;counts['accepted']+=taken
            counts['pilot_tie']+=a==b;counts['incumbent_better']+=a<b;counts['challenger_better']+=b<a
    out[role]=dict(counts)
joint=Counter()
for r in changed:
    a,b=(r['outputs'][role] for role in ('rec_all','ancestry_all'))
    joint['bitwise_tour_equal']+=a['tour']==b['tour']
    joint['same_finite_counters']+=a['cost']==b['cost']
    for x,y in zip(a['events'],b['events']):
        joint['paired_slots']+=1;joint['different_proposal']+=x[2]!=y[2]
        joint['different_accepted_q']+=(x[2] if x[3] else x[1])!=(y[2] if y[3] else y[1])
        joint['different_take_bits']+=x[3]!=y[3]
print(json.dumps({'changed_lineage_only':dict(joint),'pilots':out},sort_keys=True,indent=2))
