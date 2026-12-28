"""Check ownership, withdrawal and next-symbol probability tables."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

import numpy as np

from .data import BASE,WIDTHS,ROWS,VOCAB,HERE,END,stream,require

MODEL = (ROWS,VOCAB)
LIMIT = 1<<31


def encode(owner,matrix):
    require(0<=owner<8 and matrix.shape==MODEL and matrix.dtype==np.int64 and
            matrix.min()>=0 and matrix.max()<LIMIT,"range")
    flat = matrix.ravel()
    ix = np.flatnonzero(flat)
    return struct.pack("<4sII",b"GEN1",owner,len(ix))+np.column_stack(
        (ix,flat[ix])).astype("<u4").tobytes()


def validate(x):
    n = int(x[0].sum())
    require(x.shape==MODEL and n<LIMIT and x.min()>=0 and all(
        np.array_equal(x[o:o+w].sum(axis=0),x[0]) for o,w in zip(BASE,WIDTHS)),
        "inconsistent marginals")


def receive(raw,owner):
    require(len(raw)>=12,"short")
    tag,i,n = struct.unpack_from("<4sII",raw)
    require(tag==b"GEN1" and i==owner and 0<=i<8 and 1<=n<=ROWS*VOCAB and
            len(raw)==12+8*n,"envelope")
    ix,col = np.frombuffer(raw,"<u4",offset=12).reshape(n,2).T
    require(int(ix[-1])<ROWS*VOCAB and np.all(ix[1:]>ix[:-1]) and
            col.min()>0 and col.max()<LIMIT,"order or count")
    out = np.zeros(MODEL,dtype=np.int64)
    out.ravel()[ix] = col
    validate(out)
    return out


def update(matrix,panel):
    for ix in panel.ids:
        np.add.at(matrix,(ix,panel.answer),1)


def independent(x,p):
    # Collapse a combined row/target ID, avoiding scatter-with-repetition.
    for index in p.ids:
        ids,freq = np.unique(index*VOCAB+p.answer,return_counts=True)
        x.ravel()[ids] += freq


class Pool:
    def __init__(self):
        self.current = np.zeros(MODEL,dtype=np.int64)
        self.ledger = {}

    def add(self,slot,raw):
        require(slot not in self.ledger,"occupied owner")
        y = receive(raw,slot)
        require(self.current[0].sum()+y[0].sum()<LIMIT,"aggregate exceeds profile")
        self.current += y
        self.ledger[slot] = raw

    def remove(self,slot):
        raw = self.ledger[slot]
        self.current -= receive(raw,slot)
        del self.ledger[slot]
        validate(self.current)


def learn(repo):
    start = time.process_time_ns()
    matrices = np.zeros((8,*MODEL),dtype=np.int32)
    whole = np.zeros(MODEL,dtype=np.int64)
    retained = np.zeros_like(whole)
    counts = np.zeros((8,3),dtype=np.int64)
    seen = set()
    check = feature_cpu = update_cpu = 0
    last = time.process_time_ns()
    excluded = 3
    total = 0
    for i,p in stream(repo,"train"):
        owner = i%8
        total += len(p.answer)
        require(total<LIMIT,"overflow guard")
        counts[owner] += [int(p.group.max()+1),len(p.strings),len(p.answer)]
        seen.update(p.strings)
        tick = time.process_time_ns()
        feature_cpu += tick-last
        update(matrices[owner],p)
        nxt = time.process_time_ns()
        update_cpu += nxt-tick
        independent(whole,p)
        if owner!=excluded:
            independent(retained,p)
        last = time.process_time_ns()
        check += last-nxt
    require(counts[:,1].sum()==164982 and counts[:,0].sum()==16142,"training examples")
    wire = [encode(i,m.astype(np.int64)) for i,m in enumerate(matrices)]
    del matrices
    merged = Pool()
    snapshots = {}
    for i,raw in enumerate(wire):
        merged.add(i,raw)
        if i+1 in (1,2,4):
            snapshots[str(i+1)] = merged.current.copy()
    require(np.array_equal(merged.current,whole),"central")
    merged.remove(excluded)
    require(np.array_equal(merged.current,retained),"deletion")
    snapshots["removed"] = retained
    merged.add(excluded,wire[excluded])
    require(np.array_equal(merged.current,whole),"restoration")
    del merged
    reverse = Pool()
    for i in reversed(range(8)):
        reverse.add(i,wire[i])
    require(np.array_equal(reverse.current,whole),"order")
    snapshots["8"] = whole
    elapsed = time.process_time_ns()-start
    return snapshots,seen,dict(counts=counts.tolist(),rows=ROWS,alphabet=VOCAB,owner=excluded,
        unique=len(seen),steps=int(whole[0].sum()),responses=int(whole[0,END]),
        bytes=[len(b) for b in wire],dense_i32=8*ROWS*VOCAB*4,
        cells_checked=ROWS*VOCAB,order=True,removed=True,restored=True,
        training_definition={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest()
                             for n in ("PLAN.md","counts.py","data.py")},
        cpu_ns=dict(total=elapsed,features=feature_cpu,update=update_cpu,independent=check,
                    remaining=elapsed-feature_cpu-update_cpu-check))


if __name__=="__main__":
    print(json.dumps(learn(Path(sys.argv[1]))[-1],indent=2,sort_keys=True))
