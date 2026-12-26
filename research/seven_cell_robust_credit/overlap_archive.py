"""Retrospective diagnostic. Never mix newly viewed scores back into a frozen stream."""
from pathlib import Path
import json
import sys
from overlap import GRID,LOCK,Overlap,Program,Q
from sense_prepare import HERE,check,digest
from station_data import START
from traffic_judge import observations,specialists
from traffic_stream import sources
from traffic_policy import WIRE

ARMS = ("direction","leader_budget")
REFERENCES = ("parent","wide","mixture","leader")
GROUPS = ("realTraffic","realAdExchange")
THRESHOLD = 40*len(ARMS)*len(REFERENCES)*len(GROUPS)


def score(mode,repo,orders,train,api):
    frozen = HERE/f"traffic_stream_{mode}.json"
    result = HERE/f"traffic_judge_{mode}.json"
    rows = json.loads(frozen.read_bytes())["rows"]
    truth = json.loads(result.read_bytes())
    check(truth["trial"]==digest(frozen),"score")
    tests = {f"{a}-{b}":Overlap(api,THRESHOLD) for a in ARMS for b in REFERENCES}
    for i,((meta,x),row) in enumerate(zip(sources(mode,repo),rows,strict=True)):
        path = orders/mode/str(i)
        check(meta==row["meta"] and digest(path)==row["trial"]["issued"],"ordered data")
        f,g = observations(x)
        j = len(x)*2//5-START
        baseline = specialists(f,train)[j:,-1].tolist()
        records = list(WIRE.iter_unpack(path.read_bytes()))[j:]
        for gain,wide,wire in zip(g[j:],baseline,records,strict=True):
            choices = dict(parent=wire[2],wide=wide,leader=wire[3],mixture=wire[4],
                           leader_budget=wire[5],direction=wire[7])
            for a in ARMS:
                for b in REFERENCES:
                    tests[f"{a}-{b}"].update(gain*(choices[a]-choices[b]))
    table = {}
    for name,account in tests.items():
        a,b = name.split("-")
        report = account.result()
        check(account.n==truth["n"] and account.net==truth["totals"][a]["net"]-truth["totals"][b]["net"],"match")
        table[name] = report
    return dict(source=digest(result),accounts=table)


if __name__=="__main__":
    repo,orders,train,kernel = map(Path,sys.argv[1:])
    p = Program(kernel)
    try:
        result = {g:score(g,repo,orders,train,p) for g in GROUPS}
        print(json.dumps(dict(exploratory=True,kernel=LOCK,code=digest(Path(__file__)),
                              group=result,threshold=THRESHOLD,divisor=GRID*len(Q)),sort_keys=True,indent=2))
    finally:
        p.close()
