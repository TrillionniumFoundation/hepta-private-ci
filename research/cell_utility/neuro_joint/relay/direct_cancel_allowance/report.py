import json
from .run import HERE
from .limit import MODES


d = json.loads((HERE/"results.json").read_bytes())
for tag,row in d["evaluation"]["panels"].items():
    print(tag,row["controls"])
    faults = row["faults"]
    for mode in MODES:
        healthy = faults["ok"][mode]
        worst = min((r[mode][0],k) for k,r in faults.items() if k!="ok")
        print(mode,*(round(healthy[i]/1e12,7) for i in (0,1,3,4,5)),
              healthy[6:12],healthy[12:17],worst)