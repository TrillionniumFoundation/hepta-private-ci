"""Generate a private compute input from pinned public A prefixes only."""
from base64 import b85encode
import json
from pathlib import Path
import struct
import sys
import zlib

from outside_fit import HERE,H
from outside_inputs import locked
from outside_grid import run


def derive(directory):
    records=[]
    for g,table in locked(directory).items():
        for n in range(1,len(table)+1):
            row=table[g[0]+str(n)]
            values=[max(-H,min(H,x)) for x in row["history"][16:48]]
            records.append([*values,*row["fit"]["d"],row["fit"]["rate"]])
    return records


def create(rows):
    raw=b"".join(struct.pack("<35i",*r) for r in rows)
    literal=b85encode(zlib.compress(raw,9))
    source=b"import base64,struct,zlib\nDATA=list(struct.iter_unpack('<35i',zlib.decompress(base64.b85decode("+repr(literal).encode()+b"))))\n"
    return source+(HERE/"outside_grid.py").read_bytes()


if __name__=="__main__":
    d,generated=map(Path,sys.argv[1:])
    data=derive(d)
    with generated.open("xb") as f:
        f.write(create(data))
    print(json.dumps(run(data,False),sort_keys=True,indent=2))
