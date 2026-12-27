"""Pack anonymous, sorted development contrasts. No raw time series or station labels."""
import base64
import json
from pathlib import Path
import sys
import zlib

import numpy as np

from route_margin import HERE,PAIR,workload,reference,digest,check


def make(root,january,hour,table,destination):
    rows,group,original = workload(root,january,hour)
    _,control = reference(january,hour,table)
    order = np.argsort(group,kind="stable")
    packed = b"".join(PAIR.pack(*row) for row in rows[order])
    data = dict(input=digest(packed),sizes=np.bincount(group).tolist(),controls=control.tolist(),
                payload=base64.b64encode(zlib.compress(packed,9)).decode("ascii"))
    source = (HERE/"route_device.py").read_bytes()
    check(source.count(b"EXAMPLES = None")==1)
    body = source.replace(b"EXAMPLES = None",b"EXAMPLES = "+json.dumps(data,separators=(",",":")).encode())
    check(len(body)<=256*1024)
    compile(body,"device.py","exec")
    with destination.open("xb") as f:
        f.write(body)
    check(destination.read_bytes()==body)
    return dict(job=digest(body),bytes=len(body),input=digest(packed),original=digest(original),
                source=digest(source),sizes=data["sizes"])


if __name__=="__main__":
    print(json.dumps(make(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
