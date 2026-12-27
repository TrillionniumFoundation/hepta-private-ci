import json
from .run import HERE
from .transport import TOPOLOGY,INTERVALS


rec = json.loads((HERE/"results.json").read_bytes())
for tag,r in rec["evaluation"]["panels"].items():
    print(tag,r["tasks"],r["calls"])
    for t in TOPOLOGY:
        values = []
        for s in INTERVALS:
            x = r["metrics"][t+"/"+str(s)+"/status"]
            values.append((x["added"],*(round(x[k]/1e12,7) for k in ("gain","content","static"))))
        print(t,*values)
