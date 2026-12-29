"""Create immutable hidden-state caches directly from the three tensor streams."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import time
import numpy as np
from ..stem_host_20261228.model import Stem
from ..forward_panel_20261229.commit import encode, windows, quant, token, require
from ..forward_panel_20261229.judge import read

SIZES = ("0.1B","0.5B","1B")


def produce(root, output, size):
    doc = read()
    keys = windows(doc["panel"])
    n = 24 if size=="0.1B" else 100
    m = Stem(root, size)
    chunks = []
    t = time.monotonic()
    for i in range(0,len(keys),n):
        part = keys[i:i+n]
        h,heads,end = m.forward(np.stack([encode(y) for y in part]))
        hidden = quant(h[:,-1])
        if size=="0.1B":
            for y,a in zip(part,hidden):
                require(sha256(a.tobytes()).hexdigest()==doc["forecasts"][token(y)][7],"prior representation")
        chunks.append(hidden)
        print(size,i,len(keys),round(time.monotonic()-t,2),flush=True)
    with np.load(root/"packed"/size/"factors.npz",allow_pickle=False) as src:
        w = src["heads.PRED.weight"][0]
        b = src["heads.PRED.bias"][0]
    require(b==.5,"PRED intercept")
    output.mkdir(exist_ok=True,parents=True)
    np.savez(output/(size+".npz"),h=np.concatenate(chunks),w=w,keys=np.asarray(keys,dtype=np.uint8),
             manifest=json.dumps(dict(size=size,identity=m.last_digest,batch=n,receipt=m.receipt()),sort_keys=True))


if __name__=="__main__":
    for s in sys.argv[3:] or SIZES:
        produce(Path(sys.argv[1]),Path(sys.argv[2]),s)
