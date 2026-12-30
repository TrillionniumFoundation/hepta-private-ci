"""Synthetic only. No parsing, data downloads or model predictions."""
from random import Random
if __package__:
    from . import typed_clock as c
else:
    import typed_clock as c


def quotient():
    for j,v in enumerate(c.CAP):
        u=(j//3)*3
        options=[c.IDLE,(c.DROP,j,0,0),(c.CLEAR,u,0,0),(c.RESET,0,0,0),(c.GET,j,0,0),
                 (c.NO,j,0,0)]+[(op,j,x,0) for op in (c.PUT,c.ECHO) for x in (v,1)]
        options+=[(c.ASK,j,0,t) for t in range(1,4)]
        options+=[(c.YES,j,x,t) for t in range(1,4) for x in (0,v,1)]
        for status in (-1,0,1,2,3):
            for target in options:
                yield [(c.PUT,j,v,0) if status>=0 else c.IDLE,
                       (c.ASK,j,0,status) if status>0 else c.IDLE,
                       target,(c.GET,j,0,0),*[(c.YES,j,0,t) for t in (1,2,3)],(c.GET,j,0,0)]


def hazards():
    for j,v in enumerate(c.CAP):
        k=(j+3)%6
        r=j//3*3
        l=r+(j+1)%3
        put=(c.PUT,j,v,0)
        change=(c.ECHO,j,1,0)
        ask=(c.ASK,j,0,2)
        yes=(c.YES,j,0,2)
        get=(c.GET,j,0,0)
        other=(c.PUT,k,1,0)
        readother=(c.GET,k,0,0)
        active=[put,ask]
        long=[c.IDLE]*45
        cases={
            "delay":active+long+[get,yes,yes],
            "cross":active+[other,(c.ASK,k,0,2),get,yes,readother,(c.YES,k,0,2)],
            "source_drop":active+[other,(c.CLEAR,r,0,0),get,yes,readother],
            "selective":active+[(c.PUT,l,1,0),(c.DROP,l,0,0),yes,get,(c.GET,l,0,0)],
            "replace":active+[change,yes,get,ask,yes,yes],
            "same_restate":active+[(c.ECHO,j,v,0),yes,get,ask,yes,yes],
            "wrong_restate":active+[(c.YES,j,1,2),yes,get,ask,(c.YES,j,v,2)],
            "stale_ticket":active+[(c.ASK,j,0,3),yes,(c.YES,j,0,3),get],
            "reset":active+[other,(c.RESET,0,0,0),yes,get,readother],
            "saturation":[put]+[ask]*16+[yes,yes,yes,get],
            "old_content":[put]*16+[change,get,ask,yes,get],
            "replay":active+[yes,(c.RESET,0,0,0),change,ask,yes,yes],
            "stale_within_window":active+long+[other,ask,yes,get],
            "decline":active+[(c.NO,j,0,0),yes,ask,yes,get],
            "drop_and_reuse":active+[(c.DROP,j,0,0),put,yes,get],
            "armed_on_empty":[ask,put,yes,ask,yes,yes],
        }
        for name,row in cases.items():
            yield name,row+[c.IDLE]*(64-len(row))


def mixed():
    rnd=Random(3204851)
    for _ in range(8):
        batch=[]
        for _ in range(192):
            op=rnd.choice([0,1,1,1,2,3,4,5,6,6,7,7,8,8,9])
            j=rnd.randrange(6)
            j=0 if op in (0,5) else (j//3)*3 if op==4 else j
            v=rnd.randrange(1,c.CAP[j]+1) if op in (1,2) or op==8 and rnd.randrange(2) else 0
            t=rnd.randrange(1,4) if op in (7,8) else 0
            batch.append((op,j,v,t))
        yield batch


def endpoints():
    for j in (0,5):
        k=(j+3)%6
        v=c.CAP[j]
        opening=[(c.PUT,j,v,0),(c.ASK,j,0,1)]
        filler=[(c.PUT,k,1,0),(c.ASK,k,0,3),(c.YES,k,0,3),(c.DROP,k,0,0),c.IDLE]
        ending=[(c.GET,j,0,0),(c.YES,j,v,1),(c.YES,j,v,1),(c.GET,j,0,0)]
        yield opening+filler*818+ending


def groups():
    names,stress=zip(*hazards(),strict=True)
    return dict(quotient=list(quotient()),hazards=list(stress),mixed=list(mixed()),
                endpoints=list(endpoints())),list(names)


def invalid():
    for row in [(-1,0,*c.IDLE),(c.COUNT,0,*c.IDLE),(0,-1,*c.IDLE),(0,1<<18,*c.IDLE)]:
        yield row
    for event in [(-1,0,0,0),(10,0,0,0),(1,6,1,0),(1,-1,1,0),(1,0,1441,0),
                  (1,1,65,0),(1,2,9,0),(1,5,0,0),(2,1,0,0),(6,0,1,0),(7,2,0,0),
                  (8,2,0,4),(8,1,-1,1),(4,1,0,0),(5,2,0,0),(3,3,0,1),(7,0,1,3)]:
        yield (0,0,*event)
