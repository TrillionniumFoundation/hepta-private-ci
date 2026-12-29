"""Compare the independent F32 stream with the shipped CPU reader, without a device."""
import argparse
import json
from pathlib import Path
import numpy as np

from tools.hcsn.standalone_20261228 import hcsn
if __package__:
    from .independent import (FROZEN,LEXICON,SIZES,Reader,checked,decisions,digest,evaluate,inputs,
                              reference_levels,require,vocabulary)
else:
    from independent import (FROZEN,LEXICON,SIZES,Reader,checked,decisions,digest,evaluate,inputs,
                             reference_levels,require,vocabulary)


def reconcile(repo,models,drives,supplement,size):
    info = repo/'research'/'hcsn_brier_guard_20261228'/'reserve'/'panel.json'
    x,_,_ = inputs(json.loads(checked(info,FROZEN)))
    source = repo/'tools'/'hcsn'/'semantic_stem_20261228'/'lexicon.py'
    names,values,labels = vocabulary(checked(source,LEXICON))
    reader = Reader(models,drives,size,names,values)
    independent = evaluate(reader,x)
    reader.facts()
    model = hcsn.Model(models,supplement,size,'first')
    hidden,heads,states = model.forward(x)
    obs,semantic = model.decode(np.arange(733))
    actual = dict(**heads,h=hidden,state=states,codes=obs)
    require(np.array_equal(semantic,values),'semantic target')
    require(set(actual)==set(independent),'coverage')
    gaps = {}
    for key,a in actual.items():
        b = independent[key]
        require(a.shape==b.shape and a.dtype==b.dtype==np.float32,'F32 comparison')
        diff = np.abs(a.astype(float)-b.astype(float))
        require(np.max(diff)<=1.e-4,'reference discrepancy')
        gaps[key] = dict(n=diff.size,peak=float(np.max(diff)),mean=float(np.mean(diff)))
    actions,margins = decisions(actual,x)
    expected,_ = decisions(independent,x)
    require(np.array_equal(actions,expected),'decision difference')
    require(np.array_equal(np.argmin(abs(independent['codes'][...,None]-reference_levels()),axis=-1),
                           labels),'decoded field')
    return dict(size=size,errors=gaps,action_hash=digest(actions),semantic_hash=digest(semantic),
                cpu_gap_min=min(g for g in margins if g is not None),cpu_action_gaps=margins)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ('repo','models','drives','supplement'):
        p.add_argument(name,type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    a = p.parse_args()
    for k in a.sizes:
        print(json.dumps(reconcile(a.repo,a.models,a.drives,a.supplement,k),
                         sort_keys=True,allow_nan=False),flush=True)
