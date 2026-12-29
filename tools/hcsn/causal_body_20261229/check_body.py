"""Audit the corrected trial and the disclosed, post-hoc, old body-only subset."""
from body import ROOT,BASE,checked,adapt,check,json
from check import inspect

names=[r['id'] for r in checked()]
bounds=json.loads((ROOT/'bounds.json').read_bytes())
original,first=inspect(BASE,names)
repeat,second=inspect(ROOT,names)
kept={k:r for k,r in original.items() if bounds[k]['old_query_clear']}
check(len(kept)==17 and len(repeat)==21,'coverage')
for v in bounds.values():
    check(all(v['start']+256<=k and k+4610<=v['end'] for k in v['new_offsets']),'body')
post=adapt.report(kept)
print(json.dumps(dict(original=first['M1']['comparisons']['reset'],
    posthoc_clean_only=post['M1']['comparisons']['reset'],replication=second['M1']['comparisons']['reset'],
    excluded_only_from_posthoc=sorted(set(original)-set(kept))),indent=2))
