from .run import HERE
import json


data = json.loads((HERE/"results.json").read_bytes())
for tag,row in data["evaluation"]["panels"].items():
    print(tag,row["controls"])
    for graph,arm in row["rules"].items():
        print(graph,arm["wire"])
        for k in ("proposal","half","coarse/3","fine/3","project/3","project/4"):
            a = arm["metrics"][k]
            print(k,[round(a[i]/1e12,8) for i in (0,1,3,4,9,10)],a[7],a[13])