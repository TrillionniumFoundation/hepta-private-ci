"""Only customer words, prior predicted action and customer-block index are features."""
from collections import Counter
from hashlib import sha256,blake2b
from itertools import groupby
import json
import re
import numpy as np
from .archive import need

EMPTY = ""
D = 384
STEPS = 16


def words(text):
    # Discard mixed alphanumerics, collapse all placeholder types and split punctuation.
    clean = re.sub(r"<[^<>]*>"," < > ",text.lower())
    return tuple(w for w in re.findall(r"<|\w+",clean) if w=="<" or (w.isascii() and w.isalpha()))


def session(row):
    chunks = []
    for user,g in groupby(row["delexed"],lambda x:x["speaker"]=="customer"):
        parts = list(g)
        need(all(r["speaker"] in ("customer","agent","action") for r in parts),"speaker")
        if user:
            chunks.append((tuple(w for r in parts for w in words(r["text"])),None))
        elif chunks:
            labels = [r["targets"][2] for r in parts if r["speaker"]=="action"]
            need(all(type(v) is str and v for v in labels),"action class")
            chunks[-1] = (chunks[-1][0],labels[0] if labels else EMPTY)
    ident = sha256(json.dumps([x for x,y in chunks],separators=(",",":")).encode()).digest()
    return ident,[(x,y) for x,y in chunks if y is not None]


def bucket(index,width):
    h = int.from_bytes(blake2b(index.encode(),digest_size=8).digest(),"little")
    return h%width,1 if h>>63 else -1


def put(counts,key,width):
    i,sign = bucket(key,width)
    counts[i] += sign


def tokens(blocks):
    seen = Counter()
    x = np.zeros((len(blocks),D),np.float32)
    for j,(terms,label) in enumerate(blocks):
        active = Counter()
        for i,s in enumerate(terms):
            put(active,"u "+s,256)
            put(seen,"p "+s,128)
            if i:
                put(active,"b "+terms[i-1]+" "+s,256)
        for counts,offset in ((active,0),(seen,256)):
            for k,v in counts.items():
                x[j,k+offset] = min(2,max(-2,v))
    return x


def prepare(dataset,classes=None):
    train = classes is None
    panels = [session(row) for row in dataset]
    if train:
        classes = sorted({y for _,s in panels for _,y in s})
    need(classes[0]==EMPTY and len(set(classes))==len(classes),"label system")
    ids = {y:i for i,y in enumerate(classes)}
    rows,ys,shards,sizes,hashes = [],[],[],[],[]
    for key,seq in panels:
        if not seq:
            continue
        rows.append(tokens(seq))
        ys.extend(ids.get(y,-1) for _,y in seq)
        sizes.append(len(seq))
        shards.append(key[0]%8)
        hashes.append(key)
    data = dict(x=np.concatenate(rows),y=np.array(ys,dtype=np.int32),
                sizes=np.array(sizes,dtype=np.int32),shard=np.array(shards),
                hashes=np.array(hashes,dtype="V32"))
    return data,classes,len(dataset)-len(rows)


def active(data,subset,k):
    use = np.isin(data["shard"],subset)
    sizes = data["sizes"][use]
    keep = np.repeat(use,data["sizes"])
    old = data["y"][keep]
    remap = np.unique(old)
    need(remap[0]==0 and remap[-1]<k,"training label")
    y = np.searchsorted(remap,old)
    parts = np.repeat(data["shard"][use],sizes)
    position = np.arange(len(y))-np.repeat(np.cumsum(sizes)-sizes,sizes)
    prev = np.roll(y,1)
    prev[position==0] = len(remap)
    return frame(data["x"][keep],position,prev,len(remap)),y,parts,remap


def frame(x,position,prev,k):
    # Slot k is start, k+1 unknown. Last column is the intercept.
    width = D+k+2+STEPS+1
    flat = np.zeros((len(x),width),np.float32)
    flat[:,:D] = x
    row = np.arange(len(x))
    flat[row,D+prev] = 2
    flat[row,D+k+2+np.minimum(position,STEPS-1)] = 2
    flat[:,-1] = 1
    return flat


def identity(*arrays):
    h = sha256()
    for a in arrays:
        h.update(str((a.dtype.str,a.shape)).encode())
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()
