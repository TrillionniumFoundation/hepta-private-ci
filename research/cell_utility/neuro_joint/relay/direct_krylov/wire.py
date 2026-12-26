"""Length prediction and a paid history of projected columns."""
from dataclasses import dataclass
import sys

import numpy as np

from ..direct_line.dyadic import U,product,ridge,upward
from ..direct_line.wire import BOUND,PROPOSE,value,width,wire_plan
from ..direct_pcg.certificate import lift
from ..direct_shards.wire import N
from ..model import check
from ..transport.frames import HEADER


MOMENTS,COEFF = 70,71


def count(j):
    check(j>=1,"step")
    return j+3+int(j==1)


def charge(j):
    return 7*(6*HEADER.size+2*width(8)+8*count(j)+4*(j+1)+BOUND.size+1)


def budget(cap):
    n = wire_plan(8,8,True,cap)["setup"]
    required = n
    seq = 0
    while required+charge(seq+1)<=cap:
        seq += 1
        required += charge(seq)
    return dict(cap=cap,setup=n,rounds=seq,spent=required if seq else 0)


def size(item,seen):
    if id(item) in seen:
        return 0
    seen.add(id(item))
    total = sys.getsizeof(item)
    if isinstance(item,(list,tuple)):
        total += sum(size(v,seen) for v in item)
    return total


@dataclass
class History:
    anchor: np.ndarray
    residual: tuple
    vectors: list
    images: list

    def retained(self):
        return sum(v.nbytes for v in self.vectors)+self.anchor.nbytes+size((self.residual,self.images),set())

    def push(self,encoded,direction,current,seq):
        self.vectors.append(direction)
        v = encoded.residual(direction,False)
        self.images.append(v)
        check(len(self.images)==seq+1,"sequence")
        moments = [product(q,v) for q in self.images]
        moments += [product(self.residual,v),product(current,current)]
        if seq==1:
            moments.append(product(self.residual,self.images[0]))
        return moments

    def candidate(self,coeff):
        out = self.anchor.astype(float)
        for p,z in zip(self.vectors,coeff,strict=True):
            out += p.astype(float)*float(z)
        x = out.astype("<f4")
        check(np.isfinite(x).all(),"candidate")
        return x


def start(local,encoded,residuals):
    items = []
    for x,rows,r in zip(local,encoded,residuals,strict=True):
        bias = np.zeros(N,"<f4")
        bias[0] = 1.
        column = encoded_bias(rows,bias)
        items.append(History(x,r,[bias],[column]))
    return items


def encoded_bias(rows,bias):
    v,e = rows.residual(bias,False)
    check(all(x==1<<e for x in v),"intercept")
    return [1]*len(v),0


def response(raw,seq):
    check(len(raw)==count(seq)*8,"width")
    values = np.frombuffer(raw,"<f8")
    check(np.isfinite(values).all(),"moments")
    return [lift(x,U) for x in values]


def exchange(encoded,history,current,raw,seq,link):
    total = [0]*count(seq)
    losses = []
    for node,item in enumerate(history):
        payload = link.transfer(PROPOSE,node,raw,seq) if node else raw
        direction = value(payload,8)
        terms = item.push(encoded[node],direction,current[node],seq)
        losses.append(terms[seq+2])
        if node:
            values = [v/U for v in terms]
            values[seq+2] = upward(terms[seq+2])
            packed = np.asarray(values,"<f8").tobytes()
            terms = response(link.transfer(MOMENTS,node,packed,seq),seq)
            check(terms[seq+2]>=losses[-1],"loss enclosure")
        total = [x+y for x,y in zip(total,terms,strict=True)]
    return total,losses


def update(g,h,history,terms,seq):
    p,x = history.vectors,history.anchor
    if seq==1:
        h[0] = (terms[-1]+ridge(x,p[0]))/U
    for k,v in enumerate(p):
        g[k,seq] = g[seq,k] = (terms[k]+ridge(v,p[-1]))/U
    h[seq] = (terms[seq+1]+ridge(x,p[-1]))/U
    return terms[seq+2]
