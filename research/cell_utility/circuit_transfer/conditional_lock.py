"""Freeze label-independent action candidates at each two-source node."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

import numpy as np
import sparse_replay as b

s,m,check = b.ss,b.m,b.check
PAIRS = (3,5,6)
SINGLE = (1,2,4)
THRESHOLDS = ((0,1),(1,4),(1,2),(1,1),(2,1),(4,1),(8,1))
MODES = ("none","either","both","lower","upper")
RULES = [("wait",False,0,1)]+[(mode,both,n,d) for mode in MODES
                               for both in (False,True) for n,d in THRESHOLDS]
N,OLD = 8640,472
ROWS = N+OLD
COUNT = 8+len(PAIRS)*len(RULES)


def candidates(parent,pair,lower,upper,supported):
    """Only these four score arrays and the current training support enter the rule."""
    check(len(parent)>0 and parent.shape==pair.shape==lower.shape==upper.shape)
    check(parent.shape[1]==len(supported) and supported.dtype==np.bool_)
    for table in (parent,pair,lower,upper):
        check(table.dtype==np.int64 and table.min()>=-(2**62) and table.max()<2**62)
    base,winner = (a.argmax(axis=1) for a in (parent,pair))
    row = np.arange(len(base))
    price = parent[row,base]-parent[row,winner]
    advantage = pair[row,winner]-pair[row,base]
    lo,hi = [a.argmax(axis=1)==winner for a in (lower,upper)]
    backed = supported[base]&supported[winner]
    agree = dict(none=np.ones(len(lo),bool),either=lo|hi,both=lo&hi,lower=lo,upper=hi)
    check(np.all(price>=0) and np.all(advantage>=0))
    # Explicit arbitrary-precision cross-products, including near the signed-64 boundary.
    if max(int(price.max()),int(advantage.max()))>s.MAX//8:
        price,advantage = price.astype(object),advantage.astype(object)
    ratio = {(n,d):advantage*d>=price*n for n,d in THRESHOLDS}
    output = [base]
    for mode,require,n,d in RULES[1:]:
        choose = agree[mode]&ratio[n,d]
        if require:
            choose &= backed
        output.append(np.where(choose,winner,base))
    return np.array(output,dtype="u1")


def record(table):
    check(table.shape==(COUNT,ROWS) and table.dtype==np.uint8 and table.max()<60)
    check(np.all(table[:,:OLD]==table[0,:OLD]))
    check(len(RULES)==71 and len(set(RULES))==len(RULES))
    digest = m.digest({str(k):table[k,OLD:].tolist() for k in range(8)})
    fixed = json.loads((m.HOME/"sparse_score.json").read_bytes())
    check(digest==fixed["actions"]==fixed["prior"])
    for i,k in enumerate(PAIRS):
        pos = 8+i*len(RULES)
        check(np.array_equal(table[pos],table[0]) and np.array_equal(table[pos+1],table[k]))
        check(np.all((table[pos:pos+71]==table[k])|(table[pos:pos+71]==table[0])))
    return dict(sha256=sha256(table.tobytes()).hexdigest(),shape=list(table.shape),
                anchors=OLD,reference=digest,menu=m.digest(RULES),pairs=list(PAIRS),
                row_sha256=[sha256(x.tobytes()).hexdigest() for x in table])


def make(paths):
    # The upstream loader also decodes public labels. They never enter candidates().
    data = b.dataset(*paths)
    z = s.encode_inputs(data[5])
    score = []
    for k in range(8):
        p,w = s.weights(*b.model_at(data,k))
        score.append(s.scores(z,p,w))
    rows = [np.array([a.argmax(axis=1) for a in score],dtype="u1")]
    for k in PAIRS:
        lo,hi = [bit for bit in SINGLE if bit&k]
        keys = sorted(set(data[4][lo]).union(data[4][hi]))
        supported = np.zeros(60,dtype=bool)
        supported[data[1][keys]] = True
        rows.append(candidates(score[0],score[k],score[lo],score[hi],supported))
    return np.vstack(rows)


def freeze(paths,path):
    table = make(paths)
    receipt = record(table)
    with path.open("xb") as f:
        f.write(table.tobytes())
        f.flush()
        os.fsync(f.fileno())
    check(sha256(path.read_bytes()).hexdigest()==receipt["sha256"])
    return receipt


def restore(path):
    data = path.read_bytes()
    check(len(data)==ROWS*COUNT)
    table = np.frombuffer(data,dtype="u1").reshape(COUNT,ROWS)
    expected = json.loads((m.HOME/"conditional_lock.json").read_bytes())
    check(expected==record(table))
    return table[:,OLD:]


if __name__=="__main__":
    print(m.encode(freeze(list(map(Path,sys.argv[1:5])),Path(sys.argv[5]))).decode())
