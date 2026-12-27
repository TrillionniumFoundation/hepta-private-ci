"""Check every socket count against a second run and the decision-only optimum."""
from pathlib import Path
from statistics import median
import json
from .desk_online import ORDERS
from .wide_peer import need

HERE = Path(__file__).resolve().parent


def verify(samples,base,planned):
    need(len(samples)==30 and len(planned)==10,"panels")
    result = {}
    for model in ("five","bp_m"):
        rows = []
        for mode in (2,3,4):
            arm = []
            for o in ORDERS:
                key = f"{o}.{model}."
                prior = base[key+"2"]
                predicted = planned[key+"2"][("lazy","light")[mode==4]]
                run = samples[key+str(mode)]
                same = ("wins","calls","count","trace")
                need(all(run[k]==prior[k] for k in same),"matched trajectories")
                for k in ("setup","session","service","finish","attached"):
                    need(run["traffic"][k]==prior["traffic"][k],"transport")
                count = run["traffic"]["feedback"][1]
                need(sum(run["traffic"]["feedback"])==count and
                     sum(map(sum,run["traffic"].values()))==run["bytes"],"bytes")
                if mode==2:
                    need(run["messages"]==prior["messages"] and run["bytes"]==prior["bytes"],"baseline")
                else:
                    need(count==predicted["bytes"]==run["messages"]["attached"][1]
                         and predicted["deployed"]==run["bytes"],"plan")
                need(0<min(run["rounds"]) and len(run["rounds"])==576 and
                     sum(run["rounds"])<=run["active"]<=run["wall"]-run["startup"],"time")
                arm.append(dict(traffic=run["bytes"],added=count,wall_ns=run["wall"],
                       active_ns=run["active"],cpu_ns=run["host_cpu"]+sum(run["peer_cpu"]),
                       over_solo=run["bytes"]-base[key+"0"]["bytes"]))
            rows.append({k:[min(v),median(v),max(v)] for k in arm[0]
                         for v in [[r[k] for r in arm]]})
        result[model] = rows
    return result


if __name__=="__main__":
    reports = [json.loads((HERE/("desk_"+s+".json")).read_bytes())
               for s in ("lazy_pipe","pipe","lazy")]
    print(json.dumps(verify(*reports),indent=2,sort_keys=True))
