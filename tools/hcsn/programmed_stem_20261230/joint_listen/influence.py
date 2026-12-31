"""Secondary descriptive source sensitivity after the frozen readouts were chosen."""
from pathlib import Path
import json,sys
from collections import Counter
import numpy as np
import assess
from waveform import need,pin


def difference(a,b,group,y):
    x=(a==y).astype(int)-(b==y)
    # Groups are whole 10-way sets, never individual held utterances.
    delta=[int(x[group==g].sum()) for g in np.unique(group)]
    sizes=[int(np.sum(group==g))for g in np.unique(group)]
    total=sum(delta)
    out=dict(net=total,by_digit=np.bincount(y,weights=x,minlength=10).astype(int).tolist(),
             histogram=dict(sorted(Counter(delta).items())))
    if set(sizes)=={10}:
        n=len(delta)
        ordered=np.sort(delta)
        out['source_deletions']={k:[total-int(ordered[n-k:].sum()),total-int(ordered[:k].sum())]
                                 for k in (1,4,8,12)if n>k}
        # First removal budget that can erase a strict lead, counting a tie.
        if total==0:out['first_tie_or_worse']=0
        else:
            oriented=np.sort(np.array(delta)*np.sign(total))[::-1]
            count=np.flatnonzero(np.cumsum(oriented)[:-1]>=abs(total))
            out['first_tie_or_worse']=int(count[0]+1) if len(count)else None
    return out


def check(folder):
    arrays,g,y=assess.gather(folder)
    def label(task,head):return arrays[task+'_'+head+'__z'].argmax(1)
    report={}
    for task in ('clean','noise'):
        table={}
        for k in ['old','plain','reset','no_theta','one_scale','small']:
            table['main_minus_'+k]=difference(label(task,'native'),label(task,k),g,y)
        table['small_minus_old']=difference(label(task,'small'),label(task,'old'),g,y)
        report[task]=table
    report['clean_minus_noise']={k:difference(label('clean',k),label('noise',k),g,y)
                                  for k in ['native','small','old']}
    return report


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
