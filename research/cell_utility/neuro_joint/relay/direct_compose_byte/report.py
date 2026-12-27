"""Five-run medians and paired differences. No overlap assumed for cost model."""
from statistics import median
from .run import HERE
from .table import factor
from .parent import ARMS
import json


def cpu(row):
    return row["cpu_ns"]+sum(row["workers_ns"])


def report(obj):
    for d,x in obj["domains"].items():
        print(d,"startup / shutdown ms",round(x["startup_ns"]/1e6,3),round(x["shutdown_ns"]/1e6,3),
              "pipes",sum(x["bootstrap"]),sum(x["telemetry"]),"total",sum(map(sum,x["connections"])))
        print("mode fmt bytes extra out in rate batch_ms cpu_ms order95_ms cpu_diff_ms wins_cpu wins_wall threshold_Bps")
        for mode,fmt in ARMS:
            arm = lambda key:[v for v in x["runs"] if v["rep"]>=0 and v["mode"]==mode and v["fmt"]==key]
            rows,base = arm(fmt),arm("indexed")
            r = rows[0]
            pairs = list(zip(rows,base,strict=True))
            delta = [cpu(a)-cpu(b) for a,b in pairs]
            s = base[0]["application"]-r["application"]
            print(mode,fmt,*(r[k] for k in ("application","extra","commands","responses")),
                  median(q["groups_per_sec"] for q in rows),
                  *[round(median(values)/1e6,3) for values in ([v["wall_ns"] for v in rows],
                     [cpu(v) for v in rows],[v["ordered_ns"][1] for v in rows],delta)],
                  sum(t<0 for t in delta),sum(a["wall_ns"]<b["wall_ns"] for a,b in pairs),
                  "-" if median(delta)<=0 else int(1e9*s/median(delta)))


if __name__=="__main__":
    report(factor(json.loads((HERE/"results.json").read_bytes()),True))
