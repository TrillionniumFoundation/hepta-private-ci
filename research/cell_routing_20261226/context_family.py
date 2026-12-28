"""Distinguish two families of normalized positional operations from visible labels."""
from dataclasses import dataclass
from itertools import product
from random import Random

from context_active import Mismatch,complete,panel
from context_reference import Context
from context_tree import require

D=4096
S=(0,1567,2896,3784,4096,3784,2896,1567,0,-1567,-2896,-3784,-4096,-3784,-2896,-1567)


def quadrant(v,j):
    i=j*(16//v)
    return S[(i+4)%16],S[i]


def row(v,j,role):
    c,s=quadrant(v,j)
    return ((c,s,s,c),(c,-c,s,s),(c,s,c,s))[role]


@dataclass(frozen=True)
class Cyclic:
    left: tuple
    right: tuple
    order: tuple

    def __call__(self,p,q):
        return self.order[(self.left[p]+self.right[q])%len(self.order)]

    def model(self):
        v=len(self.order)
        index=tuple(self.order.index(i) for i in range(v))
        w=tuple(z/D for h,labels in enumerate((self.left,index,self.right))
                for i in labels for z in row(v,i,h))
        return Context(v,4,w)


def generator(origin,diagonal):
    v=len(diagonal)
    for x in sorted(diagonal):
        if x==origin:
            continue
        y=x
        order=1
        while order<v and y!=origin:
            y=diagonal[y]
            order*=2
        if y==origin and order==v:
            return x
    raise Mismatch("no full cycle")


def cycle(margins,columns,diagonal,sample):
    v=len(margins)
    order=[margins[0],generator(margins[0],diagonal)]
    pos=columns.index(order[1])
    for k in range(2,v):
        if k%2==0:
            t=diagonal[order[k//2]]
        elif k+1==v:
            t=next(a for a in range(v) if a not in order)
        else:
            t=sample(pos,margins.index(order[-1]))
        if t in order:
            raise Mismatch("repeated position")
        order.append(t)
    index={t:i for i,t in enumerate(order)}
    return Cyclic(tuple(index[x] for x in columns),tuple(index[x] for x in margins),tuple(order))


def cap(v):
    require(type(v) is int and v in (4,8,16),"alphabet")
    return max(4*v-4-(v.bit_length()-1),3*v-2+v//2-2)


def infer_family(v,ask):
    bound=cap(v)
    seen={}

    def sample(i,j):
        if (i,j) in seen:
            return seen[i,j]
        require(len(seen)<bound and 0<=i<v and 0<=j<v,"budget or index")
        y=ask(i,j)
        require(type(y) is int and 0<=y<v,"symbol")
        seen[i,j]=y
        return y

    top=tuple(sample(0,j) for j in range(v))
    side=tuple(sample(i,0) for i in range(v))
    if len(set(top))!=v or len(set(side))!=v:
        return None,seen,"nonbijective margins"
    origin=top[0]
    diag={x:sample(side.index(x),top.index(x)) for x in range(v)}
    try:
        if set(diag.values())=={origin}:
            model=complete(top,side,sample)
            kind="elementary"
        else:
            model=cycle(top,side,diag,sample)
            kind="cyclic"
        if any(model(*k)!=t for k,t in seen.items()):
            raise Mismatch("replay")
    except Mismatch as e:
        return None,seen,str(e)
    return model,seen,kind


def tasks(v,index):
    tables=panel(v,index)
    rng=Random(52873000+1000*v+index)

    def perm():
        x=list(range(v))
        rng.shuffle(x)
        return x

    for name in ("dihedral","product"):
        a,b,c=perm(),perm(),perm()
        z={}
        for p,q in product(range(v),repeat=2):
            x,j=divmod(a[p],2)
            y,k=divmod(b[q],2)
            sign=-1 if name=="dihedral" and j else 1
            z[p,q]=c[2*((x+sign*y)%(v//2))+(j+k)%2]
        tables[name]=z
    return tables
