"""Decode from a damaged archive, one known input and integer moment readings."""
from support import *
from inverse import coordinates

MASKS=np.array([0,1<<48,1<<63,(1<<63)|(1<<48)],dtype=np.uint64)
LIMIT=56


def grid(x,b):return np.rint(np.asarray(x)*2.**b).astype(np.int64)


def orbit(parameters):return parameters.view(np.uint64)&~MASKS[3]


def apply(source,ids,n):
    for j,k in enumerate(ids):
        source[k]=(source[k]&~MASKS[3])|MASKS[(n>>(2*j))&3]


def initial(exe,damaged):
    raw=subprocess.check_output([str(exe),'init'],input=damaged)
    return np.frombuffer(raw,'<f8').reshape(8,4)


def closest(row,v,b,width=1):
    return np.flatnonzero(abs(grid(row,b)-v)<=width)


def solve_initial(table,damaged,y,b):
    trial=front(damaged).view(np.uint64)
    for j,(choices,target)in enumerate(zip(table,y,strict=True)):
        ids=closest(choices,target,b)
        if len(ids)!=1:return None
        apply(trial,[68+j],int(ids[0]))
    return replace(damaged,trial.view(np.float64))


class Catalogue:
    """All rows are canonicalized by the fault orbit; no clean weights read."""
    def __init__(self,exe,damaged,x,log,b):
        self.initial=initial(exe,damaged)
        masked=solve_initial(self.initial,damaged,log[0],b)
        if masked is None:raise ValueError('initial orbit unresolved')
        self.known_start=masked[198+68*8:806]
        self.canonical=orbit(front(damaged))
        raw=subprocess.check_output([str(exe),'rows'],input=masked+x.astype('<f8').tobytes())
        values=np.frombuffer(raw,'<f8')
        n=[4**len(coordinates(c))for c in range(8)]
        assert len(values)==sum(n)
        self.rows=np.split(values,np.cumsum(n)[:-1])

    def solve(self,damaged,log,b):
        if not np.array_equal(self.canonical,orbit(front(damaged))):return None
        candidate=solve_initial(self.initial,damaged,log[0],b)
        if candidate is None or candidate[198+68*8:806]!=self.known_start:return None
        target=front(candidate).view(np.uint64)
        for c,row in enumerate(self.rows):
            idx=closest(row,log[1,c],b)
            if len(idx)!=1:return None
            apply(target,coordinates(c),int(idx[0]))
        return replace(candidate,target.view(np.float64))


def required(row,value):
    # Some reference candidate must be present. At the critical bit the
    # reference code is more than two units from every other candidate.
    def enough(b):return len(closest(row,grid(value,b),b,2))==1
    assert enough(LIMIT) and not enough(0)
    low,high=0,LIMIT
    while high-low>1:
        k=(low+high)//2
        if enough(k):high=k
        else:low=k
    return high


def diagnose(t,m):
    init=[required(row,m[0,c])for c,row in enumerate(t.initial)]
    row=[required(values,m[1,c])for c,values in enumerate(t.rows)]
    assert max(init)<max(row)
    return init,row
