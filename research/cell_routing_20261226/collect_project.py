"""Two locked 31-dimensional projectors. Save only compressed public synthetic landmarks."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock
import zlib

import numpy as np

from open_decoder import Engine,body,require
from open_source import Checkpoint
from three_learn import inputs
from three_panel import stamp

DIM = 31
UNIT = 256


def project(values,seed):
    a = np.asarray(values,np.float64)
    require(a.shape==(640,711 if seed==8301 else 1024) and seed in (8301,8302),"representation")
    rng = np.random.Generator(np.random.PCG64(seed))
    basis = 2*rng.integers(0,2,(a.shape[1],DIM),dtype=np.int8)-1
    v = a@basis.astype(np.float64)
    lengths = np.linalg.norm(v,axis=1,keepdims=True)
    v = 4*v/np.where(lengths==0,1,lengths)
    quant = np.rint(UNIT*v)
    require(np.isfinite(quant).all() and np.abs(quant).max()<=4*UNIT,"coordinate")
    return np.column_stack((quant,np.full(640,UNIT))).astype("<i2"),dict(
        basis=sha256(basis.tobytes()).hexdigest(),seed=seed,
        projection=sha256(v.astype("<f8").tobytes()).hexdigest(),
        blank=int((lengths==0).sum()),peak=float(np.max(np.abs(v-quant/UNIT))))


def encode(rows):
    raw = rows[:,:DIM].astype("<i2").tobytes()
    return dict(size=len(rows),digest=sha256(raw).hexdigest(),
                values=base64.b64encode(zlib.compress(raw,9)).decode("ascii"))


def lexical():
    items,vocab,x = inputs()
    return project((x[:,:-1]!=0).astype(np.float64),8301)


def run(folder,lib,dest):
    proof = stamp()
    bank = Checkpoint(folder,"q")
    items,_,_ = inputs()
    raw = []
    def one(i):
        ids = bank.encode(items[i][1])
        return len(ids),device.prefill(bank.embeds(ids)).mean(axis=0,dtype=np.float64)

    with Engine(lib,bank.shape,bank) as device:
        tick = clock()
        for i in range(len(items)):
            raw.append(one(i))
        ns = clock()-tick
        for i in (0,17,127,128,317,639):
            require(np.array_equal(one(i)[1],raw[i][1]),"device repetition")
    values,profile = project([v for n,v in raw],8302)
    lex,other = lexical()
    report = dict(catalog=proof,tokens=sum(n for n,v in raw),ns=ns,other=other,profile=profile,
                  lexical=sha256(lex.tobytes()).hexdigest(),matrix=sha256(values.tobytes()).hexdigest())
    dest = Path(dest)
    dest.mkdir(mode=0o700)
    for name,src in (("train",encode(values[:128])),("eval",encode(values[128:])),("info",report)):
        payload = body(src)+b"\n"
        (dest/("collect_"+name+".json")).write_bytes(payload)
        print(name,len(payload),sha256(payload).hexdigest(),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
