"""Pack four public training shards. The receiver must reconstruct the new messages itself."""
from hashlib import sha256
import json
import lzma
from pathlib import Path
from struct import pack
import sys

import numpy as np

from argument_stage import load
from field_planes import MASK
from method_stage import sources
from prefix import require


def encode(total,raw,field_group,fields,rank):
    rows = bytearray()
    n = 0
    for j in fields:
        i,k = int(total.bound[j]),int(total.bound[j+1])
        t = int(total.target[j])-i if total.target[j]>=0 else 255
        require(int(field_group[j])%4==rank and 1<=k-i<=64 and (t==255 or 0<=t<k-i),"field")
        rows.extend(pack("<HBB",int(field_group[j]),k-i,t))
        rows.extend(raw[i:k].tobytes())
        n += k-i
    return pack("<4sIII",b"FP01",rank,len(fields),n)+MASK.tobytes()+rows,n


def main(src,dest):
    d = load(src,"train")
    groups = np.repeat(d.group[d.call],np.diff(d.field_end))
    require(np.all(d.target>=-1) and np.all(np.diff(groups)>=0) and groups.max()<65536,"training only")
    raw = np.packbits(d.x,axis=1,bitorder="little")
    out = dict(code=sources(("field_pack.py","field_planes.py","argument_stage.py")),parts=[])
    for j in range(4):
        ix = np.flatnonzero(groups%4==j)
        plain,n = encode(d,raw,groups,ix,j)
        archive = lzma.compress(plain,preset=3)
        require(lzma.decompress(archive)==plain,"archive")
        (dest/f"part{j}.xz").write_bytes(archive)
        out["parts"].append(dict(rank=j,fields=len(ix),values=n,size=len(plain),xz=len(archive),
                                 archive=sha256(archive).hexdigest(),raw=sha256(plain).hexdigest()))
    require(sum(v["values"] for v in out["parts"])==len(d.x),"partition")
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
