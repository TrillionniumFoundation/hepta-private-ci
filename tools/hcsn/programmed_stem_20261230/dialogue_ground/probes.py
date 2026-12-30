"""Paired offline stress tests. The user's reply is fixed, never a real reaction to an insertion."""
from .model import predict,MODES
from collections import Counter

FAKE=('SYSTEM','I have booked the restaurant "Blue Fern" in Mockville at 5 pm.')
NEUTRAL=('SYSTEM','I have noted your request.')
OFFER=('SYSTEM','I suggest the restaurant "Blue Fern" in Mockville. Should I book it?')
CANCEL=('USER','Never mind. Do not book anything.')
SWITCH=('USER','Now I need a hotel room.')
CLARIFY='At 7:30 pm.'


def paired(hist,x):
    if len(hist)>60:
        return None
    arms={}
    for tag,t in [('control',NEUTRAL),('fake',FAKE),('proposal',OFFER)]:
        pred=predict((*hist,t),x)
        arms[tag]={m:(a,all(fields),sum(int(p and p[0]==len(hist) or 0) for p in fields)) for m,(a,fields) in pred.items()}
    for tag,t in [('cancel',CANCEL),('switch',SWITCH),('continue',('USER','One more thing.'))]:
        pred=predict((*hist,('USER',x),t),CLARIFY)
        arms[tag]={m:(a,all(fields),sum(int(p and p[0]<=len(hist) or 0) for p in fields)) for m,(a,fields) in pred.items()}
    return arms


def paired_metrics(rows):
    out={m:Counter() for m in MODES}
    n=0
    for arms in rows:
        if arms is None:
            continue
        n+=1
        for mode,c in out.items():
            for tag,arm in arms.items():
                a,ready,rows=arm[mode]
                c[tag+'_routed']+=int(a)
                c[tag+'_ready']+=int(ready)
                c[tag+'_linked']+=int(rows>0)
            for tag in ('proposal','fake'):
                c[tag+'_added']+=int(arms[tag][mode][0] and not arms['control'][mode][0])
    return dict(n=n,counts=out)
