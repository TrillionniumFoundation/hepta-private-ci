from .run import HERE
from .blend import METHODS
import json

data = json.loads((HERE/"results.json").read_bytes())
print(data["choice"])
for key,panel in data["evaluation"]["panels"].items():
    print(key,panel["labels"],panel["status"],panel["comparisons"])
    print("oracle",panel["oracle"]/1e12)
    for name in METHODS:
        row = panel["metrics"][name]
        print(name,row["loss"]/1e12,row["macro"]/1e12,row["hits"],row["false"],row["vs_best_static"]/1e12,
              None if row["cap"] is None else row["cap"]/1e12)
        if "identity" in row:
            print("decomposition",{k:v/1e12 for k,v in row["identity"].items()})
