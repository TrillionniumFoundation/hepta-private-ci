"""Causal sparse text, aligned to the previously frozen raw source and decisions."""
from array import array
from hashlib import sha1, sha256
import json
import math
from pathlib import Path
import sys
import zlib

import numpy as np
from scipy import sparse

from .score import HERE
from .source import K, git, need, words, names, get, index
from .quadratic import clock, interval

BINS = 1024
CONTEXT = 4*BINS
SIZE = CONTEXT+32+4
CUTS = (0,BINS,2*BINS,3*BINS,CONTEXT,CONTEXT+32)


def encode(x, old, last, step):
    ids, vectors = [], []
    for g,s in enumerate((x,old)):
        for j,tokens in enumerate((s, (a+" "+b for a,b in zip(s,s[1:])))):
            cols = sorted({zlib.crc32(t.encode())%BINS for t in tokens})
            if cols:
                ids.extend(CUTS[2*g+j]+i for i in cols)
                vectors.extend([1/math.sqrt(len(cols))]*len(cols))
    ids.extend([CONTEXT+last,CONTEXT+11+min(step,9),CONTEXT+21+min(len(x)//3,6),
                CONTEXT+28+min(len(old)//5,3)])
    vectors.extend([.5]*4)
    for j,num in enumerate([min(len(x),32)/32,min(len(old),48)/48,min(step,16)/16,1.]):
        if num:
            ids.append(CONTEXT+32+j)
            vectors.append(num)
    return ids,vectors


def sequence(data):
    turns = data["utterances"]
    key = tuple(" ".join(words(t["text"])) for t in turns if t["speaker"]=="user")
    digest = sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest()
    result = []
    last,old = K,[]
    for i,t in enumerate(turns[:-1]):
        if t["speaker"]!="user" or turns[i+1]["speaker"]!="assistant":
            continue
        features = encode(words(t["text"]),old,last,len(result))
        stop = i+1
        actions = names(t)
        while stop<len(turns) and turns[stop]["speaker"]=="assistant":
            actions.extend(names(turns[stop]))
            stop += 1
        last = actions[0] if actions else 0
        need(0<=last<K)
        old = words(turns[stop-1]["text"])
        result.append((features,last))
    return digest,result


def materialize(raw,ref):
    ids,values = array("i"),array("d")
    ptr = [0]
    labels,keys,offset = [],[],[0]
    for dialog in json.loads(raw):
        key,rows = sequence(dialog)
        if not rows:
            continue
        keys.append(key)
        for (cols,x),y in rows:
            ids.extend(cols)
            values.extend(x)
            labels.append(y)
            ptr.append(len(ids))
        offset.append(len(labels))
    need(np.array_equal(np.asarray(offset),ref["offset"]))
    need(np.array_equal(np.asarray(keys),ref["keys"]))
    need(np.array_equal(np.asarray(labels),ref["y"][:,0]))
    mat = sparse.csr_matrix((np.asarray(values),np.asarray(ids),np.array(ptr)),shape=(len(labels),SIZE))
    need(mat.has_canonical_format and mat.indptr.dtype==np.int32 and np.isfinite(mat.data).all())
    return mat


def identity(mat):
    h = sha256()
    for a,d in [(mat.indptr,"<i4"),(mat.indices,"<i4"),(mat.data,"<f8")]:
        h.update(a.astype(d,copy=False).tobytes())
    return dict(rows=mat.shape[0],width=mat.shape[1],nnz=mat.nnz,sha256=h.hexdigest())


def prepare(repo,objects,root,split):
    need(split in ("train","test"))
    indices = range(16) if split=="train" else range(16,20)
    doc = "train" if split=="train" else "holdout"
    need(json.loads((root/split/"manifest.json").read_bytes())==json.loads((HERE/(doc+".json")).read_bytes()))
    dst = root/("wide_"+split)
    dst.mkdir(exist_ok=False)
    start = clock()
    keys = index(repo)
    records = {}
    for i in indices:
        raw = git(objects,"cat-file","blob",keys[i])
        need(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==keys[i])
        mat = materialize(raw,get(root,i))
        sparse.save_npz(dst/f"{i}.npz",mat,compressed=False)
        records[i] = identity(mat)
    duration = interval(start)
    (dst/"manifest.json").write_text(json.dumps(records,indent=2,sort_keys=True)+"\n")
    print(json.dumps(duration))


def load(root,i):
    name = "wide_train" if i<16 else "wide_test"
    loc = root/name
    m = sparse.load_npz(loc/f"{i}.npz")
    need(identity(m)==json.loads((HERE/(name+".json")).read_bytes())[str(i)])
    return m,get(root,i)


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
