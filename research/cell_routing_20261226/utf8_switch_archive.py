"""Build local traces to compare a full switch at identical prefixes. Do not publish outputs."""
from hashlib import sha256
import json
import numpy as np
from pathlib import Path
import sys
from massive_panel import digest,require
from utf8_route_dense import record
from utf8_split_history import bits
from utf8_switch_trial import models

from utf8_switch_fixture import verified


def main(lib,a,b,prior,folder,out):
    cells,network,panels=models(lib,a,b,prior,folder)
    raw=(out/"utf8_switch_trial.json").read_bytes()
    doc=verified(raw)
    for part,(ids,words,flags,classes) in panels.items():
        saved=(out/(part+".switch")).read_bytes()
        require(sha256(saved).hexdigest()==doc[part]["rows"] and
                digest(words)==doc[part]["phrases"] and digest(ids)==doc[part]["ids"],"same")
        old,rows=json.loads(saved)
        require(flags==old,"keep")
        values=[]
        for text,(n,loss,_,_) in zip(words,rows,strict=True):
            h=record(cells,text)
            require(len(h)==n and bits(h[-1][1:11])==loss,"dense")
            values.extend(h)
        with Path(part+".npz").open("xb") as f:
            np.savez(f,n=[r[0] for r in rows],data=np.array(values),keep=old,
                x=np.frombuffer(b"".join(w.encode() for w in words),dtype=np.uint8),
                full=[r[1] for r in rows],reference=np.array([r[2] for r in rows]))
        print(part,len(words),len(values),flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
