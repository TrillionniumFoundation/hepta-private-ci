from statistics import median
from .run import HERE
from .table import factor
from .parent import ARMS
import json


def report(obj):
    for d,x in obj["domains"].items():
        print(d,x["runs"][0]["ledger"])
        print("prep/audit/socket/ready/control/close ms",
              *[round(x[k+"_ns"]/1e6,2) for k in ("prep","audit","socket","startup","build","shutdown")],
              "pipes",sum(x["bootstrap"]),sum(x["telemetry"]),"total",sum(map(sum,x["connections"])))
        print("mode window bytes extra outbound inbound steps rate batch_ms cpu_ms p50/p95-admit p50/p95-backlog p95-ordered delayed peak-wait")
        for mode,width in ARMS:
            rows = [r for r in x["runs"] if r["mode"]==mode and r["width"]==width][1:]
            r = rows[0]
            def med(key,i=None):
                return round(median(v[key][i] if i is not None else v[key] for v in rows)/1e6,2)
            cpu = median(v["cpu_ns"]+sum(v["workers_ns"]) for v in rows)
            print(mode,width,*(r[k] for k in ("application","extra","commands","responses","steps")),
                  median(q["groups_per_sec"] for q in rows),med("wall_ns"),round(cpu/1e6,2),
                  *[med(k,j) for k in ("window_ns","ready_ns") for j in range(2)],
                  med("ordered_ns",1),median(q["delayed"] for q in rows),med("order_wait_ns",2))


if __name__=="__main__":
    report(factor(json.loads((HERE/"results.json").read_bytes()),True))
