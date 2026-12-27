import json
from statistics import median
from .run import HERE,root,check,lock
from .timing import ARMS


def read():
    records = json.loads((HERE/"results.json").read_bytes())
    check(records["source"]==lock(),"sources")
    trials = []
    for name in ("clock.json","clock_repeat.json"):
        clock = json.loads((HERE/name).read_bytes())
        check(clock["parent"]==root(records) and clock["reverse"]==bool(trials),"clock")
        trials.append(clock)
    return records,trials


def compare(trials,name,chunk):
    clocks = [t["measure"][name]["trials"][str(chunk)] for t in trials]
    return {a:[median(v) for v in zip(*[[n/g["rows"] for n in row]
            for g in clocks for row in g["ns"][a]],strict=True)] for a in ARMS}


if __name__=="__main__":
    records,trials = read()
    print(records["built"])
    for t in trials:
        print(t["build"],t["construction"])
    for name,x in records["records"].items():
        print(name,x["rows"],x["fast"],x["actions"])
        for k in (1,4096):
            print(k,compare(trials,name,k))
