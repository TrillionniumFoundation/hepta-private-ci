import json
from .run import HERE


d = json.loads((HERE/"results.json").read_bytes())
for k,r in d["choice"]["graphs"].items():
    p = r["chosen"]
    print(k,r["count"],None if not p else (p["parents"],p["slots"],p["depth"],p["healthy_peak"]))
for k,r in d["evaluation"]["panels"].items():
    print(k,"timely, tree, star",r["timely"],r["tree"]["worst"],r["star"]["worst"])
    for budget,arm in r["frontier"].items():
        if budget in ("2/7","3/2","3/3","4/2","7/7"):
            print(budget,*(round(arm[m][z]/1e12,7) for m in ("live","best") for z in ("worst","mean")),
                  arm["best"]["parents"])