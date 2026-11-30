"""Aggregate final-label inversion across seeds and paired official held subjects."""
from pathlib import Path
import json
import sys
import numpy as np

def summary(out):
    seeds=[38071,38113,38287];panels=[np.load(out/f'{s}.pred.npz') for s in seeds]
    dev=[json.loads((out/f'{s}.dev.json').read_bytes()) for s in seeds]
    y=panels[0]['y'];subjects=panels[0]['subject']
    for p in panels:assert np.array_equal(y,p['y']) and np.array_equal(subjects,p['subject'])
    names=[k for k in panels[0] if k not in ('y','subject')]
    correct={k:np.mean([p[k]==y for p in panels],axis=0) for k in names}
    person,grp=np.unique(subjects,return_inverse=True);n=np.bincount(grp)
    ids=np.random.default_rng(81306).integers(len(n),size=(10000,len(n)))
    results={}
    for k,c in correct.items():
        d=correct['finance_direct']-c;sums=np.bincount(grp,weights=d)
        ci=np.quantile(sums[ids].sum(1)/n[ids].sum(1),[.025,.975])
        results[k]=dict(accuracy=c.mean(),finance_direct_minus_arm=d.mean(),subject_interval=ci.tolist(),
                        selection_seconds=float(np.mean([r['arms'][k]['elapsed_s'] for r in dev])))
    return dict(subjects=person.tolist(),test_samples=len(y),fit_n=dev[0]['fit_n'],dev_n=dev[0]['dev_n'],
        results=results,terminal_target_error=[r['arms']['finance_direct']['prototype_reconstruction_max'] for r in dev],
        protected_edits=[r['arms']['finance_direct']['protected'] for r in dev])

if __name__=='__main__':
    out=Path(sys.argv[1]);(out/'summary.json').write_text(json.dumps(summary(out),indent=2)+'\n')