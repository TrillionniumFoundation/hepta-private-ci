"""Decompose the frozen decisions after evaluation. No new parent, no re-fitting or new actions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from sense_prepare import HERE,check,digest
from station_data import START
from traffic_judge import observations
from traffic_policy import WIRE
from traffic_stream import sources

CLASSES = ("empty","negative_or_zero","fragile","conservative","passed")


class Totals:
    def __init__(self):
        self.d = self.v = 0
        self.best = [0,0,0]

    def observe(self,x):
        self.d += x
        self.v += x*x
        if x>self.best[0]:
            self.best = sorted(self.best[1:]+[x])

    def classify(self):
        if self.d<=0:
            return CLASSES[int(bool(self.v))]
        if self.d<=sum(self.best):
            check(self.d*self.d<4*self.v,"three deletions")
            return "fragile"
        return "passed" if self.d*self.d>=4*self.v else "conservative"


def decode(mode,repo,orders):
    frozen = HERE/f"traffic_stream_{mode}.json"
    file = HERE/f"traffic_judge_{mode}.json"
    trial = json.loads(frozen.read_bytes())
    truth = json.loads(file.read_bytes())
    check(truth["trial"]==digest(frozen) and truth["passed"] is False,"failed trial")
    counts = {k:Counter() for k in CLASSES}
    table = []
    for i,((meta,x),source,audit) in enumerate(zip(sources(mode,repo),trial["rows"],truth["series"],strict=True)):
        value = source["trial"]
        raw = (orders/str(i)).read_bytes()
        check(meta==source["meta"] and sha256(raw).hexdigest()==value["issued"],"original orders")
        offset = len(x)*2//5-START
        gain = observations(x)[1][offset:]
        records = list(WIRE.iter_unpack(raw))[offset:]
        history = [[Totals(),Totals()] for _ in range(8)]
        parts = Counter()
        for t,(order,g) in enumerate(zip(records,gain,strict=True)):
            if t>=2:
                mask,_,b = records[t-2][:3]
                for j in range(8):
                    a = mask>>j&1
                    history[j][a].observe((a-b)*gain[t-2])
            _,j,b,a = order[:4]
            check(order[9]==order[7],"no direction budget rejection")
            if a==b:
                check(order[9]==b,"no proposal")
                continue
            kind = history[j][a].classify()
            check(order[9]==(a if kind=="passed" else b),"actual choice")
            delta = (a-b)*g
            counts[kind].update(n=1,net=delta,won=int(delta>0),lost=int(delta<0),more=a)
            parts[kind] += delta
        scores = audit["scores"]
        check(sum(parts.values())==scores["leader"]["net"]-scores["parent"]["net"] and
              parts["passed"]==scores["direction"]["net"]-scores["parent"]["net"],"payoff")
        table.append([audit["name"],*[parts[k] for k in CLASSES]])
    check(sum(r["n"] for r in counts.values())==truth["totals"]["leader"]["changed"],"coverage")
    return dict(judgment=digest(file),classes=CLASSES,by_series=table,by_kind=counts)


if __name__=="__main__":
    repo,work = map(Path,sys.argv[1:])
    result = {k:decode(k,repo,work/k) for k in ("realTraffic","realAdExchange")}
    print(json.dumps(dict(analysis=digest(Path(__file__)),groups=result),indent=2,sort_keys=True))
