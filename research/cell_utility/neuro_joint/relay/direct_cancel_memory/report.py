import json
from .run import HERE
from .memory import TOPOLOGY


data = json.loads((HERE/"results.json").read_bytes())
for name,row in data["evaluation"]["panels"].items():
    print(name,row["tasks"],row["matched"],row["labels"],row["status"],row["fresh"],row["fixed"])
    for t in TOPOLOGY:
        m = row["metrics"]
        effect = row["effects"][t]
        print(t,*(round(m[t+"/"+j]["loss"]/1e12,7) for j in ("0/none","0/train","0/live","1/train","1/live")),
              *(round(effect["all"][k]/1e12,7) for k in ("counts","keys","interaction","gain")),
              round(effect["miss"]["gain"]/1e12,7),round(m[t+"/1/live"]["vs_best"]/1e12,7))
