"""Regenerate the hashes of all typed SDK observations, independently of the runner."""
from hashlib import sha256
from pathlib import Path
import sys

from massive_capture import PANEL,TEXT
from massive_data import KEYS,TOTAL,checked,dataset
from massive_live import cases
from massive_panel import body,digest,require
from massive_session import programs


def traces(task,actions,indices):
    h = sha256()
    single = 0
    for i in indices:
        y = int(actions[i])
        service = task.doc["owners"][y]
        group = [j for j,d in enumerate(task.doc["owners"]) if d==service]
        h.update(body([i,service,group,y])+b"\n")
        single+=int(len(group)==1)
    return h.hexdigest(),[len(indices),len(indices)-single,single]


def evaluate(folder):
    task,bank = dataset(folder)
    records = checked(folder/"massive_sdk_receipt.json",REPLAY)
    require(records["panel"]==PANEL and records["requests"]==TEXT and
            0<records["unique"]<=TOTAL,"panel")
    names = []
    runs = {}
    for (key,pred),entry in zip(programs(task,bank),records["records"],strict=True):
        stream,_ = traces(task,pred,range(TOTAL))
        require(entry[:4]==[key,TOTAL,digest(pred.tolist()),stream] and entry[4]>0,"execution")
        names.append(key)
        runs[key] = int((pred==task.action).sum())
    require(len(set(names))==len(names) and records["calls"]==TOTAL*len(names),"coverage")
    fresh = []
    ids = cases()
    for key in KEYS:
        r = checked(folder/("massive_live_"+key+".json"),PINS[key])
        s,usage = traces(task,bank[key].choices[:,1],ids)
        require(r["ids"]==digest(ids) and r["panel"]==PANEL and
                r["key"]==key and r["source"]==bank[key].record["source"] and
                r["calls"]==len(ids) and r["elapsed"]>0 and r["observations"]==s and
                r["inference"]==usage,"uncached")
        fresh.append([key,*usage])
    return dict(cached=records["calls"],unique_text=records["unique"],programs=names,
                cached_success=runs,uncached=fresh,indices=digest(ids))


REPLAY = "39b20ea7357b82239c365212bd6ec45e9bf4b5b44954a6c517e7b563ebde79c8"
PINS = {"s":"5e43ef67fc4f2432ec99ef08e1b1fc3cf564a21ac3a5179a8a65f4316ee35629","q":"a988bfe6eb43f963e922180b0e9fbecbf8b63f6c6e8e9c5f640f095e37da1efc","m":"467807b520882a5399b9cbf2d8da0aa1fed8b4636fb6c63a08afba1a684365eb"}


if __name__=="__main__":
    sys.stdout.buffer.write(body(evaluate(Path(sys.argv[1])))+b"\n")
