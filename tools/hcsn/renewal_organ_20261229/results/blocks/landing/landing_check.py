"""Independent small-board exhaustive optimum tests; synthetic coordinates only."""
import sys,math,itertools,json,random
from pathlib import Path
from collections import Counter
from hashlib import sha256
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
from landing_hia import native
import landing as L
def forbidden(board,slot,point,side):
    t=.9*side
    for j,b in enumerate(board):
        if j!=slot and all(abs(a-c)<t for a,c in zip(point,b)):return True
    return False
def naive(board,s,slot,p,bounds):
    best=None
    for q in itertools.product(*(range(lo,hi+1)for lo,hi in bounds)):
        pos=[v/256 for v in q]
        if forbidden(board,slot,pos,s):continue
        dx,dy,dz=[abs(a-b)for a,b in zip(q,p)]
        key=(dx*dx+dy*dy+dz*dz,dy,q[1],dx,q[0],dz,q[2],q)
        best=key if best is None or key<best else best
    return None if best is None else (best[0],best[-1])
def grid(engine):
    rng=random.Random(328156)
    counts=Counter();h=sha256()
    for trial in range(1200):
        m=rng.randrange(2,9)
        slot=rng.randrange(m)
        s=rng.choice([1,1.5,2,2.5,3,3.5,4,4.5])/256/.9
        p=tuple(rng.randint(-5,5)for _ in range(3))
        orig=[0]+[v/256 for v in p];orig[0]=slot
        board=[[rng.randint(-6,6)/256 for _ in range(3)]for _ in range(m)]
        if trial%3:board[(slot+1)%m]=orig[1:]
        bounds=tuple((-rng.randrange(1,4),rng.randrange(1,4))for j in range(3))
        if trial%2==0:bounds=(bounds[0],(0,0),bounds[2])
        actual=naive(board,s,slot,p,bounds)
        packet=L.pack(board,s,slot,p,bounds)
        assert actual==engine(*packet)==L.fallback(*packet)
        counts['axes_sum']+=sum(map(len,packet[1]))
        counts['full_grid_points']+=math.prod(hi-lo+1 for lo,hi in bounds)
        counts['candidate_products']+=math.prod(map(len,packet[1]))
        counts['no_grid']+=actual is None
        counts['instances']+=1
        h.update(str(actual).encode())
        if forbidden(board,slot,orig[1:],s):
            counts['original_collision']+=1
            answer=L.project(board,s,orig,'nearest',engine,bounds)
            if actual is None:assert answer['status']=='no_grid' and answer['cmd']==orig
            else:
                assert answer['d2']==actual[0] and answer['cmd']==[slot]+[x/256 for x in actual[1]]
                second=L.project(board,s,answer['cmd'],'nearest',engine,bounds)
                assert second['status']=='clear' and second['cmd']==answer['cmd']
    assert counts['no_grid']>0
    return dict(counts=counts,signature=h.hexdigest())
def ulps():
    checks=0
    for s in (.1,.1524,.2,.25,1.,math.nextafter(2.,0.)):
        for g in (-4096,-999,-1,0,1,172,4096):
            for sign in (-1,1):
                c=g/256+sign*.9*s
                for b in (math.nextafter(c,-math.inf),c,math.nextafter(c,math.inf)):
                    lo,hi=L.indices(b,-4096,4096,.9*s)
                    expect=[x for x in range(-4096,4097)if abs(b-x/256)<.9*s]
                    assert expect==list(range(lo,hi+1))
                    checks+=len(range(-4096,4097))
    t=.9*.2
    assert not L.collision([[1,0,0],[t,0,0]],.2,[0,0,0,0])
    assert L.collision([[1,0,0],[math.nextafter(t,0),0,0]],.2,[0,0,0,0])
    return checks
def examples(engine):
    board=[[1.,.125,0],[57/256,.125,0]]
    p=[0,0,.125,0];s=.25
    result=L.project(board,s,p,'local',engine)
    assert result==dict(status='fixed',cmd=[0,-1/256,.125,0],d2=1)
    assert L.repair(board,s,p,'tick',engine)==result['cmd']
    counter=[]
    for v in (-s,s):
        truth=[0,.125,v]
        assert not forbidden(board,0,truth,s)
        errors=[math.dist(k[1:],truth)/s for k in (p,result['cmd'])]
        assert errors[0]==1 and errors[1]>1
        counter.append(errors)
    two=[[.8,0,.8],[2/256,0,0],[0,0,2/256]]
    cmd=[0,0,0,0];side=2.5/256/.9
    ans=L.project(two,side,cmd,'nearest',engine)
    assert ans['d2']==2 and ans['cmd']==[0,-1/256,0.,-1/256]
    assert forbidden(two,0,[-1/256,0.,0.],side)
    assert L.project(two,side,cmd,'local',engine)['status']=='over_budget'
    assert L.project(two,side,cmd,'nearest',engine,((0,0),)*3)['status']=='no_grid'
    assert L.project(two,side,[0,0.0001,0,0],'nearest',engine)['status']=='not_q8'
    assert L.project(two,side,cmd,'nearest',lambda *_:(0,(0,0,0)))['status']=='check_failed'
    mirrored=L.project([two[0],two[2],two[1]],side,cmd,'nearest',engine)
    assert mirrored==ans
    edge=L.project([[1,0,0],[16,16,16]],.2,[0,16,16,16],'nearest',engine)
    assert edge['status']=='fixed' and max(edge['cmd'][1:])<=16
    return dict(nonregression_impossible=counter,diagonal=ans,edge=edge)
def check(deps):
    with native(deps)as(info,engine):
        return dict(backend=info,dyadic_comparisons=ulps(),grid=grid(engine),examples=examples(engine),
            source=sha256((HOME/'landing.py').read_bytes()).hexdigest())
if __name__=='__main__':print(json.dumps(check(sys.argv[1]),sort_keys=True,indent=1))

