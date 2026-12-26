"""Compare two collateral schedules on the same realized opportunities after the initial trials."""
from collections import Counter
from pathlib import Path
import sys
import json
from pending import LOCK,Span,liability
from sense_prepare import HERE,check,digest
from traffic_judge import observations
from traffic_policy import WIRE
from traffic_stream import sources
from station_data import START


def compare(values,file,summary,h):
    cut = len(values)*2//5
    scale = max(1,sorted(abs(y-x) for x,y in zip(values[:167],values[1:168]))[83])
    gains = observations(values)[1][cut-START:]
    actions = list(WIRE.iter_unpack(file.read_bytes()))[cut-START:]
    check(digest(file)==summary["issued"],"original orders")
    balances = [4096]*2
    low = [0]*2
    pending = [0]*2
    last = [0]*2
    totals = Counter()
    for t,(record,g) in enumerate(zip(actions,gains,strict=True)):
        b,w = record[2:4]
        full = liability(w-b,1024)
        r = abs(values[cut+t-1]-values[cut+t-2])
        span = h(r,scale)
        released = liability(last[1],1024)-liability(last[1],span)
        totals.update(steps=1,previous=int(last[1]!=0),released=int(released>0),credit=released)
        moved = []
        for k in range(2):
            reserved = liability(last[k],span if k else 1024)
            free = balances[k]-reserved
            check(free>=0 and pending[k]>=-reserved,"outstanding")
            actual = w if free>=full else b
            if not k:
                check(actual==record[5] and record[10]==free-liability(actual-b,1024),"old account")
            else:
                totals["early"] += free>=full>free-released
            balances[k] += pending[k]
            last[k] = actual-b
            pending[k] = (actual-b)*g
            low[k] = min(low[k],balances[k]+pending[k]-4096)
            check(low[k]>=-4096,"budget")
            moved.append(actual)
        totals["changes"] += moved[0]!=moved[1]
        totals["net"] += (moved[1]-moved[0])*g
    check(balances[0]+pending[0]==4096+summary["relative"][0],"frozen total")
    check(balances[1]+pending[1]-balances[0]-pending[0]==totals["net"],"revised total")
    return dict(stats=totals,low=low)


def run(repo,workspace,h):
    result = {}
    for mode in ("realTraffic","realAdExchange"):
        frozen = HERE/f"traffic_stream_{mode}.json"
        notes = json.loads(frozen.read_bytes())["rows"]
        sums = Counter()
        rows = []
        for i,((meta,x),row) in enumerate(zip(sources(mode,repo),notes,strict=True)):
            check(row["meta"]==meta,"stream")
            result_i = compare(x,workspace/mode/str(i),row["trial"],h)
            sums.update(result_i["stats"])
            rows.append(dict(name=meta["label"],**result_i))
        result[mode] = dict(source=digest(frozen),totals=sums,rows=rows)
    return dict(code=digest(Path(__file__)),kernel=LOCK,result=result)


if __name__=="__main__":
    h = Span(Path(sys.argv[3]))
    try:
        print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),h),sort_keys=True,indent=2))
    finally:
        h.close()
