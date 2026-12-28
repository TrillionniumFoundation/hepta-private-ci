"""Canonical donor frequency table. Discloses exact rare structural rows."""
from collections import Counter
from dataclasses import dataclass
from struct import Struct

import numpy as np

from ..horizon.cuts import contexts
from ..source import WORDS,check


HEADER = Struct("<2sB8sHIH")
TAG = b"AD",1,b"mini-ad1"
STRIDE = 7


@dataclass(frozen=True)
class Local:
    inputs: tuple
    paths: np.ndarray

    @property
    def k(self):
        return 5


def key(x,y):
    check(len(x)==5 and all(isinstance(t,(int,np.integer)) and 0<=t<64 for t in x)
          and isinstance(y,(int,np.integer)) and 0<=y<len(WORDS),"invalid donor observation")
    return sum(int(t)<<(10+6*i) for i,t in enumerate(x))+int(y)


def pack(data):
    counts = Counter(key(x[-1],y) for x,y in zip(data.inputs,data.paths,strict=True))
    check(0<len(counts)<=65535//STRIDE and len(data.inputs)<=65535 and max(counts.values())<=65535,"count capacity")
    payload = b"".join(code.to_bytes(5,"little")+n.to_bytes(2,"little")
                      for code,n in sorted(counts.items()))
    return HEADER.pack(*TAG,len(counts),len(data.inputs),len(payload))+payload


def unpack(raw):
    check(len(raw)>=HEADER.size,"short frame")
    a,b,c,entries,total,size = HEADER.unpack_from(raw)
    check((a,b,c)==TAG and 0<entries<=total<=65535 and size==entries*STRIDE and
          len(raw)==HEADER.size+size,"schema or size")
    inputs,targets,counts = [],[],[]
    previous = -1
    for i in range(HEADER.size,len(raw),STRIDE):
        code = int.from_bytes(raw[i:i+5],"little")
        n = int.from_bytes(raw[i+5:i+7],"little")
        y = code&1023
        check(0<n<=total-len(targets) and y<len(WORDS) and code>previous,
              "invalid count, label or order")
        previous = code
        x = contexts(tuple((code>>(10+6*j))&63 for j in range(5)))
        inputs.extend([x]*n)
        targets.extend([y]*n)
        counts.append(n)
    data = Local(tuple(inputs),np.array(targets))
    check(len(targets)==total and pack(data)==raw,"bad total or canonical form")
    return data,dict(bytes=len(raw),rows=total,unique=entries,singletons=counts.count(1),
                     header=HEADER.size)
