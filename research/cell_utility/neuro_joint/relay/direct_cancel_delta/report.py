import json
from .run import HERE
from .replay import TOPOLOGY


data = json.loads((HERE/"results.json").read_bytes())
print(data["choice"]["kernels"])
for name,row in data["evaluation"]["panels"].items():
    print(name,row["tasks"],row["calls"])
    for t in TOPOLOGY:
        print(t,*(round(row["metrics"][t+"/"+arm]["loss"]/1e12,7)
                  for arm in ("static","count","brier64","brier256","logit64","logit256")))
