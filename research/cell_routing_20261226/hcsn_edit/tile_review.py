"""Check every timed series, compare outputs, and compute paired ratios."""
import json
from hashlib import sha256
from pathlib import Path
from statistics import median
import sys


def check(ok):
    if not ok:
        raise ValueError("solver timing")


def verify(root):
    def read(file):
        return json.loads((root/file).read_bytes())
    def digest(file):
        return sha256((root/file).read_bytes()).hexdigest()
    meta=read("tiles.json")
    check(meta["builder"]==digest("tile_build.py") and meta["source"]==digest("solve.hepta"))
    answers=[]
    saved=[]
    lanes=("1","2","4","8","16")
    names={mode+n for mode in ("k","w") for n in lanes}|{"fw"}
    for name in ("timed.json","timed_repeat.json"):
        data=read(name)
        check(data["program"]==digest("tile_benchmark.py") and data["threads"]==1)
        check(set(data["controls"])==set(lanes))
        for v,q in data["controls"].items():
            art=(read("native_build.json") if v=="1" else meta["results"][v])["program"]
            check(q["image"]==art["image"] and len(q["failures"])==13 and
                  q["known"]==2 and len(q["random"])==5)
        rows=data["cases"]
        check([(v["seed"],v["omit"]) for v in rows]==[(s,i) for s in (2963,2965,2967)
                                                      for i in (-1,0,1,2,3)])
        for v in rows:
            check(set(v["ns"])==set(v["median_ns"])==names)
            for k,series in v["ns"].items():
                check(len(series)==data["repeats"]==20 and all(type(t) is int and t>0 for t in series)
                      and median(series)==v["median_ns"][k])
        saved.append([v["result"] for v in rows])
        paired=[v["median_ns"] for v in rows]
        answers.append({"aggregate_ns":{k:median(row[k] for row in paired) for k in names},
            "ratios":{n:median(row["w1"]/row["w"+n] for row in paired) for n in lanes},
            "fastest":{n:sum(row["w"+n]==min(row["w"+i] for i in lanes) for row in paired) for n in lanes},
            "faster_than_framework":{n:sum(row["w"+n]<row["fw"] for row in paired) for n in lanes}})
    check(saved[0]==saved[1])
    return answers


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
