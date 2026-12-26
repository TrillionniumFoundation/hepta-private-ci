"""One version, one root and seven synchronous owners with disjoint training blocks."""
from time import perf_counter_ns

import numpy as np

from ..direct_line.dyadic import U,point,product,regularizer,ridge,upward
from ..direct_line.wire import (ANCHOR,BOUND,DELTA,GRAD,INIT,LINE,PART,PROPOSE,
                                QUAD,SCALAR,STEP,TAKE,TOTAL,enclosure,gradient,value,vector)
from ..direct_pcg.certificate import M,lift
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import COUNT
from ..model import check
from .wire import ACK,WIDTH,plan,receipt


def initial(a,y,peers,node):
    n = len(y)
    if node:
        link = peers[0]
        link.send(PART,0,COUNT.pack(n))
        total = COUNT.unpack(link.take(TOTAL,0))[0]
        check(n<total<=4096,"population")
    else:
        counts = [COUNT.unpack(link.take(PART,0))[0] for link in peers]
        check(len(counts)==7 and min(counts)>0 and max(counts)<=512,"roster")
        total = n+sum(counts)
        for link in peers:
            link.send(TOTAL,0,COUNT.pack(total))
    beta = solve_model(stats(a[:,1:],y),4.*n/total)[0]
    d = (a*a).sum(axis=0)
    if node:
        link.send(INIT,0,vector(beta,8)+vector(d,8))
        return value(link.take(ANCHOR,0),8),None
    x = (n/total)*beta
    d += 4.
    for link,count in zip(peers,counts,strict=True):
        raw = link.take(INIT,0)
        x += (count/total)*value(raw[:WIDTH],8).astype(float)
        d += value(raw[WIDTH:],8).astype(float)
    check(min(d)>=4.,"diagonal")
    anchor = vector(x,8)
    for link in peers:
        link.send(ANCHOR,0,anchor)
    return value(anchor,8),d


def step(item,x,d,peers,node,seq):
    residual = item.residual(x)
    g = item.gradient(residual)
    if node:
        link = peers[0]
        link.send(GRAD,seq,gradient(g,8))
        raw = link.take(PROPOSE,seq)
    else:
        center = [u+v for u,v in zip(regularizer(x),g,strict=True)]
        for link in peers:
            c,_ = enclosure(link.take(GRAD,seq),8)
            center = [u+v for u,v in zip(center,c,strict=True)]
        raw = vector(-np.asarray([t/M for t in center])/d,8)
        for link in peers:
            link.send(PROPOSE,seq,raw)
    p = value(raw,8)
    v = item.residual(p,False)
    first,second,loss = product(residual,v),product(v,v),product(residual,residual)
    if node:
        link.send(QUAD,seq,LINE.pack(first/U,second/U,upward(loss)))
        alpha = SCALAR.unpack(link.take(STEP,seq))[0]
    else:
        first += ridge(x,p)
        second += ridge(p,p)
        for link in peers:
            b,c,h = LINE.unpack(link.take(QUAD,seq))
            check(np.isfinite((b,c,h)).all() and c>=0 and h>=0,"quadratic")
            first += lift(b,U)
            second += lift(c,U)
        alpha = np.float32(-first/second if second else 0.)
        check(np.isfinite(alpha),"step")
        for link in peers:
            link.send(STEP,seq,SCALAR.pack(alpha))
    candidate = point(x,p,alpha)
    after = item.residual(candidate)
    delta = product(after,after)-loss
    if node:
        link.send(DELTA,seq,BOUND.pack(upward(delta)))
        decision = link.take(TAKE,seq)[0]
        check(decision in (0,1),"decision")
    else:
        upper = delta+ridge(candidate,candidate)-ridge(x,x)
        for link in peers:
            upper += lift(BOUND.unpack(link.take(DELTA,seq))[0],U)
        decision = int(upper<0)
        for link in peers:
            link.send(TAKE,seq,bytes([decision]))
    return (candidate if decision else x),decision


def train(a,y,item,cap,peers,node):
    count,base = plan(cap)
    start = perf_counter_ns()
    x,d = initial(a,y,peers,node)
    installed = [x]
    split = perf_counter_ns()
    decisions = bytearray()
    for seq in range(1,count+1):
        x,accepted = step(item,x,d,peers,node,seq)
        installed.append(x)
        decisions.append(accepted)
    end = perf_counter_ns()
    if node:
        peers[0].send(ACK,count,bytes([accepted]))
    else:
        for link in peers:
            receipt(link.take(ACK,count),accepted)
    done = perf_counter_ns()
    for peer in peers:
        check(sum(peer.cost.values())==base//7+21,"account")
    return installed,bytes(decisions),(split-start,end-split,done-end)
