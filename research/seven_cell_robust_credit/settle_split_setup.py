"""Prepare disjoint phase stores. The only export from B is a 40-question public manifest."""
import json
import os
from pathlib import Path
import sys

from cache_tasks import encoded,require,sample,tasks
from quarter_bare import mapped
from sensor_routes import LOCK,split,thresholds
from settle_payer import initialise
from settle_store import install,token

ASSIGNMENTS = {"clock":"bb302ba0db34708f1378d2f31efe4499586a6be1ea9a70d7866a7724fd22d091",
               "value":"3e474481e917baf46163d886b3a766e35b30c0b61a238d170f9555e4cab2c6e6"}


def prepare(archive,native,root,mode,role):
    require(role in ("AC","B") and mode in ASSIGNMENTS,"scope")
    cuts = [[] for _ in range(8)] if mode=="clock" else [[8,28,54,84,122,176,267]]
    data = {p:tasks(archive,p)[0] for p in role}
    if role=="AC":
        require(thresholds(mode,[(i,t.x) for i,g in enumerate(data["A"]) for t in g])==cuts,"A thresholds")
    handles = []
    try:
        bit = mapped(native,LOCK,"sensor",handles)["sensor_bit"]
        groups = {p:split(mode,cuts,data[p],bit) for p in role}
    finally:
        while handles:
            os.close(handles.pop())
    rows = []
    for slot in range(8):
        if role=="AC":
            rows.append(sample(groups["A"][slot],3)+[None]*5+groups["C"][slot][:1])
        else:
            rows.append([None]*3+sample(groups["B"][slot],5)+[None])
    install(root,mode,rows,role)
    partial = json.loads((root/"assignment").read_bytes())
    for phase,pin in partial["pins"].items():
        initialise(root/phase,pin)
    if role=="B":
        public = encoded([mode,[row[3:8] for row in partial["ids"]]])
        with (root/"public").open("xb") as fd:
            fd.write(public)
        return token(public)
    return token(encoded(partial["ids"]))


def combined(root,raw):
    slices = json.loads(raw)
    mode,questions = slices
    here = json.loads((root/"assignment").read_bytes())
    require(raw==encoded(slices) and mode==here["mode"] and set(here["pins"])==set("AC"),"mode")
    ids = []
    for row,part in zip(here["ids"],questions,strict=True):
        require(row[3:8]==[None]*5 and len(part)==5,"B references")
        ids.append(row[:3]+part+row[8:])
    require(token(encoded(ids))==ASSIGNMENTS[mode],"assignment")
    return ids


if __name__=="__main__":
    os.umask(0o077)
    z,native,folder,mode,phases = sys.argv[1:]
    print(prepare(Path(z),Path(native),Path(folder),mode,phases))
