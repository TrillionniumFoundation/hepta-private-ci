from statistics import median
import json
from .run import HERE,ARMS,PASSES


result = json.loads((HERE/"results.json").read_bytes())
runs = json.loads((HERE/"timing.json").read_bytes())
for k in runs[0]["stages"]:
    print(k,median(v["stages"][k] for v in runs)/1e6,"ms")
for label,index in (("wall",0),("cpu",1)):
    for group,c in result["audit"].items():
        data = {arm:[x[index]/(PASSES*c["rows"]) for r in runs
                     for x in r["panels"][group]["times"][arm]] for arm in ARMS}
        for arm,samples in data.items():
            print(group,label,arm,"ns",min(samples),median(samples),max(samples))
        for prefix in ("hia","c"):
            a = data[prefix+"_direct"]
            b = data[prefix+"_gradient"]
            print(group,label,prefix,"direct wins",sum(x<y for x,y in zip(a,b,strict=True)),len(a))

    n = PASSES*result["audit"]["forecast"]["rows"]
    summed = {arm:[sum(panel["times"][arm][i][index] for panel in r["panels"].values())/n
                   for r in runs for i in range(result["rounds"])] for arm in ARMS}
    for arm,v in summed.items():
        print("per task",label,arm,median(v),min(v),max(v))
    for prefix in ("hia","c"):
        a,b = summed[prefix+"_direct"],summed[prefix+"_gradient"]
        print("per task",label,prefix,"direct wins",sum(v<w for v,w in zip(a,b,strict=True)),len(a))
