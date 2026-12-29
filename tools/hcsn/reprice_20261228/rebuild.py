"""Expand only the two edited heads and their unchanged PRED direction, without a base model."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

RESEARCH = Path(__file__).resolve().parents[3]/"research/hcsn_reprice_20261228"


def check(x,msg):
    if not x:
        raise ValueError(msg)


def digest(x):
    return sha256(x).hexdigest()


def recover(source,dest,receipts,core=None):
    raw = (source/"initial.bin").read_bytes()
    summary = json.loads((receipts/"summary.json").read_bytes())
    check(not summary["approved"] and summary["current"]=="initial" and
          digest(raw)==summary["initial"]==summary["restored"] and
          (source/"active.bin").read_bytes()==raw,"original not restored")
    w = np.frombuffer(raw,dtype="<f4").reshape(3,4,1025)
    if dest:
        dest.mkdir(exist_ok=False,parents=True)
        (dest/"initial.bin").write_bytes(raw)
        (dest/"active.bin").write_bytes(raw)
    total,frames = 0,0
    for label in ("validation","heldout"):
        ledger = json.loads((receipts/(label+".json")).read_bytes())
        meta = ledger["arms"]["physical"]["material"]
        r = (source/label/"recipes.npy").read_bytes()
        recipe = np.load(source/label/"recipes.npy",allow_pickle=False)
        n = ledger["worlds"]
        check(recipe.shape==(36,n,4,2) and recipe.dtype=="<f4" and digest(recipe.tobytes())==meta["recipes"]
              and meta["base"]==digest(raw) and meta["words"]==36*n*8200,"recipe")
        if dest:
            (dest/label).mkdir()
            (dest/label/"recipes.npy").write_bytes(r)
        for t,(params,pin) in enumerate(zip(recipe,meta["tick_digests"],strict=True)):
            if core is None:
                result = np.broadcast_to(w[:2],(n,2,4,1025)).copy()
                result[...,:-1] += params[:,None,:,0,None]*w[None,None,2,:,:-1]
                result[...,-1] += params[:,None,:,1]
            else:
                from .physical import render
                result = render(core,w,params)
            check(digest(result.tobytes())==pin,"wrong row")
            name = f"head_{t:02d}.bin"
            if (source/label/name).exists():
                check((source/label/name).read_bytes()==result.tobytes(),"raw mismatch")
            if dest:
                (dest/label/name).write_bytes(result.tobytes())
            total += result.size
            frames += 1
    return dict(frames=frames,words=total,bytes=4*total,native=core is not None,
                initial=digest(raw),restored=digest((source/"active.bin").read_bytes()))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("--receipts",type=Path,default=RESEARCH)
    p.add_argument("--output",type=Path)
    p.add_argument("--native",action="store_true")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        kernel = None
        if a.native:
            from .physical import Readout
            kernel = Readout(tmp)
        print(json.dumps(recover(a.source,a.output,a.receipts,kernel),indent=1,sort_keys=True))
