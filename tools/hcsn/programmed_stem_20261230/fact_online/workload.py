"""Deterministic construction of streams. No public corpora or learned parameters."""
from random import Random
from oracle import active


def stamp(ops):
    import hashlib,json
    return hashlib.sha256(json.dumps(ops,separators=(',',':')).encode()).hexdigest()


def finite():
    pts=[(i%3,i//3) for i in range(6)]
    edges=[(i,d,j) for i,(x,y) in enumerate(pts) for j,(u,v) in enumerate(pts)
           for d,(a,b) in enumerate(((0,1),(1,0))) if (u,v)==(x+a,y+b)]
    assert len(edges)==7
    ops=[]
    prev=0
    for i in range(1<<7):
        m=i^(i>>1)
        if m!=prev:
            k=(m^prev).bit_length()-1
            ops.append(('put',k,*edges[k],None) if m>>k&1 else ('drop',k))
        for k,e in enumerate(edges):
            exists=(m>>k)&1
            ops.extend([('drop',k) if exists else ('put',k,*e,None),('undo',)])
            if exists:
                a,d,b=e
                ops.extend([('put',70+k,b,(d+2)%4,a,None),
                    ('fix',70+k,a,(d+1)%4,b,None),('undo',),('undo',)])
        prev=m
    return ops


def focus():
    # Three boundary regimes, with deliberate clock crossings and superseded timers.
    return [
        ('put',0,0,1,1,None),('put',1,1,0,3,None),('put',2,3,3,2,None),
        ('put',3,0,0,2,8),('put',4,2,2,0,9),
        ('put',5,4,1,5,8),('put',6,6,1,7,None),
        ('fix',0,0,0,1,20),('fix',0,0,1,1,None),('drop',2),('undo',),
        ('tick',8),('tick',9),('undo',),('tick',20),('undo',),
        ('put',8,3,1,4,26),('fix',8,3,1,4,32),('tick',27),('undo',),
        ('put',8,0,0,2,35),('tick',32),('drop',8),('tick',36),('undo',),
        ('put',8,6,1,7,45),('put',9,1,1,6,44),('fix',8,6,0,7,44),
        ('tick',44),('undo',),('tick',45),('tick',46)
    ]


def random_stream(n=12,steps=1100,seed=834271):
    r=Random(seed)
    clock=0
    history=[]
    allowed=0
    events=[]
    for _ in range(steps):
        truth=active(history,clock)
        candidates=[k for k in range(25) if k not in truth]
        names=sorted(truth)
        draw=r.randrange(100)
        if draw<12:
            clock+=1+r.randrange(3)
            e=('tick',clock)
        elif draw<29 and allowed:
            e=('undo',)
            history.pop()
            allowed-=1
        else:
            if names and (draw<47 or not candidates):
                e=('drop',r.choice(names))
            else:
                if names and draw<69:action,k='fix',r.choice(names)
                else:action,k='put',r.choice(candidates)
                if names and r.randrange(4)==0:
                    a,d,b=truth[r.choice(names)][0]
                    if r.randrange(2):a,b,d=b,a,(d+2)%4
                else:
                    a,b=r.sample(range(n),2)
                    d=r.randrange(4)
                e=(action,k,a,d,b,None if r.randrange(3)==0 else clock+1+r.randrange(11))
            history.append(e)
            allowed=min(allowed+1,8)
        events.append(e)
    return events


def long_trace():
    # Length 127 is deliberately beyond any two-step path. A second equal-length
    # trajectory via a different intermediate vertex breaks route uniqueness.
    return ([('put',i,i,1,i+1,None) for i in range(127)]
        +[('put',200,60,1,128,None),('put',201,128,1,62,None),
          ('drop',60),('undo',),('fix',201,128,0,62,4),('tick',4),('undo',),
          ('drop',200),('drop',64),('undo',)])


def timed(case):
    """Identical 64-vertex universe. Initialization is outside the timed interval."""
    base=[('put',8*y+x,8*y+x,1,8*y+x+1,None) for y in range(8) for x in range(7)]
    if case!='rows':
        base.extend(('put',100+y,8*y,0,8*y+8,None) for y in range(7))
    ops=[]
    for i in range(24):
        a=(3*i)%7
        u=8*a+1+(i%5)
        v=8*a+6
        token=1000+2*i
        if case=='duplicates':
            ops.extend([('put',token,u+1,3,u,None),('fix',token,v,1,v+1,None),
                ('drop',token),('undo',),('undo',),('undo',)])
        else:
            # Support insertion modifies reachability in rows and creates a cycle in spine.
            ops.extend([('put',token,u,0,u+8,None),('drop',v),
                ('fix',token,v+1,0,v+9,None),('undo',),('undo',),('undo',)])
    requests=[((i*13+7)%64,(i*31+9)%64) for i in range(len(ops))]
    return base,ops,requests
