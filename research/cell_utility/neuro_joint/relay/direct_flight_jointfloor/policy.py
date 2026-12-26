"""Finite schedules and small reversible-to-wire controllers."""
from itertools import product
from ..direct_flight.simulator import check


def action_trees(n):
    # A paid singleton emits before status 0 or 1 is exposed.
    drop = tuple((0,c) for c in range(n))
    ask = tuple((1,a,b) for a,b in product(range(n),repeat=2))
    for decline,purchase in product(drop,ask):
        for tail in product(drop+ask,repeat=n-2):
            yield (decline,purchase,*tail)


def open_loop(rows):
    return all(not a or v[0]==v[1] for a,*v in rows)


def compile_policy(rows,initial,h=6):
    def extend(node,state,left):
        if not left:
            return 0
        a,*post = rows[state]
        if a:
            return ((1<<node)|extend(3*node+2,post[0],left-1)|
                    extend(3*node+3,post[1],left-1))
        return extend(3*node+1,post[0],left-1)
    return extend(0,initial,h)


def sequence(schedule,h=6):
    def extend(node,i):
        if i==h:
            return 0
        if schedule>>i&1:
            return (1<<node)|extend(3*node+2,i+1)|extend(3*node+3,i+1)
        return extend(3*node+1,i+1)
    check(0<=schedule<1<<h,"schedule")
    return extend(0,0)


# On branch 0 decline once then purchase only on the next open offer.
# Branch 1 purchases on every open offer.
PROPOSED = ((0,2),(1,1,1),(1,3,3),(0,3))


def ordinal(rows):
    n = len(rows)
    check(2<=n<=4 and rows[0][0]==0 and rows[1][0]==1,"initial actions")
    for a,*children in rows:
        check(a in (0,1) and len(children)==a+1 and all(0<=v<n for v in children),
              "transition")
    def code(row):
        return row[1] if not row[0] else n+row[1]*n+row[2]
    value = code(rows[0])*n*n+code(rows[1])-n
    radix = n**3
    for tail in rows[2:]:
        value = value*(n+n*n)+code(tail)
        radix *= n+n*n
    return value,radix


def frame(rows):
    # Public version 1 fixes the two roots and the 2/3,1/3 draw.
    v,radix = ordinal(rows)
    return bytes([16+len(rows)])+v.to_bytes(((radix-1).bit_length()+7)//8,"big")


def recover(raw):
    check(raw and raw[0] in (18,19,20),"definition header")
    n = raw[0]-16
    value = int.from_bytes(raw[1:],"big")
    tail = []
    for _ in range(n-2):
        value,item = divmod(value,n+n*n)
        tail.append((0,item) if item<n else (1,*divmod(item-n,n)))
    first,second = divmod(value,n*n)
    rows = ((0,first),(1,*divmod(second,n)),*reversed(tail))
    check(raw==frame(rows),"canonical definition")
    return rows,raw[:1]
