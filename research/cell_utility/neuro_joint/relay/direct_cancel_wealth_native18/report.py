from statistics import median
import json
from .run import HERE


result = json.loads((HERE/"results.json").read_bytes())
runs = json.loads((HERE/"timing.json").read_bytes())
for k in runs[0]["stages"]:
    print(k,round(median(v["stages"][k] for v in runs)/1e6,4),"ms")
for panel,spec in result["audit"].items():
    count = spec["events"]*result["passes"]
    for side,axis in (("wall",0),("cpu",1)):
        for arm in ("hia","c","copy"):
            times = [v[axis]/count for r in runs for v in r["panels"][panel]["times"][arm]]
            print(panel,side,arm,len(times),round(median(times),3),round(min(times),3),round(max(times),3))
