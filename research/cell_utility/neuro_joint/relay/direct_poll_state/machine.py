from hashlib import sha256
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_adapt.count import strong


HORIZONS = (201,309)


def frame(state,completed,n,tag):
    return bytes([state%256,completed%256,state//256+(completed//256)*8+HORIZONS.index(n)*16+32*tag])


def step(s,i,n,tag):
    mode = strong(i+1,s,-30)
    s += (int(mode),4,0)[tag]
    i += 1
    result = 2 if tag==2 else 3 if i==n else int(strong(i+1,s,-30))
    return s,i,result


def automaton(n):
    # Every nonterminal prefix admits a rare or common passing log.
    reachable = [{0}]
    for k in range(n):
        reachable.append({step(s,k,n,a)[0] for s in reachable[-1] for a in (0,1)})
    groups = {s:0 for s in reachable[-1]}
    counts = []
    for k in reversed(range(n)):
        tags = {}
        current = {}
        for s in sorted(reachable[k]):
            key = (strong(k+1,s,-30),groups[step(s,k,n,0)[0]],groups[step(s,k,n,1)[0]])
            current[s] = tags.setdefault(key,len(tags))
        counts.append(len(tags))
        groups = current
    counts.reverse()
    total = 2+sum(counts)
    return reachable,dict(active=sum(map(len,reachable[:-1])),peak=max(map(len,reachable[:-1])),
        widths=counts,ordinal=max(counts)+1,ordinal_bits=max(counts).bit_length(),
        no_clock=total,no_clock_bits=(total-1).bit_length(),last=max(reachable[-1]))


def make(n,prior):
    levels,report = automaton(n)
    check(report["active"]==prior["visits"] and report["last"]==prior["maximum_state"] and
          report["peak"]==prior["peak"],"same support")
    x,y = bytearray(),bytearray()
    for i,states in enumerate(levels[:-1]):
        for s in sorted(states):
            for a in range(3):
                x.extend(frame(s,i,n,a))
                ns,j,c = step(s,i,n,a)
                y.extend(frame(ns,j,n,c))
    report.update(inputs=sha256(x).hexdigest(),responses=sha256(y).hexdigest(),operations=len(x)//3)
    value = F(prior["net"])
    report["prices"] = dict(net=value,bytes_affordable=value/5,one_extra=value-5,
        two_extra=value-10,one_per_step=value-5*n,full=value-5*(7*n+3))
    return bytes(x),bytes(y),report


def scenario(n,mismatch=False):
    s = 0
    replies = []
    for i in range(n):
        a = 2 if mismatch and i==2 else int(i%5==0)
        s,j,c = step(s,i,n,a)
        replies.append((a,frame(s,j,n,c)))
        if c>=2:
            break
    return replies
