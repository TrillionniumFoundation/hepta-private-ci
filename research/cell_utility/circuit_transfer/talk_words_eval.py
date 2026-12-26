"""Test the frozen sparse representations, transfers and independent blocks."""
import json
from statistics import median
import sys
from pathlib import Path
from time import process_time_ns

from talk_data import HERE, need
from talk_fit import SEEDS, wire
from talk_lex import assemble, design
from talk_words import bp_summary, choose, run


def study(cache,words):
    locked = json.loads((HERE/"talk_words_lock.json").read_bytes())
    p = locked["pick"]
    need(p == {name:choose(locked[name]) for name in ("bp","direct")})
    width,unit,penalty = map(int,p["direct"].split("_"))
    b,u,_ = map(int,p["bp"].split("_"))
    data,cut = assemble(cache,words,False)
    known = data.sources<cut
    y,truth = data.labels[known],data.labels[~known]
    need(len(y)==19008 and len(truth)==4700)
    rows,times = {},{}
    for w,scale in sorted({(width,unit),(b,u),(144,0)}):
        name = f"{w}_{scale}"
        t = process_time_ns()
        all_x = design(data,w,bool(scale))
        train,test = all_x[known],all_x[~known]
        prep = process_time_ns()-t
        arms = [("direct",penalty)]+[("bp",s) for s in SEEDS]
        if (w,scale)==(width,unit):
            arms.append(("block",penalty))
        if (w,scale)==(144,0) and penalty!=64:
            arms.append(("direct",64))
        values,measured = {},{}
        for j in range(3):
            for mode,param in arms[j:]+arms[:j]:
                key = mode+str(param)
                r,cost = run(train,test,y,truth,mode,param)
                if key in values:
                    need(values[key]==r)
                values[key] = r
                measured.setdefault(key,[]).append(cost)
        values["bp"] = bp_summary([values["bp"+str(s)] for s in SEEDS])
        rows[name] = values
        times[name] = dict(features=prep,observations=measured,median={
            m:list(map(median,zip(*records,strict=True))) for m,records in measured.items()})
    a = rows[f"{width}_{unit}"]["direct"+str(penalty)]
    r = rows[f"{b}_{u}"]["bp"]
    differences = {m:a[m]-r[m] for m in ("exact","cover")}
    return dict(pick=p,settings=rows,gap=differences,eligible=min(differences.values())>=0),times


if __name__ == "__main__":
    a,b = study(sys.argv[1],sys.argv[2])
    Path(sys.argv[3]).write_text(wire(b))
    print(wire(a),end="")
