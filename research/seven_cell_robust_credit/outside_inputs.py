"""Generate the bounded A-only inputs for the CJ06 correspondence check."""
from pathlib import Path
import json
import sys

from outside_fit import HERE,TRAIN,check,dump,hash_file,H

LOCK="2b0eeed4eac69ef19dd0bd4b97e7129e6a6860bbcf7edea10b996efb346aae86"


def locked(directory):
    path=HERE/"outside_lock.json"
    check(hash_file(path)==LOCK,"pre-test snapshot")
    snapshot=json.loads(path.read_bytes())
    check({k:hash_file(HERE/k) for k in snapshot["code"]}==snapshot["code"],"fit code")
    tables={}
    for g in TRAIN:
        path=directory/(g+".json")
        check(hash_file(path)==snapshot["groups"][g]["fit"],"frozen models")
        tables[g]=json.loads(path.read_bytes())
    return tables


def materialize(directory):
    rows=[]
    for g,table in locked(directory).items():
        for j in range(1,13):
            name=g[0]+str(j)
            item=table[name]
            fit=item["fit"]
            rows.append(dict(key=name,A=[max(-H,min(H,v)) for v in item["history"][16:48]],
                             delta=fit["d"],protocol=fit["protocol"]))
    return dump(dict(source=LOCK,rows=rows))


if __name__=="__main__":
    src,dest=map(Path,sys.argv[1:])
    with dest.open("xb") as f:
        f.write(materialize(src))
