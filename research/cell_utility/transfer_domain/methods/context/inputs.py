"""Build one-row views before observing the next assistant response."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import math

import numpy as np
from scipy.sparse import csr_matrix

from ...dialogue.events import tokens,call_names
from ...recursive.fit import require

N = 3649
VIEWS = dict(user=np.r_[0:1344,N-1],previous=np.r_[0:2624,N-1],
             cross=np.arange(N),assistant=np.r_[0:64,1344:2624,N-1])


@dataclass(frozen=True)
class View:
    turns: int
    calls: int
    since: int
    user: tuple
    previous: tuple


def extract(d):
    previous = ()
    ready = None
    turns = calls = last = 0
    for t in d["turns"]:
        if t["speaker"]=="USER":
            turns += 1
            ready = View(turns,calls,turns-last,tuple(tokens(t["utterance"])),previous)
            continue
        require(t["speaker"]=="SYSTEM","unknown speaker")
        labels = call_names(t)
        if ready is not None:
            yield ready,int(bool(labels))
        ready = None
        if labels:
            calls += len(labels)
            last = turns
        previous = tuple(tokens(t["utterance"]))


def keys(words):
    return set(words).union(a+" "+b for a,b in zip(words,words[1:]))


@lru_cache(maxsize=16384)
def signed(term,size):
    h = hashlib.sha256(term.encode("ascii")).digest()
    return int.from_bytes(h[:4],"little")%size, 1 if h[4]&1 else -1


def normalized(terms,size,offset):
    counts = {}
    for term in terms:
        key,sign = signed(term,size)
        counts[key] = counts.get(key,0)+sign
    scale = math.sqrt(sum(x*x for x in counts.values()))
    return [(offset+j,v/scale) for j,v in counts.items() if v]


def design(v):
    out = [(min(v.turns-1,15),1.),(16+min(v.calls,15),1.),
           (32+min(v.since-1,15),1.),
           (48+4*min(v.calls,3)+min(v.since-1,3),1.),(N-1,1.)]
    out.extend(normalized(keys(v.user),1280,64))
    out.extend(normalized(keys(v.previous),1280,1344))
    interaction = (a+"|"+b for a in set(v.user[:8]) for b in set(v.previous[:8]))
    out.extend(normalized(interaction,1024,2624))
    return sorted(out)


def matrix(views):
    ptr,index,data = [0],[],[]
    for v in views:
        for j,val in design(v):
            index.append(j)
            data.append(val)
        ptr.append(len(index))
    return csr_matrix((np.array(data),np.array(index,dtype=np.int32),np.array(ptr,dtype=np.int32)),
                      shape=(len(views),N))


def batch(items):
    views,labels,groups,ids = [],[],[],[]
    for i,d in enumerate(items):
        ids.append(d["dialogue_id"])
        for v,y in extract(d):
            views.append(v)
            labels.append(y)
            groups.append(i)
    return views,np.array(labels,dtype=int),np.array(groups,dtype=int),ids


def shift(vs,groups):
    from dataclasses import replace
    n = len(vs)
    size = np.bincount(groups)
    require(len(size)>1 and (size>0).all(),"no peer dialogue")
    # Match turn ordinal up to the last observed turn at the next dialogue.
    first = np.r_[0,np.cumsum(size)[:-1]]
    other = (groups+1)%len(size)
    indexes = first[other]+np.minimum(np.arange(n)-first[groups],size[other]-1)
    require((groups!=groups[indexes]).all(),"self donor")
    return [replace(v,previous=vs[j].previous) for v,j in zip(vs,indexes)]
