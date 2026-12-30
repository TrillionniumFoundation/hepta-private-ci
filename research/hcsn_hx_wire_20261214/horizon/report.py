from pathlib import Path
import json
import numpy as np
from learn import MODES
from summary import summarize
def summary():
    out={}
    for name in ('digits','audio'):
        r=[json.loads(x) for x in Path(name+'.jsonl').read_text().splitlines()]
        assert all(row['disagreements']==0 and row['data']==name for row in r)
        rows={k:[row for row in r if row['mode']==k] for k in MODES}
        assert all([v['seed'] for v in w]==[13,41,97,211,373] for w in rows.values())
        result=summarize({k:[x['test'] for x in w] for k,w in rows.items()},name,'fixed')
        for k,w in rows.items():
            m=np.array([v['m'] for v in w])
            result[k].update(mean_m=m.mean(),min_m=m.min(),max_m=m.max(),gain=np.mean([v["gain"] for v in w]),
                             freq=np.mean([v["crossings"] for v in w]),params=w[0]['params'],
                             exact=max(v["exact_max"] for v in w))
        out[name]=result
    return out
if __name__=='__main__':
    print(json.dumps(summary(),indent=2,allow_nan=False))
