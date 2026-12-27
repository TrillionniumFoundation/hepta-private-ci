from .run import HERE
from .channel import EVENTS,INTERVALS,TOPOLOGY
import json


d = json.loads((HERE/"results.json").read_bytes())
for tag,row in d["evaluation"]["panels"].items():
    print(tag)
    for graph in TOPOLOGY:
        for interval in INTERVALS:
            seq = []
            for e in EVENTS:
                for m in (("snapshot",) if e in ("timely","late","outage") else ("delta","snapshot")):
                    x = row["metrics"][f"{graph}/{interval}/{e}/{m}"]
                    seq.append(round(x[0]/1e12,7))
            print(graph,interval,*seq)
