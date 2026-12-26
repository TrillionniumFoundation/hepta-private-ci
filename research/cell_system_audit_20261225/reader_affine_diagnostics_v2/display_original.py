"""Read and display retained diagnostic scalars; no diagnostic is rerun."""
import hashlib, json
from pathlib import Path
p=Path('/home/qian-qi/hepta-cell-fcf2-reader-affine-diagnostic-result-20261225-v2/READER_AFFINE_T1_DIAGNOSTIC.json')
b=p.read_bytes();assert len(b)==3668894 and hashlib.sha256(b).hexdigest()=='d4d854a69dd0f4234116055f8c5a35f4c02b26e8905a22b80b250150d96d1804'
d=json.loads(b)
def display(v):
    if isinstance(v,dict):
        if 'approximate_float_not_exact_bound' in v:return v['approximate_float_not_exact_bound']
        return {k:display(x) for k,x in v.items()}
    if isinstance(v,list):return [display(x) for x in v]
    return v
out={k:d[k] for k in ('status','actual_native_rows_checked','actual_causal_weights_compared','new_science_calls','engineering_cost_separate_from_original_science')}
out.update(original={'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},numeric_display_only=display(d['numerical_diagnostics']),original_read_inventory_count=len(d['original_read_inventory']),originals_modified=False)
print(json.dumps(out,sort_keys=True))
