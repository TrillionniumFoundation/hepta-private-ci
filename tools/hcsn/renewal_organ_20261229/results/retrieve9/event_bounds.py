"""Report competing boundary witnesses. This function does not modify any ranking."""
import numpy as np
from event_retrieve import check

def intervals(events,start,end,strong):
    """One result tuple per clip. Empty tuple means no high-margin event witness.
    At most one one-frame interruption is hypothesized across BOTH outer events.
    Always include the uninterrupted interpretation for strong rows.
    """
    a,p=events.data
    check(len(start)==len(end)==len(strong)==len(p)-1)
    result=[]
    for i,(l,r,accept) in enumerate(zip(start,end,strong)):
        if not accept:
            result.append(())
            continue
        t=slice(p[i],p[i+1])
        x=a[t].astype('f8')
        s=events.start[t];e=events.end[t]
        first=int(np.searchsorted(s,l));last=int(np.searchsorted(e,r))
        check(first<=last<len(s) and s[first]==l and e[last]==r)
        options=[(int(l),int(r))]
        if first>=2 and e[first-1]-s[first-1]==1 and x[first]@x[first-2]>=.96:
            options.append((int(s[first-2]),int(r)))
        if last+2<len(s) and e[last+1]-s[last+1]==1 and x[last]@x[last+2]>=.96:
            options.append((int(l),int(e[last+2])))
        result.append(tuple(options))
    return result
