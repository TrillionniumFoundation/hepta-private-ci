"""Place anonymous public benchmark features in four disjoint service shards."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys
from zlib import compress

import numpy as np

from dialogue_data import load
from prefix import HERE,require


def get(root,which):
    spec = json.loads((HERE/"dialogue_inputs.json").read_bytes())[which]
    return load(root,which,spec)


def bytes_for(train,index):
    rows = train.source%4==index
    xy = np.empty((int(rows.sum()),10),dtype=np.uint8)
    xy[:,:8] = np.packbits(train.x[rows,:64],axis=1,bitorder="little")
    xy[:,8] = train.y[rows]+2*train.held[rows]
    xy[:,9] = train.source[rows]
    require(len(xy)<65536 and (train.x[rows,64]==1).all(),"binary intercept")
    return xy.tobytes()


def main(root,folder):
    tr = get(root,"train")
    out = []
    for i in range(4):
        raw = bytes_for(tr,i)
        payload = compress(raw,9)
        b64 = b64encode(payload)
        (folder/("part%d.b64"%i)).write_bytes(b64)
        out.append(dict(rank=i,rows=len(raw)//10,sha256=sha256(raw).hexdigest(),
                        bytes=len(raw),compressed=len(payload),base64_bytes=len(b64)))
    require(len(tr.y)==sum(d["rows"] for d in out),"complete")
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
