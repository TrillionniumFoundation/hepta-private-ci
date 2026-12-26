"""Exact charges for actual framed application bytes, including the rejected second scalar."""
from collections import Counter
from fractions import Fraction as F

import numpy as np

from ..direct_bids.replay import packet
from ..direct_bitpack.codec import receive,reference,send
from ..direct_bitstar.protocol import plan
from ..direct_cache.codec import pack as compress,unpack as expand
from ..direct_cache.wire import ABS,DOWN,UP,Prior,live,source
from ..direct_history.wire import stats
from ..direct_lexical.wire import encode as lexical,restore
from ..direct_pin.wire import accept,opening
from ..direct_schur.exact import P,REPLY,aggregate,decode,encode,projected,scalar
from ..direct_schur.project import SCALAR,TERMS
from ..direct_shards.wire import body,frame
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import roster
from ..model import check
from ..transport.frames import HEADER
from ..direct_moments.replay import delta,tick
from ..direct_plane.plane import RANDOM,interaction
from .codec import OVERHEAD,RESIDUAL,refine,residual


KINDS = ("previous","random")
EXTRA = 7*(REPLY.size+2*SCALAR.size)
VECTOR,NOISE,PAIR = range(121,124)
FINE_VECTOR,FINE_NOISE,FINE_PAIR = range(125,128)
DEFAULT = {"python":reference}


def admit(kind,previous,seq,flags,nominal,base):
    check(kind in KINDS and len(flags)==7 and 0<base<=nominal,"admission")
    active = bool(live(previous,seq) and all(flags) and nominal-base>=EXTRA)
    return active,bool(active and nominal-base>=EXTRA+OVERHEAD)


def upstream(rows,quotes,seq,position,previous,kind):
    order = roster(position.root)
    summaries,lengths,credits,flags = [],[0]*8,[0]*8,[]
    signals = []
    actual = 0
    for slot,owner in enumerate(order):
        x,y = rows[owner]
        state = stats(x[:,IDX],y)
        signal = packet(x,y)
        blob = send("python",slot or 1,seq,state,quotes[owner],signal,DEFAULT)
        check(len(blob)<=quotes[owner],"opening")
        if not slot:
            credits[owner],counts,g = quotes[owner],state,restore(signal,4)
        else:
            policy = "held"
            short = opening(source(blob,UP,slot,seq),policy,previous[owner])
            actual += len(short)
            raw,flag = accept(short,slot,seq,policy)
            check(len(short)<len(blob) and raw==blob,"normalized")
            flags.append(flag)
            credits[owner],counts,g = receive("python",raw,slot,seq,DEFAULT)
            blob = raw
        lengths[owner] = len(blob)
        summaries.append(counts)
        signals.append(g)
    nxt,nominal = plan(position,"cycle",seq,credits,lengths)
    state = np.sum(summaries,axis=0)
    root = position.root
    proposal,_ = estimate(rows[root][0][:,65:],int(state[0]),np.sum(signals,axis=0),"diagonal")
    raw = lexical(proposal,4)
    coded = compress(raw)
    base_fee = actual+7*(HEADER.size+len(coded)+120)
    authorized,fine = admit(kind,previous[root],seq,flags,nominal,base_fee)
    op = (NOISE if kind=="random" else VECTOR) if authorized else ABS[DOWN]
    if fine:
        op = FINE_NOISE if kind=="random" else FINE_VECTOR
    direction = restore(raw,4)
    other = np.zeros(256)
    cost = Counter(upload=actual)
    for slot,owner in enumerate(order):
        if slot:
            message = frame(op,slot,1,coded,bits=4,seq=seq)
            cost["direction"] += len(message)
            local = expand(body(message,op,slot,1,bits=4,seq=seq))
            check(local==raw,"downlink")
        if authorized:
            check(live(previous[owner],seq),"held copy")
            z = RANDOM if op in (NOISE,FINE_NOISE) else restore(previous[owner].raw,4)
            if slot:
                check(z.tobytes()==other.tobytes(),"common basis")
            else:
                other = z
    check(cost.total()+840==base_fee,"base fee")
    return state,direction,other,authorized,fine,raw,cost,nxt,nominal


def projected_reply(inputs,v,z,active,fine,seq):
    check(not fine or active,"extra precision requires two directions")
    width = P+2
    values = []
    for rows in inputs:
        record = projected(rows,v)
        if active:
            record += projected(rows,z)+[interaction(rows,v,z)]
        values.append(record)
    first = [values[0]]
    radius = [[F(0)]*len(values[0])]
    extra = first.copy()
    tight = radius.copy()
    count = 0
    duration = np.zeros(2,dtype=np.int64)
    for slot,row in enumerate(values[1:],1):
        m = encode(row[:width])
        n = encode(row[width:-1]) if active else b""
        raw = m+n+(SCALAR.pack(float(row[-1])) if active else b"")
        if fine:
            ts = tick()
            for begin,code in [(0,m),(width,n)]:
                c,r = decode(code)
                raw += residual(row[begin:begin+P],c[:P],r[:P])
            duration += delta(ts,tick())
        op = FINE_PAIR if fine else PAIR if active else TERMS
        blob = frame(op,slot,1,raw,bits=8,seq=seq)
        received = body(blob,op,slot,1,bits=8,seq=seq)
        count += len(blob)
        size = REPLY.size
        center,error = decode(received[:size])
        if active:
            u,h = decode(received[size:2*size])
            j,k = scalar(SCALAR.unpack_from(received,2*size)[0])
            center += u+[j]
            error += h+[k]
        first.append(center)
        radius.append(error)
        if fine:
            ts = tick()
            c,r = center.copy(),error.copy()
            block = received[2*size+SCALAR.size:]
            check(len(block)==2*RESIDUAL.size,"refinement length")
            for i,begin in enumerate((0,width)):
                a,b = begin,begin+P
                code = block[i*P:(i+1)*P]
                c[a:b],r[a:b] = refine(code,center[a:b],error[a:b])
            duration += delta(ts,tick())
        else:
            c,r = center,error
        check(all(abs(x-y)<=d<=e for x,y,d,e in zip(row,c,r,error,strict=True)),"true terms")
        extra.append(c)
        tight.append(r)
    return aggregate(first),aggregate(radius),aggregate(extra),aggregate(tight),count,duration.tolist()
