"""Post-training-diagnostic control. Restrict memory to '?' gaps.
No external reads. local is always the base and can be restored by omission.
"""
from process_place import predict as base
MODES=("local","bounded","own","swapped","strict","relay","shift")
def predict(row,mode='bounded'):
    if mode not in MODES: raise ValueError("side mode")
    anchor=base(row,'local')
    if mode=='local':return anchor
    m={'own':'memory','swapped':'swap','strict':'strict','relay':'transfer'}.get(mode,'linked')
    other=base(row,m)
    # Preserve explicit absence and literal locations. Also preserve initial
    # state. No reference or gold action used. t-1 is the time-shift control.
    for j,track in enumerate(anchor):
        for t,y in enumerate(track):
            if t and y=='?':
                q=other[j][t-int(mode=='shift')]
                if q not in ('?','-'):track[t]=q
    return anchor
