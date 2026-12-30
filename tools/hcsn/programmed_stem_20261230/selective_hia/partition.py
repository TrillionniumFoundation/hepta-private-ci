"""Partition distinct public-panel gate inputs into bounded HIA test workloads."""
from pathlib import Path
import json,sys
import numpy as np
from replay import cases,require,hashlib


def workloads(rows):
    require(rows.shape==(10200,6),'frozen panels')
    require(hashlib.sha256(rows.tobytes()).hexdigest()=='e7eb2a1be279e543919bfbebff611805d1bbc90edf25e9462e4e071487e56d13','order')
    unique,idx,counts=np.unique(rows[:,:5],axis=0,return_index=True,return_counts=True)
    require(len(unique)==3391,'unique')
    for ids in np.array_split(np.arange(len(idx)),7):
        group=rows[idx[ids]].tolist()
        e=[dict(function='protect',arguments=r[:5],expected=dict(status='returned',values=[r[5]]))
           for r in group]
        raw=json.dumps(dict(schema='hepta.hia.agent.workload.v1',cases=e,warmup_iterations=0,
                            repetitions=1),separators=(',',':'))
        require(len(raw)<=65536 and len(e)<=512,'schema')
        yield raw,dict(cases=len(e),total=int(counts[ids].sum()),sha256=hashlib.sha256(raw.encode()).hexdigest())


if __name__=='__main__':
    rows=cases(Path(sys.argv[1]),Path(sys.argv[2]))
    results=[]
    for i,(raw,summary) in enumerate(workloads(rows)):
        if len(sys.argv)==4:
            directory=Path(sys.argv[3])
            directory.mkdir(exist_ok=True)
            with (directory/('case'+str(i)+'.json')).open('x') as w:
                w.write(raw)
        results.append(summary)
    print(json.dumps(results,sort_keys=True,indent=2))
