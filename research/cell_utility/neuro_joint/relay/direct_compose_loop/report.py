"""Summarize all five measured passes, without dropping the cold observations."""
from statistics import median
from .table import factor
from .run import HERE
from .wire import MODES
import json


def report(obj):
    for d,x in obj["domains"].items():
        print(d,"prep / audit ms",x["prep_ns"]/1e6,x["audit_ns"]/1e6)
        for name,v in x["variants"].items():
            opens = v["opening"]
            print(name,
                  "start/socket/stop ms",*[round(v[k+"_ns"]/1e6,3) for k in ("startup","socket","shutdown")],
                  "bootstrap/telemetry",sum(v["bootstrap"]),sum(v["telemetry"]),
                  "cache groups/writes/ms",sum(t["cached"] for t in opens),sum(t["cache_writes"] for t in opens),
                  round(sum(t["cache_cpu_ns"] for t in opens)/1e6,3))
            print("mode bytes groups/s cold_ms batch_ms p50_us p95_us coord_ms worker_ms service_ms encode_ms")
            for mode in MODES:
                rows = [q for q in v["runs"] if q["mode"]==mode]
                first = rows[0]
                def clock(key,scale=1e6):
                    return round(median(q[key] for q in rows[1:])/scale,3)
                print(mode,first["application"],clock("groups_per_sec",1),
                      round(first["wall_ns"]/1e6,3),clock("wall_ns"),clock("median_ns",1e3),
                      clock("p95_ns",1e3),clock("cpu_ns"),
                      round(median(sum(q["workers_ns"]) for q in rows[1:])/1e6,3),
                      clock("service_ns"),clock("encode_ns"))


if __name__=="__main__":
    report(factor(json.loads((HERE/"results.json").read_bytes()),True))
