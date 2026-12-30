"""Necessary queue conditions under an explicitly fixed-prefix accounting model."""
from collections import Counter
from pathlib import Path
import json,sys

PARTS={
 'install':('event_received','installed'),
 'native_boot':('neuron_open','neuron_bootstrapped'),
 'owner':('owner_start','owner_done'),
 'lease_open':('owner_done','opened'),
 'grant':('opened','grant')
}
LIMIT=1_000_000

def bound(rows):
    failed=[r for r in rows if r['output'].get('calls',0)==0 and
            r['output'].get('error') in ('queue_expired','expired')]
    marks=[]
    for r in failed:
        t=r['output'].get('timing',{})
        intervals=[]
        for k,(a,b) in PARTS.items():
            if a in t and b in t:
                assert t[b]>=t[a]
                intervals.append((t[a],t[b],k))
        intervals.sort()
        assert all(u[1]<=v[0] for u,v in zip(intervals,intervals[1:]))
        # Use the last completed measurement before refusal, excluding time
        # spent constructing the refusal or returning it over IPC.
        floor=max((b for a,b,k in intervals),default=0)
        first=next((k for a,b,k in intervals if b>LIMIT),'unresolved')
        marks.append((floor,{k:b-a for a,b,k in intervals},first))
    candidates={k:[k] for k in PARTS}
    candidates.update(install_boot=['install','native_boot'],startup=['install','native_boot','lease_open'],
                      startup_owner=['install','native_boot','lease_open','owner'])
    output={}
    for k,names in candidates.items():
        impossible=sum(floor-sum(d.get(name,0) for name in names)>LIMIT for floor,d,_ in marks)
        output[k]=dict(still_over_queue=impossible,optimistic_extra_candidates_at_most=len(failed)-impossible)
    return dict(inputs=len(rows),failed_pre_forward=len(failed),
        first_overrun_marker=Counter(k for _,_,k in marks),zeroing_observed_intervals=output)

if __name__=='__main__':
    rows=json.loads(Path(sys.argv[1]).read_text())['rows']
    print(json.dumps({k:bound([r for r in rows if k=='all' or r['arm']==k])
         for k in ('cell','neuron','all')},sort_keys=True,indent=2))
