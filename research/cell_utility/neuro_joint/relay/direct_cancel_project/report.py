import json
from .run import HERE
from .projection import AMOUNTS,ARMS


d = json.loads((HERE/"results.json").read_bytes())
for tag,row in d["evaluation"]["panels"].items():
    print(tag)
    for i,b in enumerate(AMOUNTS):
        r = row["faults"]
        z = r["ok"][f"project/{i}"]
        worst = min((v[f"project/{i}"][0],f) for f,v in r.items() if f!="ok")
        print(b,*(round(r["ok"][f"{m}/{i}"][0]/1e12,9) for m in ARMS),
              "worst",worst,"limits and net",z[1:6],"paired",z[12:17],"active",z[18:])