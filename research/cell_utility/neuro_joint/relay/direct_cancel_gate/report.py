import json
from .run import HERE

obj = json.loads((HERE/"results.json").read_bytes())
print(obj["choice"])
for name,prices in obj["evaluation"]["panels"].items():
    if name not in ("all","unseen"):
        continue
    for key,v in prices.items():
        a,r = v["common"],v["policies"]
        print(name,key,a)
        for rule,t in r.items():
            print(rule,t["buy"],t["multi"],t["possible"],t["losses"],t["neg"],t["hits"],
                  *(round(t.get(j,0)/1e12,9) for j in ("expected","total","floor","sample")))
