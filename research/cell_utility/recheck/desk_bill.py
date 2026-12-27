"""Reconcile socket bills against the earlier logical simulation."""
from fractions import Fraction as F
from pathlib import Path
from statistics import median
import json
import sys
from .desk_online import ORDERS,simulate
from .desk_proposals import build
from .wide_peer import need

HERE = Path(__file__).parent


def bill(tests,table,paths):
    output = {}
    need(len(tests)==30,"arms")
    for model in ("five","bp_m"):
        samples = {}
        gains = {}
        for o in ORDERS:
            baseline = simulate(table,paths,o,8,False,model)
            shared = simulate(table,paths,o,8,True,model)
            a,b,c = [tests[f"{o}.{model}.{k}"] for k in range(3)]
            extra = sum(shared["announced"])
            distinct = extra-shared["duplicate"]
            for mode,t in enumerate((a,b,c)):
                ref = shared if mode else baseline
                n = ref["observed"]
                need(len(t["rounds"])==576 and sum(t["rounds"])<=t["active"] and
                     0<min(t["rounds"]) and t["active"]+t["startup"]<=t["wall"],"clock")
                need(len(t["peer_cpu"])==8 and min(t["peer_cpu"])>0,"CPU")
                need(t["wins"]==ref["hits"] and t["calls"]==ref["calls"] and t["trace"]==ref["trace"],"trace")
                feedback = [[0,0],[73728+2*extra,73728+2*(8*distinct-extra)],
                            [0,2*(8*distinct-extra)]][mode]
                expected = dict(setup=[16,2432 if model=="five" else 512],session=[0,18432],
                                service=[4*n,4*n],finish=[320,32],feedback=feedback,attached=[0,0])
                need(t["traffic"]==expected and t["bytes"]==sum(map(sum,expected.values())),"by direction")
                need(t["count"]==16+4608+2*n+16+9216*(mode==1),"packets")
                samples.setdefault(mode,[]).append(dict(cpu=sum(t["peer_cpu"])+t["host_cpu"],
                    active=t["active"],wall=t["wall"],traffic=t["bytes"],feedback=sum(feedback)))
            margin = shared["net"]-baseline["net"]
            gains[str(o)] = dict(gain=margin,solved=b["wins"]-a["wins"],
                vs_independent=[k["bytes"]-a["bytes"] for k in (b,c)],
                fees=[str(F(margin,k["bytes"]-a["bytes"])) for k in (b,c)],
                wall_change_ns=[k["wall"]-a["wall"] for k in (b,c)],saved=b["bytes"]-c["bytes"])
        stats = {}
        for mode,rows in samples.items():
            stats[mode] = {k:[min(x),median(x),max(x)] for k in rows[0]
                           for x in [[v[k] for v in rows]]}
        output[model] = dict(stats=stats,gains=gains)
    return output


if __name__=="__main__":
    table,paths,lock = build(sys.argv[1:])
    need(lock==json.loads((HERE/"desk_proposals.json").read_bytes()),"lock")
    data = json.loads((HERE/"desk_pipe.json").read_bytes())
    print(json.dumps(bill(data,table,paths),indent=2,sort_keys=True))
