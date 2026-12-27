import json
from .run import HERE
from fractions import Fraction as F


obj = json.loads((HERE/"results.json").read_bytes())
for name,x in obj["choice"]["bounds"].items():
    print(name,"max gap",float(F(x["max_gap"])),x["rates"])
guard = json.loads((HERE.parent/"direct_cancel_guard/results.json").read_bytes())["evaluation"]["panels"]
for tag,group in obj["evaluation"]["panels"].items():
    print(tag)
    for price,row in group.items():
        print(price,"buy / reserved / actual / D / expected calls / floor / expected / sample / losses / possible / hits")
        for name,v in row.items():
            print(name,v["buy"],v["reserved"],v["actual"],v["early_D"],
                  *(round(v[k]/1e12,8) for k in ("calls","floor","expected","sample")),
                  v["losses"],v["possible"],v["hits"])
        for name in ("safe2","adaptive"):
            v = guard[tag]["prices"][price][name]
            print("guard",name,v["calls"],v["gain"]/1e12,v["lost"],v["hits"])
