"""Recompute the two timing panels and link them to the same ordered outputs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
import json

HERE=Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("timing panel mismatch")


def raw(name):
    return (HERE/name).read_bytes()


def read(name):
    return json.loads(raw(name+".json"))


def verify():
    digest=sha256(raw("spring_score.json")).hexdigest()
    old=read("spring_score")["sites"]
    pairs=sum(s["c"]["pairs"]*len(s["scores"]) for s in old.values())
    native=read("spring_native")
    summary=read("spring_prefix_check")
    check(native["prior"]==digest==summary["ref"])
    check(pairs==155778==native["archived"])
    check(native["total"]==sum(native[k] for k in ("valid","reject","fixtures","archived"))==468856)
    check(set(summary["summary"])==set(old)|{"sim"})
    for n,s in old.items():
        check(summary["summary"][n][:2]==[len(s["scores"]),s["c"]["pairs"]])
    check(summary["pairs"]==sum(c*n for c,n,_ in summary["summary"].values())==514662)
    times={}
    for host in ("rog","pocket4"):
        for cycle,methods in (("speed",("original","fused","queues","hia")),
                              ("prefix",("original","prefix","direct","memo"))):
            data=read("spring_"+cycle+"_"+host)
            check(data["prior"]==digest)
            expected={"cache","gap","H_cache","H_relative","E_cache","E_relative"}
            if cycle=="prefix":
                expected.add("relative")
            check(set(data["panels"])==expected)
            for name,rec in data["panels"].items():
                rows=rec["rows"]
                check(len(rows)==32 and set(rec["stats"])==set(methods))
                check(all(c>0 and w>0 for _,c,w in rows))
                for j in range(0,32,4):
                    check(set(m for m,_,_ in rows[j:j+4])==set(methods))
                for pos in range(4):
                    check(Counter(m for m,_,_ in rows[pos::4])==dict.fromkeys(methods,2))
                for method in methods:
                    t=[median(row[i] for row in rows if row[0]==method) for i in (1,2)]
                    check(t==rec["stats"][method])
                times[host+"/"+cycle+"/"+name]=[rec["stats"][m][0] for m in methods]
    return times


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,separators=(",",":")))
