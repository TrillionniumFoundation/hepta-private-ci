"""Serialize a Ward tree induced by the active subset in a frozen physical order."""
import numpy as np

from ..compact.fields import D, N, pack, unpack
from ..compact.version import HEADER
from ..directions.reduce import DOWN, GROUPS, UP, Frame, own, root, ward
from ..projection.equal import subtree_sizes
from ..selector import check
from ..support.protocol import KEEP, OMIT


def children(i,n):
    return [j for j in (2*i+1,2*i+2) if j<n]


def encode(message, step, edge, sizes, down):
    n = len(sizes)
    k = min(GROUPS,sizes[edge])
    x,m,wide,route = message
    cols = D if wide else int(KEEP.sum())
    bits = 6 if down else 8
    reps = min(GROUPS,n) if down else k
    check(x.shape == (reps,D) and m.shape == (reps,) and (m>0).all() and
          m.sum() == (n if down else sizes[edge]), "tree mass")
    check(wide or (x[:,OMIT] == 1 << (bits-1)).all(), "bad omitted prior")
    rows = x if wide else x[:,KEEP]
    body = m.astype("u1").tobytes()+pack(rows.ravel(),bits)
    if down:
        check(route.shape == (k,) and ((0<=route)&(route<reps)).all(), "subtree mapping")
        body += pack(np.pad(route,(0,len(route)%2)),4)
    check(len(body) == reps*(1+cols*bits//8)+((k+1)//2 if down else 0), "size")
    return HEADER.pack(b"CW" if wide else b"CS",b"D" if down else b"U",
                       b"calendar",n,step,len(body))+body


def decode(raw, step, edge, sizes, down):
    check(len(raw)>=HEADER.size, "no header")
    tag,role,key,n,seq,length = HEADER.unpack_from(raw)
    wide = tag == b"CW"
    check(tag in (b"CS",b"CW") and (role,key,n,seq,length) ==
          (b"D" if down else b"U",b"calendar",len(sizes),step,len(raw)-HEADER.size), "epoch or length")
    k = min(GROUPS,sizes[edge])
    reps = min(GROUPS,n) if down else k
    bits = 6 if down else 8
    used = np.ones(D,dtype=bool) if wide else KEEP
    stop = reps*(1+int(used.sum())*bits//8)
    check(length == stop+((k+1)//2 if down else 0), "body size")
    data = raw[HEADER.size:]
    counts = np.frombuffer(data[:reps],dtype="u1").astype(np.int64)
    x = np.full((reps,D),1 << (bits-1),dtype=np.int64)
    x[:,used] = unpack(data[reps:stop],bits).reshape(reps,-1)
    labels = None
    if down:
        route = unpack(data[stop:],4)
        check(not route[k:].any(), "padding")
        labels = route[:k]
    result = Frame(x,counts,wide,labels)
    check(encode(result,step,edge,sizes,down)==raw, "noncanonical")
    return result


def gather(item, subtrees):
    terms = [item,*subtrees]
    rows = np.concatenate([t.values for t in terms])
    counts = np.concatenate([t.counts for t in terms])
    group = ward(rows[:,KEEP], counts) if len(rows)>GROUPS else np.arange(len(rows))
    m = np.bincount(group,weights=counts).astype(np.int64)
    sums = np.zeros((len(m),D),dtype=np.int64)
    np.add.at(sums,group,rows*counts[:,None])
    check((m>0).all(), "null cluster")
    means = (2*sums+m[:,None])//(2*m[:,None])
    return Frame(means,m,any(t.wide for t in terms)),group


def roster(active,step):
    check(active.shape == (N,) and active.dtype==bool, "roster")
    payload = np.packbits(active,bitorder="little").tobytes()
    header = HEADER.pack(b"ID",b"D",b"calendar",N,step,len(payload))
    check(np.array_equal(np.unpackbits(np.frombuffer(payload,dtype="u1"),bitorder="little"),active),
          "roster mismatch")
    return N*(len(header)+len(payload))


def reduce(p,counters,step):
    n = len(p)
    check(1<=n<=N and len(counters)==n,"membership")
    sizes = subtree_sizes(n)
    bills = dict(up=0,down=0,frames=0,wide=0)

    def transfer(edge,down,data):
        raw = encode(data,step,edge,sizes,down)
        bills["down" if down else "up"] += len(raw)
        bills["frames"] += 1
        bills["wide"] += int(data.wide)
        return decode(raw,step,edge,sizes,down)

    frames, routing, assigned = [None]*n, [None]*n, [None]*n
    for i in range(n-1,-1,-1):
        local = own(p[i],counters[i],"ward")
        packet, routing[i] = gather(local,[frames[j] for j in children(i,n)])
        frames[i] = transfer(i,False,packet) if i else root(packet)._replace(route=np.arange(len(packet.counts)))
    for i in range(n):
        mapping = frames[i].route[routing[i]]
        assigned[i] = mapping[0]
        start = 1
        for j in children(i,n):
            stop = start+min(GROUPS,sizes[j])
            frames[j] = transfer(j,True,frames[i]._replace(route=mapping[start:stop]))
            start = stop
        check(start == len(mapping), "dropped representative")
    check(np.array_equal(np.bincount(assigned), frames[0].counts) and
          all(np.array_equal(x.values,frames[0].values) for x in frames), "incorrect root result")
    bills["total"] = bills["up"]+bills["down"]
    check(bills["frames"]==2*(n-1), "frame count")
    return frames[0],np.array(assigned),bills


def candidates(item, assigned, table):
    """Apply the original self-removal arithmetic at the current active size."""
    mass = table.counts.copy()
    size = int(mass.sum())
    sums = table.values*mass[:,None]/DOWN
    mass[assigned] -= 1
    sums[assigned] -= np.rint(item[0]*UP)/UP
    keep = mass>0
    check(size>=2 and mass.sum()==size-1 and (mass>=0).all(),"missing active peer")
    return mass[keep],np.clip(sums[keep]/mass[keep,None],0.,1.)
