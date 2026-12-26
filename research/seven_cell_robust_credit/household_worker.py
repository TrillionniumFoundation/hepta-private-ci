"""Only load the active model per group and one policy's own inputs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

from household_train import sources
from london_index import from_time
from memory_context import features
from meter_source import HERE,check,packed
from quarter_bare import mapped
from weekly_frozen import infer,load
from weekly_swap import LOCK,select

FREEZE = "1f0ac6a1bedd5c62a3a9de8c01dcf2997fd1472b3428a2b434767cb94ca36d6e"


def book(root,key):
    data = (HERE/"household_fits.json").read_bytes()
    check(sha256(data).hexdigest()==FREEZE,"pinned comparison")
    commitment = json.loads(data)[key[0]]["reports"][key[1]]
    raw = (root/(key+".train.json")).read_bytes()
    check(sha256(raw).hexdigest()==commitment,"training file")
    record = json.loads(raw)
    check(record["wave"]==int(key[0]) and record["arm"]==key[1] and record["frozen"]==sources(),"training inputs")
    return record["groups"],commitment


def serve(root,weekly,key):
    entries,_ = book(root,key)
    forests = []
    for g,entry in enumerate(entries):
        source = root/key/f"group{g}"
        check(not source.is_symlink() and source.stat().st_size==entry["size"],"file")
        forests.append(load(source,entry["artifact"],35))
    first = from_time(int(key[0])).weekday()
    fds = []
    history = {}
    try:
        kernel = mapped(weekly,LOCK,"weekly",fds)["weekly_key"]
        for i in range(50):
            packet = json.loads(sys.stdin.buffer.readline(65536))
            check(set(packet)=={"cache","sequence"} and packet["sequence"]==i,"sequence")
            g = i%10
            entry = entries[g]
            design = []
            reference = []
            for (col,p,h),name,row in zip(entry["prices"],entry["views"],packet["cache"],strict=True):
                check(len(row)==29 and row[0]==col and all(type(v)==int and 0<=v<2**53 for v in row),"input")
                x = row[1:]
                past = history.setdefault(col,[])
                check(len(past)==i//10,"memory")
                design.append(features(x,past,p,first)[name])
                reference.append([int(v>h) for v in x])
                past.append(x)
            predicted = infer("extra_direct",forests[g],np.vstack(design)).tolist()
            choices = [select(kernel,score,[0]*28,base)[0]
                       for score,base in zip(predicted,reference,strict=True)]
            sys.stdout.buffer.write(packed(dict(sequence=i,rank=predicted,bits=choices)))
            sys.stdout.buffer.flush()
        check(not sys.stdin.buffer.read(1) and len(history)==370,"completion")
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    serve(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
