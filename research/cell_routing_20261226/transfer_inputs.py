"""Stable evaluation order and label-free feature transforms for the additional 512 rows."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import permutations
import json
from math import factorial

import numpy as np

from circuit_panel import questions
from mix_panel import novel
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples,extract,features

PIN = "763e63a4cb8834b6a9b0827907c73cca600bd6273ee32182fc4f2183252c6fea"


def digest(s):
    return sha256(body(s)).hexdigest()


def fresh():
    raw = (BASE/"transfer_words.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"expressions")
    rows = []
    for name,pattern,join,terms in json.loads(raw):
        for n in range(1,5):
            for order in permutations(range(4),n):
                query = pattern.format(join.join(terms[t] for t in order))
                goal = "".join(LETTERS[t] for t in sorted(order))
                rows.append((name,query,goal))
    old = {q for p,q,y in list(examples())+questions()+novel()}
    inputs = {q for p,q,y in rows}
    require(len(inputs)==len(rows)==512 and len(old)==2702 and not old&inputs,"new text")
    return rows


def data():
    return list(examples())[:64]+fresh()


def dictionary(items):
    vocab,_ = features(list(examples()))
    z = []
    for tag,x,y in items:
        keys = extract(x)
        z.append([int(v in keys) for v in vocab])
    return np.asarray(z,np.int64)


def pack(y):
    return sum(1<<LETTERS.index(t) for t in y)


def upper(keys,rows):
    buckets = defaultdict(Counter)
    for k,(_,x,y) in zip(keys,rows,strict=True):
        buckets[k][y] += 1
    raw = sum(max(c.values()) for c in buckets.values())
    weighted = sum(max(24*n//factorial(len(y)) for y,n in c.items()) for c in buckets.values())
    return [len(rows),len(buckets),sum(len(c)>1 for c in buckets.values()),raw,weighted]


def report(z,items):
    require(z.shape==(576,245) and len(items)==len(z),"input")
    rows = items[64:]
    keys = [np.packbits(v).tobytes() for v in z[64:]]
    splits = {}
    for i in range(0,512,64):
        group = rows[i:i+64]
        name = group[0][0]
        require(name not in splits and all(k==name for k,q,y in group),"panels")
        splits[name] = upper(keys[i:i+64],group)
    return dict(ordered=digest(items),source=PIN,train_rows=len(set(v.tobytes() for v in z[:64])),
                blank=int((z[64:].sum(axis=1)==0).sum()),all=upper(keys,rows),groups=splits)


if __name__=="__main__":
    samples = data()
    print(body(report(dictionary(samples),samples)).decode())
