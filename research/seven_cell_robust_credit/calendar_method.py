"""An inherited update rule re-fits a fresh ranking on prior years. No current outcomes."""
from collections import defaultdict
from hashlib import sha256

import numpy as np

from calendar_numeric import MAX,SHIFT,SUB
from day_transfer import WIDTH,context,moments
from deferred_check import wire
from grow_stage import delta,encoded,features,present,start
from scale_audit import check
from settle_split_check import digest


PATHS = ("H","E","B","random")
ANCHOR = (0,35,512,0,1)
FIXED = {"F":(0,35,512,2,1),"R":(1,35,32,1,1),"N":(1,35,32,4,1)}
STATIC = ("X","A16","M4","M8","boost")
FIRST = (*FIXED.values(),(0,17,512,1,1),(1,35,512,2,1))
RIDGE = (32,512,8192)
REPLAY = (0,1,4)
BETA = 2**18
VALUE = 1024
check(VALUE*BETA==4096*SUB)


def valid(code):
    focus,width,ridge,gain,replay = code
    check(all(type(x) is int for x in code))
    check(focus in (0,1) and width in WIDTH and ridge in RIDGE and gain in range(9)
          and replay in REPLAY and (gain or tuple(code)==ANCHOR))
    return tuple(code)


def mutate(code):
    f,w,r,g,p = valid(code)
    if not g:
        return [ANCHOR,*FIRST]
    # Change the update size, selected examples, model width, penalty or source weight.
    def cycle(grid,a):
        return grid[(grid.index(a)+1)%len(grid)]
    strength = g+1 if g<8 else 4
    out = [tuple(code),(f,w,r,strength,p),(1-f,w,r,g,p),
           (f,cycle(WIDTH,w),r,g,p),(f,w,cycle(RIDGE,r),g,p),
           (f,w,r,g,cycle(REPLAY,p))]
    check(len(set(out))==6)
    return list(map(valid,out))


def fit(code,memory):
    f,w,r,g,p = valid(code)
    gram = memory[0][f]+p*memory[1][f]
    beta = np.linalg.solve(gram[:w,:w]+r*np.eye(w),gram[:w,-1])
    check(np.isfinite(beta).all())
    b = np.rint(np.clip(beta,-16,16)*BETA).astype(np.int64)
    return np.pad(b,(0,WIDTH[-1]-w))


def pack(req,api):
    d,anchor,x,scale = context(req)
    check(np.isfinite(x).all() and np.max(np.abs(x))<=4000000)
    table = np.rint(x*VALUE).astype(np.int64)
    verify = present(req,0,api)
    original = np.array([min(MAX,r+dev//8) for day in verify for _,_,r,dev in day])
    check(np.array_equal(original,anchor))
    return (d,anchor,table)


def allocation(days,scores):
    out = []
    for _,idx in days:
        out.extend(sorted(idx,key=lambda i:(-int(scores[i]),i))[:len(idx)//4])
    return sorted(out)


def rank(code,b,prepared,api):
    days,anchor,table = prepared
    raw = table@b
    encoded_delta = np.clip(raw,-SHIFT,SHIFT)+SHIFT
    scores = [api("adjust",int(x),int(d),code[3]) for x,d in zip(anchor,encoded_delta,strict=True)]
    return allocation(days,scores)


def candidates(programs,memory,prepared,api):
    rec,elapsed,actions = {},{},{}
    for name,code in programs.items():
        then = start()
        b = fit(code,memory)
        raw = {k:rank(code,b,v,api) for k,v in sorted(prepared.items())}
        elapsed[name] = delta(then)
        rec[name] = dict(code=list(code),model=digest(wire(b.tolist())),positions=digest(wire(raw)))
        actions[name] = raw
    return rec,elapsed,actions


def static(req,cut,tree,days,api):
    info = present(req,cut,api)
    a16 = [r for day in info for _,_,r,_ in day]
    dev = [z for day in info for _,_,_,z in day]
    x = [q for _,q in req]
    p = dict(X=x,A16=a16,boost=encoded(tree,features(info,req)))
    for k,t in (("M8",8),("M4",4)):
        p[k] = [min(MAX,u+w//t) for u,w in zip(a16,dev,strict=True)]
    return {key:allocation(days,score) for key,score in p.items()}


def loss(obs,actions):
    paid = set(actions)
    return sum(20 if j in paid else x for j,x in enumerate(obs))


def pick_b(actions,values):
    scores = [sum(loss(y,actions["B"+str(i)][k]) for k,y in values.items()) for i in range(6)]
    return dict(loss=scores,best=scores.index(min(scores)))


def pick_random(year):
    return 1+int(sha256(wire(["calendar-f6484b50-random",year])).hexdigest(),16)%5


def menus(incoming):
    out = {line+str(i):v for line in PATHS for i,v in enumerate(mutate(incoming[line]))}
    out.update({k:incoming[k] for k in ("parent","local","frozen")})
    out.update(FIXED)
    out["anchor"] = ANCHOR
    return out
