"""Optional second implementation. No model calls or book content required."""
from pathlib import Path
import numpy as np
import json
import runpy

m=runpy.run_path(str(Path(__file__).with_name("verify438.py")))
check=m["need"]
recorder=runpy.run_path(str(Path(__file__).with_name("trace438.py")))["ObservedStarts"]
summaries=[]
for seed,w,steps,period in m["ARM"]:
    rng=np.random.default_rng(seed+100000)
    start=rng.bit_generator.state
    check(start['bit_generator']=='PCG64',"known variant")
    s=start['state']
    check((s['state'],s['inc'])==m["init"](seed+100000),"seeded PCG state")
    n=np.array(m["LENGTHS"][:8],dtype=np.int64)
    ends=(n-64).cumsum()
    x=np.stack([rng.integers(int(ends[-1]),size=8) for _ in range(steps)]).ravel()
    check(x.tolist()==m['schedule'](seed,steps),"full draw tape")
    chapters=np.searchsorted(ends,x,side='right')
    offsets=x-np.r_[0,ends[:-1]][chapters]
    y=offsets[:,None]+np.arange(64)[None,:]+np.r_[0,(n-1).cumsum()[:-1]][chapters,None]
    counts=np.bincount(y.ravel(),minlength=int((n-1).sum()))
    row,_=m['support'](x.tolist())
    check(np.bincount(counts).tolist()==row["visit_histogram"],'second accounting')
    other=np.random.default_rng(seed+100000)
    probe=recorder(other,seed,steps)
    y=np.stack([probe.integers(int(ends[-1]),size=8) for _ in range(steps)]).ravel()
    obs=probe.finish()
    check(rng.bit_generator.state==other.bit_generator.state and y.tolist()==x.tolist(),"recorder advancement")
    check(obs['starts']==row['starts'] and obs['visits']==row['visit_histogram'] and
          obs['same_sequence_as_reference'],"recorder summary")
    summaries.append(dict(seed=seed,width=w,draws=len(x),hash=row['starts'],seed_state_matches=True,
                          recorder_state_and_draws_equal=True,all_positions_match=True,exposure_histogram_matches=True))
print(json.dumps(dict(numpy=np.__version__,checks=summaries),sort_keys=True,indent=2))
