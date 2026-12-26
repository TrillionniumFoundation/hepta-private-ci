"""Serialize each link in a fixed-depth tree. All routes and stages are public."""
from collections import Counter
from itertools import permutations
from struct import Struct

import numpy as np

from ..direct_bitpack.codec import TYPE
from ..direct_history.wire import ACK
from ..direct_schur.exact import aggregate,decode
from ..direct_schur.project import DIRECTION,INSTALL,TERMS
from ..direct_shards.wire import body,frame
from ..model import check
from . import codec


ORDERS = tuple(permutations(range(7)))
INDEX = {v:i for i,v in enumerate(ORDERS)}
NOTICE = Struct("<H")
RANDOM = tuple("random"+str(i) for i in range(4))
MODES = ("sorted",*RANDOM,"long","short")
RULES = ("bundle","sum","both")
STAGES = ("history","direction","reply","install","receipt")


def initial(root,name):
    if name in RANDOM:
        rng = np.random.default_rng([947261,root,RANDOM.index(name)])
        return tuple(rng.permutation(7).tolist())
    return ORDERS[0]


def next_order(permutation,lengths,name,seq):
    check(permutation in INDEX and len(lengths)==7 and 1<=seq<=4,"permutation")
    if name not in ("long","short") or seq==4:
        return permutation
    sign = -1 if name=="long" else 1
    ranked = sorted(range(7),key=lambda i:(sign*lengths[i],i))
    return tuple(ranked[:3]+sorted(ranked[3:],key=lambda i:(-sign*lengths[i],i)))


def groups(order):
    a,b,c,d,e,f,g = order
    return [(a,d,e),(b,f),(c,g)]


class Traffic:
    def __init__(self,seq):
        self.seq = seq
        self.lengths = {}
        self.depths = {}

    def link(self,parent,child,level,stage,kind,n,data):
        key = parent,child
        counters = self.lengths.setdefault(key,[0]*5)
        check(self.depths.setdefault(key,level)==level and not counters[stage],"duplicate")
        size = (4,4,8,8,0)[stage]
        blob = frame(kind,child+1,n,data,bits=size,seq=self.seq)
        counters[stage] = len(blob)
        return body(blob,kind,child+1,n,bits=size,seq=self.seq)

    def emit(self):
        check(len(self.lengths)==7 and all(min(v)>0 for v in self.lengths.values()),"unfinished tree")
        return [[a,b,*self.lengths[a,b]] for a,b in sorted(self.lengths)]


def amounts(edges,root):
    incident = Counter()
    top,leaf = [0]*5,[0]*5
    for a,b,*cost in edges:
        incident[a] += sum(cost)
        incident[b] += sum(cost)
        level = top if a==root else leaf
        for i,v in enumerate(cost):
            level[i] = max(level[i],v)
    stages = list(map(sum,zip(*(e[2:] for e in edges),strict=True)))
    check(len(incident)==8 and sum(incident.values())==2*sum(stages),"byte conservation")
    return dict(stages=stages,root=incident[root],peak=max(incident.values()),critical=sum(top)+sum(leaf),
                bill=sum(stages),hops=10 if sum(leaf) else 5)


def notice(data,order):
    if not data:
        return b"\x01"
    check(len(data)==NOTICE.size and NOTICE.unpack(data)==(INDEX[order],),"order notice")
    return data


def transmit(board,mode,scheme,order,notify=True):
    star = mode=="star"
    tree = [(i,) for i in range(7)] if star else groups(order)
    owners = board.peers
    current = board.root
    traffic = Traffic(board.seq)
    complete,prices,selection = [board.local],{},[0,0]
    for members in tree:
        head,*leaves = members
        relay = owners[head]
        sources = [board.owners[relay]]
        for j in leaves:
            child = owners[j]
            n,packet = board.owners[child]
            raw = traffic.link(relay,child,2,0,TYPE,n,packet)
            sources.append((n,raw))
        if star:
            n,raw = sources[0]
            fresh = codec.read_owner(n,traffic.link(current,relay,1,0,TYPE,n,raw))
        else:
            kind,payload = codec.BUNDLE,codec.bundle(sources)
            if scheme!="bundle":
                gathered = codec.pool([codec.read_owner(*s) for s in sources])
                packed = codec.combine(gathered)
                if len(packed)<len(payload):
                    kind,payload = codec.SUM,packed
                    selection[0] += 1
            full = traffic.link(current,relay,1,0,kind,len(members),payload)
            fresh = codec.receive_group(kind,full,len(members))
        complete.append(fresh)
        for slot,price in zip(members,fresh.prices,strict=True):
            prices[slot] = price
    merged = codec.pool(complete)
    check(np.array_equal(merged.state,board.state) and merged.lexical==board.units,"merged history")
    h = np.ldexp(np.asarray(merged.lexical,float),-149)
    check(np.array_equal(h,board.vector_sum),"sequential dyadic equality")
    check([prices[i] for i in range(7)]==board.terms,"owner identity")
    successor = next_order(order,[prices[i][1] for i in range(7)],mode,board.seq)
    note = NOTICE.pack(INDEX[successor]) if notify else b""
    centers,radii = [board.exact],[[0]*19]
    for members in tree:
        head,*leaves = members
        relay = owners[head]
        signal = traffic.link(current,relay,1,1,DIRECTION,1,board.direction)
        check(signal==board.direction,"direction")
        replies = [board.replies[relay]]
        for j in leaves:
            child = owners[j]
            g = traffic.link(relay,child,2,1,DIRECTION,1,signal)
            check(g==board.direction,"relayed direction")
            replies.append(traffic.link(relay,child,2,2,TERMS,1,board.replies[child]))
        if star:
            values = decode(traffic.link(current,relay,1,2,TERMS,1,replies[0]))
        else:
            kind,payload = codec.TERMS,b"".join(replies)
            if scheme=="both":
                alternative = codec.reply(replies)
                if len(alternative)<len(payload):
                    kind,payload = codec.MERGED,alternative
                    selection[1] += 1
            raw = traffic.link(current,relay,1,2,kind,len(members),payload)
            values = codec.receive_reply(kind,raw,len(members))
        centers.append(values[0])
        radii.append(values[1])
    check((aggregate(centers),aggregate(radii))==board.target,"guard input identity")
    # The solved and audited installation is reused only after all inputs matched.
    for members in tree:
        head,*leaves = members
        relay = owners[head]
        value = traffic.link(current,relay,1,3,INSTALL,1,board.final+note)
        check(value[:len(board.final)]==board.final,"model")
        ack = notice(value[len(board.final):],successor)
        for j in leaves:
            child = owners[j]
            copy = traffic.link(relay,child,2,3,INSTALL,1,value)
            check(copy[:len(board.final)]==board.final,"leaf model")
            reply = notice(copy[len(board.final):],successor)
            echo = traffic.link(relay,child,2,4,ACK,1,reply)
            check(echo==ack,"leaf receipt")
        check(traffic.link(current,relay,1,4,ACK,1,ack)==ack,"relay receipt")
    records = traffic.emit()
    return dict(edges=records,types=selection,order=INDEX[order],next=INDEX[successor]),successor
