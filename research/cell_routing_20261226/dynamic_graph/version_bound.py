"""Exact path mass and persistent disturbance for acyclic message versions."""
from dataclasses import dataclass
from fractions import Fraction as F


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def nonnegative(x):
    require(type(x) in (int,F) and x>=0,"use nonnegative exact values")
    return F(x)


@dataclass(frozen=True)
class Label:
    mass:F
    disturbance:F

    def bound(self,initial):
        return self.mass*nonnegative(initial)+self.disturbance


def compose(parents,noise=0,radius=None):
    """parents holds (coefficient, immutable label). Keep all occurrences."""
    noise=nonnegative(noise)
    h=total=F(0)
    c=noise
    for value,entry in parents:
        a=nonnegative(value)
        require(type(entry) is Label and nonnegative(entry.mass)>=0 and
                nonnegative(entry.disturbance)>=0,"parent")
        total+=a
        h+=a*entry.mass
        c+=a*entry.disturbance
    if radius is not None:
        r=nonnegative(radius)
        require(total<=1 and noise<=(1-total)*r,"row allowance")
        require(h<=1 and c<=(1-h)*r,"output allowance")
    return Label(h,c)


class Tape:
    """All dependencies point backward. Never infer absence of provenance from zero gain."""
    def __init__(self,radius=None):
        self.radius=None if radius is None else nonnegative(radius)
        self.values=[]
        self.parents=[]
        self.children=[]
        self.removed=set()

    def get(self,v):
        require(type(v) is int and 0<=v<len(self.values) and v not in self.removed,"inactive parent")
        return self.values[v]

    def _put(self,label,pred):
        index=len(self.values)
        for p in pred:
            self.children[p].add(index)
        self.values.append(label)
        self.parents.append(tuple(pred))
        self.children.append(set())
        return index

    def root(self):
        return self._put(Label(F(1),F(0)),())

    def add(self,edges,noise=0):
        edges=tuple(edges)
        label=compose(((w,self.get(v)) for v,w in edges),noise,self.radius)
        return self._put(label,[p for p,_ in edges])

    def copy(self,v):
        return self.add([(v,1)])

    def retire(self,v):
        """Invalidate recorded descendants. The caller must regenerate affected active outputs."""
        self.get(v)
        pending=[v]
        bad=set()
        while pending:
            u=pending.pop()
            if u in bad or u in self.removed:
                continue
            bad.add(u)
            pending.extend(self.children[u])
        self.removed.update(bad)
        return bad


def examples():
    tape=Tape(0)
    root=tape.root()
    x=y=root
    track=[]
    for t in range(1,81):
        x=tape.add([(x,F(1,2)),(root,F(1,2**(t+1)))])
        y=tape.add([(y,F(1,2))])
        clone=tape.copy(root)
        require(tape.get(x).mass==(F(1)+F(t,2))/2**t,"short path")
        require(tape.get(clone).mass==1,"unrefreshed")
        require(tape.get(y).mass==F(1,2**t),"exact")
        if t in (1,2,4,10,20,40,80):
            track.append([t,*[str(tape.get(z).mass) for z in (x,y,clone)]])
    count=len(tape.retire(root))
    return {"growth":track,"invalidated":count}


if __name__=="__main__":
    import json
    print(json.dumps(examples(),sort_keys=True))
