"""Order-independent merge across banks. A conflict at a lower priority can be superseded."""
from functools import reduce

KEEP = frozenset({"literal","complete","sentence","quote"})
EMPTY = (0,-1)
CONFLICT = -2


def join(a,b):
    if a[0]!=b[0]:
        return max(a,b,key=lambda item:item[0])
    return a if a==b else (a[0],CONFLICT)


def accept(index,category):
    if category not in KEEP:
        return EMPTY
    if index<0:
        raise ValueError("missing key")
    return (2 if category=="literal" else 1),index


def select(items):
    a = reduce(join,items,EMPTY)
    return a[1] if a[1]>=0 else -1


def global_routes(gates,texts):
    calls = []
    for s in texts:
        out = []
        for i,g in enumerate(gates):
            j,kind = g.classify(s)
            out.append(accept(i*32+j,kind) if j>=0 else EMPTY)
        choice = select(out)
        if choice!=select(reversed(out)):
            raise ValueError("order")
        calls.append((choice,sum(e!=EMPTY for e in out)))
    return calls
