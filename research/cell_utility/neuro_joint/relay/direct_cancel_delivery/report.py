import json
from .run import HERE

obj = json.loads((HERE/"results.json").read_bytes())
print(obj["choice"]["cases"],obj["choice"]["approved"])
for key,panel in obj["evaluation"]["panels"].items():
    if key not in ("all","unseen"):
        continue
    print(key,panel["tasks"])
    for code,row in panel["rows"].items():
        d = dict(zip(panel["columns"],row,strict=True))
        print(code,d["count"],d["blocked"],*[(
            d[name+"/buy"],round(d[name+"/gain"]/1e12,9),d[name+"/negative"],
            d[name+"/at_risk"]) for name in ("reliable","exact","native")])
