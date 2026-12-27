"""Recover service and link bills using the trajectory counts and protocol layout."""
from fractions import Fraction as F
from pathlib import Path
from .wide_peer import need
from .desk_online import ORDERS
import json

HERE = Path(__file__).resolve().parent


def audit(graph,raw):
    need(len(raw)==30,"cases")
    records = {}
    for o in ORDERS:
        for n in (0,1):
            prefix = f"7.distinct.{o}.{n}."
            solo = raw[prefix+"private.clique"]
            for net,degree in (("private",0),("ring",1),("direct",7)):
                k = prefix+net+".clique"
                s,t = graph[k],raw[k]
                need(s["trace"]==t["trace"] and s["wins"]==t["wins"] and
                     s["calls"]==t["calls"],"traces")
                need(t["wins"]+t["calls"]<=t["steps"]<=4608+t["calls"],"stops")
                app = (2403+2+6+600)*8+4608*6+10*t["steps"]
                extra = s["packets"]*16+2*s["received"]
                need(app==sum(t["control"]) and extra==t["extra"] and t["bytes"]==app+extra,"bill")
                need(s["packets"]==t["announced"] and t["empty"]==16*(degree*4608-s["packets"]),"empty")
                need(len(t["peer_ns"])==8 and min(t["peer_ns"])>0 and
                     0<t["active_ns"]<t["wall_ns"],"clocks")
                gain = (s["wins"]-solo["wins"])*100+solo["calls"]-s["calls"]
                diff = t["bytes"]-solo["bytes"]
                records[k] = dict(gain=gain,increment=diff,fee=str(F(gain,diff)) if diff>0 else None,
                    total=t["bytes"],peers=extra,omitted=t["empty"],wall=t["wall_ns"],
                    cpu=t["host_ns"]+sum(t["peer_ns"]),active=t["active_ns"])
    return records


if __name__=="__main__":
    datasets = [json.loads((HERE/("desk_"+n+".json")).read_bytes()) for n in ("discover","peers")]
    print(json.dumps(audit(*datasets),indent=2,sort_keys=True))
