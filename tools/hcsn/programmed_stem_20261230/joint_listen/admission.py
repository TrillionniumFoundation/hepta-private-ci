"""Post-hoc decision audit. This code does not change deployed gates."""
from pathlib import Path
import json,sys
import numpy as np
import assess
from waveform import need

def table(y,d):
    cells=np.zeros((10,11),dtype=np.int64)
    np.add.at(cells,(y,np.where(d>=0,d,10)),1)
    good=int((y==d).sum())
    bad=int(((y!=d)&(d>=0)).sum())
    return dict(correct=good,wrong=bad,refused=len(y)-good-bad,decisions=cells.tolist())


def run(folder):
    a,g,y=assess.gather(folder)
    out={}
    for task in ('clean','noise'):
        d={k:a[task+'_'+k+'__d']for k in ('native','small','old')}
        result={k:table(y,v)for k,v in d.items()}
        result['new_agree']=table(y,np.where(d['native']==d['small'],d['native'],-1))
        result['three_agree']=table(y,np.where((d['native']==d['small'])&(d['small']==d['old']),d['native'],-1))
        out[task]=result
    return out


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
