"""Produce only delayed block statistics on the owner of the authorized E6 snapshot."""
import json
from pathlib import Path
import sys

import numpy as np

from registered_native import snapshots
from registered_replay import verify

BASE = 20261226200


def callback(submitted,accepted):
    verify(submitted.shape==accepted.shape==(1024,) and
           submitted.dtype==accepted.dtype==np.dtype(bool),"binary completion")
    tag = np.where(accepted,submitted,~submitted)
    cc = np.bincount(tag[accepted].astype(np.int64),minlength=2)
    nn = np.bincount(tag.astype(np.int64),minlength=2)
    return [int(cc[0]),int(nn[0]),int(cc[1]),int(nn[1])]


def sample(matrix):
    q = np.asarray(matrix,dtype=np.float64)
    verify(q.shape==(2,2) and (q>0).all() and np.max(abs(q.sum(1)-1))<1e-10,"decoder")
    q = q/q.sum(1,keepdims=True)
    emit = np.array([[.9,.1],[.1,.9]]) @ q
    rows = []
    for i in range(16):
        rng = np.random.Generator(np.random.PCG64(BASE+i))
        blocks = []
        for j in range(64):
            truth = rng.random(1024)<(2*i+1)/32
            submitted = rng.random(1024)<emit[truth.astype(np.int64),1]
            received = submitted==truth
            counters = callback(submitted,received)
            verify(counters[1]==int((~truth).sum()) and counters[0]+counters[2]==int(received.sum()),
                   "block identity")
            blocks.append(counters)
        rows.append(blocks)
    return dict(schema="simulated-feedback.1",generators="PCG64",seed=BASE,
                completed=16*64*1024,rows=rows,private_sessions=False,training_input="block counts")


def run(source,archive):
    codec,bag = snapshots(source,archive)
    return sample(codec.decode_checkpoint(bag["original_complete_e6"].checkpoint)["confusion"])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
