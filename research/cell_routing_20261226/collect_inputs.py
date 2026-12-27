"""Generate per-rank training fixtures and shared public eval representations. No evaluation goals."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

from collect_project import DIM,UNIT,lexical
from collect_stats import body,digest,need
from open_decoder import BASE
from three_audit import accepted,read
from three_panel import TEACHERS,stamp
from transfer_inputs import pack

LOCK = "65a2f26e035a55b8f406224692e548454897b81dd14741e53a1ff7cac3337d62"


def decode(doc,n):
    raw = zlib.decompress(base64.b64decode(doc["values"],validate=True))
    need(n==doc["size"] and sha256(raw).hexdigest()==doc["digest"] and
         len(raw)==2*DIM*n,"projected rows")
    x = np.frombuffer(raw,dtype="<i2").reshape(n,DIM)
    need(np.abs(x.astype(np.int32)).max()<=4*UNIT,"bound")
    return np.column_stack((x,np.full(n,UNIT,dtype="<i2"))).astype("<i2")


def arrays():
    raw = (BASE/"collect_info.json").read_bytes()
    doc = json.loads(raw)
    need(sha256(raw).hexdigest()==LOCK and doc["catalog"]==stamp(),"pinned profile")
    lex,meta = lexical()
    need(doc["other"]["basis"]==meta["basis"] and doc["lexical"]==sha256(lex.tobytes()).hexdigest(),
         "lexical map")
    matrices = [decode(json.loads((BASE/f"collect_{k}.json").read_bytes()),n)
                for k,n in (("train",128),("eval",512))]
    q = np.vstack(matrices)
    need(doc["matrix"]==sha256(q.tobytes()).hexdigest(),"semantic map")
    return lex.tolist(),q.tolist()


def split(x,q,logs,profile):
    need(len(x)==len(q)==640 and all(len(logs[k])==128 for k in TEACHERS),"data")
    tests = [x[128:],q[128:]]
    groups = [[] for r in range(4)]
    for i in range(128):
        actions = [pack(logs[k][i] or "") for k in TEACHERS]
        groups[i//16%4].append([i,x[i],q[i],actions])
    cluster = dict(version=1,source=profile,transforms=LOCK,query=digest(tests),ranks=[digest(g) for g in groups])
    return tests,[dict(scope=cluster,rank=i,rows=g) for i,g in enumerate(groups)]


def fixtures(src):
    verified = json.loads((Path(src)/"three_ledger.json").read_bytes())
    logs = accepted(read(src),verified)
    return split(*arrays(),logs,digest(verified))


if __name__=="__main__":
    tests,parts = fixtures(sys.argv[1])
    folder = Path(sys.argv[2])
    folder.mkdir(mode=0o700)
    (folder/"queries.json").write_bytes(body(tests)+b"\n")
    for part in parts:
        (folder/("rank_"+str(part["rank"])+".json")).write_bytes(body(part)+b"\n")
    print(digest(parts[0]["scope"]))
