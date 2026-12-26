"""Post-lock deadline sensitivity at the existing four-batch authorization point."""
import json
from .run import HERE
from .window import ARMS
from ..direct_flight.simulator import check


def interval(row,max_wait,c):
    # A refusal before purchase emits no buyer/supplier control.
    # Even a refused right stays reserved. No seller data depends on it.
    _,wire,writes,_,_ = row["record"]
    check(writes%5==0 and max_wait in range(4),"control units")
    total = writes//5
    served = [0,0]
    maximum = [0,0]
    for e,k in row["events"]:
        take = int(3-((e//8)%4)<=max_wait)
        served[take] += 1
        maximum[take] += 2+int(e%8!=0)
    least = max(served[1],total-maximum[0])
    most = min(maximum[1],total-served[0])
    check(0<=least<=most<=total,"valid control bound")
    available = 1000*served[1]-(wire-18*total)
    return [served[1],available-(18+5*c)*most,available-(18+5*c)*least]


def lags(panels,key,c):
    result = []
    for delay in range(4):
        values = [interval(p["methods"][key],delay,c) for p in panels]
        result.append([sum(v) for v in zip(*values,strict=True)])
    return result


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for sample in ("old","new"):
            panels = data[role]["observed"][sample][-16:]
            for arm in ARMS:
                print(role,sample,arm,[lags(panels,arm,c) for c in (0,8,32)])
