"""Independent test decoder via anonymous set membership cells. No original positions."""
from itertools import combinations
from math import prod

from stream_owner import require
from ..student_teacher_sufficient import records as x


def decode(task,raw):
    require(type(raw) is bytes and len(raw)==9,"length")
    v = int.from_bytes(raw,"big")
    widths = [688,3,11,512]+[17]*4+[257]*4
    require(v<prod(widths),"large word")
    fields = [v//prod(widths[i+1:])%k for i,k in enumerate(widths)]
    state,kind,first,pattern = fields[:4]
    iu,im,jm,lu,il,jl,iy,jy,ly = [bool(pattern & (2**i)) for i in range(9)]
    def cells(values):
        n,u,m,f = values
        return {(False,False):n-u-m+f,(True,False):u-f,(False,True):m-f,(True,True):f}
    counts,targets = cells(fields[8:]),cells(fields[4:8])
    n,u,m,_ = fields[8:]
    atoms = {}
    def token(name,unread,mentioned,hit,alias=None):
        key = unread,mentioned
        if alias is not None:
            require(atoms[alias]==(key,hit),"alias")
            return alias
        counts[key] -= 1
        targets[key] -= int(hit)
        atoms[name] = key,hit
        return name
    a = {token("a",iu,im,iy)} if n else set()
    b = {token("b",True,jm,jy,"a" if iu else None)} if u else set()
    last = "a" if il else ("b" if jl else None)
    h = {token("h",lu,True,ly,last)} if m else set()
    for group,count in counts.items():
        require(0<=targets[group]<=count,"membership counts")
        for j in range(count):
            atoms[len(atoms)] = group,j<targets[group]
    whole = set(atoms)
    unread = {a for a,(k,_) in atoms.items() if k[0]}
    mentioned = {a for a,(k,_) in atoms.items() if k[1]}
    fresh = unread & mentioned
    opts = [set(),whole,unread,mentioned,fresh,fresh or unread,a,b,h,fresh or b]
    goal = {a for a,(_,hit) in atoms.items() if hit}
    while len(goal)<kind:
        goal.add(("unlisted",len(goal)))
    if first==10 and goal in opts:
        goal.add(("unlisted",len(goal)))
    require(min(2,len(goal))==kind and len(goal)<=16 and
            (opts.index(goal) if goal in opts else 10)==first,"target")
    scores = [x.r.errors(opt,goal) for opt in opts]
    relation = 0
    for j,(left,right) in enumerate(combinations(opts,2)):
        relation += (int(left>=right)+2*int(right>=left))*4**j
    return x.Fact(task,state,kind,tuple(item[0] for item in scores),tuple(map(len,opts)),
                  sum(2**i for i,opt in enumerate(opts) if opt==goal),relation)
