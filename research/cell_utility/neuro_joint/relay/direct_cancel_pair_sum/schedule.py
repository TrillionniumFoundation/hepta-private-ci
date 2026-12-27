"""Logical unicast schedules, including payload encode and decode."""
from collections import Counter
from ..direct_cancel_graph.edges import CELLS,merge,transfer
from ..direct_repeated.study import check


JOINT = (
    (("pair",0,1),("pair",2,3),("pair",4,5),("pair",6,7)),
    (("up",1,3),("up",7,5)),
    (("up",3,5),("raw",1,2),("raw",7,0)),
    (("all",5,2),("raw",3,4)),
    (("all",2,4),("raw",5,6)),
    (("all",2,6),("all",4,0)),
    (("all",4,1),("all",6,3),("all",0,7)),
)
RING = tuple(tuple(("raw",i,(i+1)%8) for i in range(start,8,2)) for start in (0,1))
UP = (tuple(("up",i,i+1) for i in range(0,8,2)),JOINT[1],(("up",3,5),))
DOWN = tuple(tuple(("all",j,i) for word,i,j in level) for level in reversed(UP))
SEPARATE = RING+UP+DOWN


def serialize(plan):
    return tuple((op,) for level in plan for op in level)


def check_plan(plan):
    # Only public metadata is needed here.
    origin = [1<<i for i in CELLS]
    ring = [None]*8
    counts = [0]*8
    ops = Counter()
    for level in plan:
        busy = set()
        for mode,a,b in level:
            check(mode in ("pair","raw","up","all") and a in CELLS and b in CELLS and a!=b,"op")
            check(not busy.intersection((a,b)),"conflict")
            busy.update((a,b))
            if mode in ("pair","raw"):
                check(b==(a+1)%8 and ring[b] is None,"ring")
                ring[b] = a
            if mode in ("pair","up"):
                sources = (1<<a) if mode=="pair" else origin[a]
                check(not sources&origin[b],"overlap")
                origin[b] |= sources
            if mode=="all":
                check(origin[a]==255 and origin[b]!=255,"incomplete")
                origin[b] = 255
            counts[a] += 1
            counts[b] += 1
            ops[mode] += 1
    check(origin==[255]*8 and None not in ring,"coverage")
    return dict(operations=ops,phases=len(plan),counts=counts,peak=46*max(counts),
                wire=46*sum(ops.values()))


def route(rows,plan,add,send):
    memory = list(rows)
    prev = [None]*8
    index = 0
    for level in plan:
        # Compute the messages before any recipient changes state.
        delivered = []
        for mode,a,b in level:
            raw = rows[a] if mode in ("pair","raw") else memory[a]
            delivered.append((mode,b,send(raw,index)))
            index += 1
        for mode,b,val in delivered:
            if mode in ("pair","raw"):
                prev[b] = val
            if mode in ("pair","up"):
                memory[b] = add(memory[b],val)
            if mode=="all":
                memory[b] = val
    return prev,memory


def exchange(rows,plan,stamp):
    costs = Counter()

    def send(table,j):
        answer,n = transfer(table,stamp+j)
        check(n==46,"size")
        costs["wire"] += n
        return answer

    previous,totals = route(rows,plan,lambda x,y:merge([x,y]),send)
    return [(merge([rows[i],previous[i]]),totals[i]) for i in CELLS],costs["wire"]


def verify(rows,received,wire,stats):
    check(wire==stats["wire"],"wire")
    check(sum(stats["counts"])*23==wire,"load")
    aggregate = merge(rows)
    check(max(v for row in aggregate.values() for v in row)<=65535,"sum overflow")
    for i,(r,d) in enumerate(received):
        check(r==merge([rows[i],rows[(i-1)%8]]) and d==aggregate,"both priors")