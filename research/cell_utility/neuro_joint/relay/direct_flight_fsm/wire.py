"""A whole ordered policy set with exact-height subset ranks."""
from itertools import accumulate
from math import comb,prod
from ..direct_flight.simulator import check
from .automaton import dead,reachable


def count(n):
    check(n>0,"nonempty radix")
    return ((n-1).bit_length()+7)//8


def ordinal(n,values):
    check(tuple(sorted(set(values)))==tuple(values) and all(0<=v<n for v in values),"subset")
    return sum(comb(v,i+1) for i,v in enumerate(values))


def subset(n,k,rank):
    check(0<=rank<comb(n,k),"colex rank")
    picked = []
    while k:
        lo,hi = k-1,n
        while hi-lo>1:
            x = (lo+hi)//2
            if comb(x,k)<=rank:
                lo = x
            else:
                hi = x
        rank -= comb(lo,k)
        picked.append(lo)
        n,k = lo,k-1
    check(rank==0,"subset tail")
    return tuple(reversed(picked))


def options(older,all_lower,paid):
    # The only live height-one behavior buys, then stops.
    if not older:
        return 1
    return sum(all_lower**d-older**d for d in (1+paid,2+paid))


def rank_row(row,z,n,paid):
    a,*children = row
    check(a in (0,1) and len(children)==1+a+paid and
          all(0<=v<n for v in children) and max(children)>=z,"height")
    if not z:
        check(a and n==1,"first live row")
        return 0
    index = a*(n**(1+paid)-z**(1+paid))
    low = True
    for i,value in enumerate(children):
        d = len(children)-1-i
        # Remove the forbidden smaller cube while the prefix is still there.
        index += value*n**d-int(low)*min(value,z)*z**d
        low &= value<z
    return index


def unrank_row(index,z,n,paid):
    check(0<=index<options(z,n,paid),"row rank")
    if not z:
        check(n==1,"initial layer")
        return (1,)+(0,)*(2+paid)
    border = n**(1+paid)-z**(1+paid)
    a = int(index>=border)
    index -= a*border
    row = [a]
    low = True
    for d in reversed(range(1+a+paid)):
        def before(v):
            return v*n**d-int(low)*min(v,z)*z**d
        left,right = 0,n
        while right-left>1:
            mid = (left+right)//2
            if before(mid)<=index:
                left = mid
            else:
                right = mid
        index -= before(left)
        row.append(left)
        low &= left<z
    check(not low and index==0,"row tail")
    return tuple(row)


def dimensions(s,h,b,paid):
    check(0<=h<=7 and 1<=b<=255 and 1<=s<=65535,"header")
    check(s<=1+b*((2+paid)**h-1)//(1+paid),"reachable cap")
    if h<2:
        check(s==h+1,"small bank")
        return 1
    check(s>h,"layer counts")
    return comb(s-3,h-2)


def layers(s,h,index):
    if h<2:
        return [1]*h
    # First nonzero height contains one live node. Split remaining s-2.
    cuts = [0,*(v+1 for v in subset(s-3,h-2,index)),s-2]
    return [1,*(b-a for a,b in zip(cuts,cuts[1:]))]


def encode_bank(paid,rows,roots):
    check(rows[0]==dead(paid) and reachable(rows,roots)==set(range(len(rows))),"state set")
    levels = [0]
    for idx,row in enumerate(rows[1:],1):
        check(all(0<=x<idx for x in row[1:]),"topological order")
        levels.append(1+max(levels[i] for i in row[1:]))
    h,s,b = max(levels),len(rows),len(roots)
    shape = dimensions(s,h,b,paid)
    # Keep each layer in ascending rank after renumbering its children.
    ids = {0:0}
    counts = []
    value,ways = 0,1
    z,n = 0,1
    for d in range(1,h+1):
        m = options(z,n,paid)
        layer = {}
        for j,level in enumerate(levels):
            if level!=d:
                continue
            row = rows[j]
            key = row[0],*(ids[child] for child in row[1:])
            rank = rank_row(key,z,n,paid)
            check(rank not in layer,"unique continuation")
            layer[rank] = j
        for i,index in enumerate(sorted(layer)):
            ids[layer[index]] = n+i
        c = len(layer)
        check(c>0,"nonempty layer")
        counts.append(c)
        value += ways*ordinal(m,sorted(layer))
        ways *= comb(m,c)
        z,n = n,n+c
    for r in roots:
        value += ways*ids[r]
        ways *= s
    profile = ordinal(s-3,[v-1 for v in accumulate(counts[1:-1])]) if h>=2 else 0
    check(profile<shape and value<ways,"field widths")
    return (bytes([(int(paid)<<7)|h,b])+s.to_bytes(2,"little")+
            profile.to_bytes(count(shape),"little")+value.to_bytes(count(ways),"little"))


def decode_bank(raw,paid,b):
    check(len(raw)>=4 and raw[0]>>7==paid and raw[1]==b,"context")
    h,s = raw[0]&127,int.from_bytes(raw[2:4],"little")
    shape = dimensions(s,h,b,paid)
    pos = 4+count(shape)
    check(len(raw)>=pos,"layer rank")
    profile = int.from_bytes(raw[4:pos],"little")
    check(profile<shape,"unused profile")
    lengths = layers(s,h,profile)
    z,n = 0,1
    specs = []
    for k in lengths:
        m = options(z,n,paid)
        check(1<=k<=m,"admissible counts")
        specs.append((m,k,z,n,comb(m,k)))
        z,n = n,n+k
    ways = prod(v[-1] for v in specs)*s**b
    check(len(raw)==pos+count(ways),"body size")
    value = int.from_bytes(raw[pos:],"little")
    check(value<ways,"unused body")
    rows = [dead(paid)]
    for m,k,z,n,radix in specs:
        value,subset_rank = divmod(value,radix)
        for v in subset(m,k,subset_rank):
            rows.append(unrank_row(v,z,n,paid))
    roots = []
    for _ in range(b):
        value,root = divmod(value,s)
        roots.append(root)
    rows,roots = tuple(rows),tuple(roots)
    check(value==0 and len(rows)==s,"decoded extent")
    check(encode_bank(paid,rows,roots)==raw,"canonical frame")
    return rows,roots,bytes([b])
