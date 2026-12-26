"""Post hoc monthly aggregates. Day resets let a fixed calendar use the recorded routes."""
from pathlib import Path
import json
import struct
import sys

from share_core import HERE, W, require, digest, encode


def group(stage,folder):
    ledger=json.loads((HERE/("receipt_runs_"+stage+".json")).read_bytes())
    reports=json.loads((HERE/("receipt_"+stage+".json")).read_bytes())["methods"]
    output={}
    for arm,bills in ledger["arms"].items():
        p=folder/(arm+".jsonl")
        require(digest(p)==bills["file"],"audited raw file")
        sums={name:[[0]*4 for _ in range(12)] for name in reports[arm]}
        with p.open("rb") as f:
            for buf in f:
                city,stamp,k,idx,raw,pred,received=json.loads(buf)
                month=stamp//10000%100
                marker,slot,value=struct.unpack(">4sQI",bytes.fromhex(received[-1]))
                require(slot==stamp and 1<=month<=12,"month")
                y=None if value==4294967295 else int(value>=75000)
                row=sums[city][month-1]
                row[0]+=len(received)
                row[1]+=0 if y is None else (pred-W*y)**2
                row[2]+=int(y is not None)
                row[3]+=1
        for name,rows in sums.items():
            original=reports[arm][name]
            require([sum(v) for v in zip(*rows,strict=True)]==
                    [original[k] for k in ("reads","squared","verified","queries")],"annual total")
        output[arm]=sums
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(b=group("b",Path(sys.argv[1])),c=group("c",Path(sys.argv[2])))))
