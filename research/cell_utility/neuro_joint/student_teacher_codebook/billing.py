"""Pair measured receiver CPU and application bytes. No forecasts of user payment."""
from pathlib import Path
from fractions import Fraction as Q
from hashlib import sha256
import json

HERE=Path(__file__).parent
FILES=("results.json","runtime.json","fast.json","fast_runtime.json","billing.py")


def check(condition):
    if not condition:
        raise ValueError("receiver ledger mismatch")


def ingest():
    data,legacy,second,fast=[json.loads((HERE/v).read_bytes()) for v in FILES[:4]]
    for key in FILES[:2]:
        check(second["files"][key]==sha256((HERE/key).read_bytes()).hexdigest())
    for kind,trial in data["records"].items():
        for mode in ("table","point"):
            yield mode,kind,trial[mode],legacy["transfers"][kind][mode]
    for kind,trials in second["records"].items():
        for tag,trial in trials.items():
            mode,method=tag.split("_")
            reference=data["records"][kind][mode]
            check(all(trial[k]==reference[k] for k in ("sent","packet","result","reply","prior")))
            check(trial["route"]==method)
            yield mode,kind+"_"+method,trial,fast[kind+"_"+tag]


def comparison(left,right):
    # Holdings at the receiver. A positive savings is a reduction relative to right.
    values={}
    for name in ("cached","new"):
        saved=right[name]-left[name]
        extra=left["ready_ns"]-right["ready_ns"]
        values[name]=dict(bytes_saved=saved,extra_ns=extra,
                          crossing_bytes_per_second=str(Q(10**9*saved,extra)) if extra and saved*extra>0 else None)
    return values


def run():
    modes={"point":{},"table":{}}
    for mode,kind,trial,timing in ingest():
        cost=timing["receiver"]
        data=trial["packet"]+trial["reply"]
        check(trial["reply"]==32 and len(trial["bytes"])==len(trial["zlib"]))
        modes[mode][kind]=dict(cached=data,new=data+sum(trial["zlib"].values())+trial["prior"],
                              raw_code=sum(trial["bytes"].values()),prior=trial["prior"],sent=trial["packet"],
                              ready_ns=cost["ready"]["cpu"],wall_ns=cost["ready"]["wall"],
                              total_child_ns=timing["child_cpu"],total_wall_ns=timing["wall"],
                              peak_kib=cost["verified_memory"]["VmHWM"])
    checks={}
    for mode,stats in modes.items():
        check(len(stats)==11)
        checks[mode]={k:{v:comparison(row,stats[v]) for v in ("PKM1","PKS1","PXA1","PXT1") if v!=k}
                      for k,row in stats.items()}
    return dict(files={f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES},modes=modes,pairs=checks)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
