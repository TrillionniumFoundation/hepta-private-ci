"""A fixed public projection permits sending only approved labels and locations."""
from math import comb
from .mass_mesh import (
    need, tag, dec, enc, contribution, merge, fit, measure, CONTRACT, PANEL, PINS, SIZES, iter_unpack, pack, json, sys, zlib,
)


def size(n,N=712,L=60):
    need(0<=n<=N and L>0,"parameters")
    total = comb(N,n)*L**n
    return total,((total-1).bit_length()+7)//8


def rank(rows,N=712,L=60):
    r = 0
    last = -1
    for t,(i,k) in enumerate(rows,1):
        need(last<i<N and 0<=k<L,"order")
        r += comb(i,t)
        last = i
    for i,k in rows:
        r = L*r+k
    return r.to_bytes(size(len(rows),N,L)[1],"big")


def unrank(b,n,N=712,L=60):
    total,width = size(n,N,L)
    z = int.from_bytes(b,"big")
    need(len(b)==width and z<total,"code point")
    r,y = divmod(z,L**n)
    pairs = []
    high = N
    for t in range(n,0,-1):
        low = t-1
        while high-low>1:
            m = (low+high)//2
            if comb(m,t)>r:
                high = m
            else:
                low = m
        r -= comb(low,t)
        high = low
        y,k = divmod(y,L)
        pairs.append((low,k))
    need(r==y==0,"rank remainder")
    return list(reversed(pairs))


def send(j,raw):
    need(0<=j<4 and tag(raw)==PINS[j],"permission list")
    rows = [(i,k) for i,k,v in iter_unpack("<HB63s",raw)]
    return CONTRACT+bytes([j,len(rows)])+rank(rows)


def expand(j,packet,features,seen):
    n = SIZES[j]
    need(packet[:34]==CONTRACT+bytes([j,n]),"source")
    rows = unrank(packet[34:],n)
    ids = {i for i,k in rows}
    need(len(ids)==n and seen.isdisjoint(ids),"overlap")
    raw = b"".join(pack("<HB",i,k)+features[i*63:i*63+63] for i,k in rows)
    need(tag(raw)==PINS[j],"approval")
    part = contribution(j,raw)
    seen.update(ids)
    return part


def supply(j,panel,packets):
    need(tag(panel)==PANEL,"panel")
    need(len(packets)==4 and 0<=j<4,"count")
    x = zlib.decompress(panel)
    seen = set()
    return [expand(i,b,x,seen) for i,b in enumerate(packets)]


def train(j,mask,parts):
    group = [b for i,b in enumerate(parts) if mask&(1<<i)]
    w,cost = measure(lambda:fit(*merge(group,mask),j))
    words = b"".join(pack("<64i",*r) for r in w)
    # Preserve the exact receipt identity from the earlier full-width path.
    pin = tag(CONTRACT+bytes([mask,j])+b"".join(group))
    stamp = tag(b"".join(pack("<64q",*r) for r in w))
    return dict(index=j,mask=mask,key=pin,weights=stamp,words=enc(words),cost=cost)


def dispatch(req):
    j = req["index"]
    if req["stage"]=="send":
        b,t = measure(lambda:send(j,dec(req["training"])))
        return dict(index=j,packet=enc(b),cost=t)
    need(req["stage"]=="train","stage")
    panel = dec(req["panel"])
    packets = list(map(dec,req["packets"]))
    parts,t = measure(lambda:supply(j,panel,packets))
    return dict(index=j,expand=t,full=train(j,15,parts),less=train(j,11,parts))


if __name__=="__main__":
    print(json.dumps(dispatch(json.load(sys.stdin)),separators=(",",":"),sort_keys=True))
