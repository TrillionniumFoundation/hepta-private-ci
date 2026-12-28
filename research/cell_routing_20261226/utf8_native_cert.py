"""Verify every deterministic native field. Runtime is reported but not an identity."""
from hashlib import sha256
from math import fsum
import json
from pathlib import Path
from statistics import median
import sys
from massive_panel import body,require
from utf8_native_suffix import PIN

ROOT=Path(__file__).resolve().parent
RAW="c10d64b0abf7b8f4d3063313da1e1179182cd2b7ecd41d618670d367bde62288"
BEFORE="cbe6f2c68666bafb8e33ccf05f7a4bf3403fc0bda01006aefca9eb1b54a0ef84"
ARM=((0,4),(4,10),(10,16),(16,22),(22,28))


def load(path,pin):
    b=path.read_bytes()
    require(sha256(b).hexdigest()==pin,"data")
    return json.loads(b)


def stable(doc):
    parsed=json.loads(body(doc))
    def duration(ns):
        require(type(ns) is int and ns>0,"elapsed")
    duration(parsed.pop("wall_ns"))
    for j,r in enumerate(parsed["runs"]):
        require(j==r["index"] and type(r["maximum_probe"]) is int and
                0<r["maximum_probe"]<=128,"record")
        duration(r.pop("training"))
        duration(r["draws"].pop("native_ns"))
        for block in r["panels"].values():
            for n in block["elapsed"]:
                duration(n)
            block["elapsed"]=len(block["elapsed"])
    return parsed


def overview(original):
    src=load(ROOT/"utf8_equal_trial.json",BEFORE)
    require(original["kernel"]==PIN and original["source"]==BEFORE,"links")
    exact=stable(original)
    rows=original["runs"]
    require(len(rows)==len(src["models"])==28,"cells")
    samples=completed=novel=events=kernel_calls=0
    elapsed=0
    for r in rows:
        s=r["draws"]
        require(s["events"]==1024 and s["distinct_unseen"]<=s["complete"]<=s["events"],"draws")
        samples+=s["events"]
        completed+=s["complete"]
        novel+=s["distinct_unseen"]
        p=r["panels"]
        require(set(p)==set(src["panels"]),"panel names")
        for k,v in src["panels"].items():
            groups=("b",) if k=="b" else ("new","old")
            size=sum(v["profiles"][g]["octets"] for g in groups)
            q=p[k]
            require(q["bytes"]==size and q["events"]==size+v["n"] and
                    v["n"]<=q["boundary"]<=q["events"] and
                    all(q[a]>0 for a in ("stop","suffix","base")),"shape")
            events+=q["events"]
            elapsed+=sum(q["elapsed"])
            kernel_calls+=len(q["elapsed"])
    report={}
    for k in ("test","dev","b"):
        z=[r["panels"][k] for r in rows]
        def block(g):
            n=sum(item["bytes"] for item in g)
            return dict(conditional=[fsum(r[t] for r in g)/n for t in ("base","suffix")],
                         improved=sum(r["suffix"]<r["base"] for r in g))
        report[k]=dict(full=block(z),by_family=[block(z[i:j]) for i,j in ARM])
    return dict(stable=sha256(body(exact)).hexdigest(),scoring=report,scored_events=events,
                samples=samples,complete=completed,per_cell_novel=novel,
                peak_probe=max(r["maximum_probe"] for r in rows),calls=kernel_calls+2*len(rows),
                fit_ns=median(r["training"] for r in rows),sample_ns=median(r["draws"]["native_ns"] for r in rows),
                aggregate_score_ns=elapsed,wall_ns=original["wall_ns"])


if __name__=="__main__":
    orig=load(ROOT/"utf8_native_all.json",RAW)
    if len(sys.argv)>1:
        actual=json.loads(Path(sys.argv[1]).read_bytes())
        require(body(stable(orig))==body(stable(actual)),"reproduction")
    sys.stdout.buffer.write(body(overview(orig))+b"\n")
