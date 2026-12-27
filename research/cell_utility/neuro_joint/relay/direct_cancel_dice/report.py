import json
from fractions import Fraction
from .run import HERE
from .law import ORDERS


data = json.loads((HERE/"results.json").read_bytes())
old = json.loads((HERE.parent/"direct_cancel_match/results.json").read_bytes())
opt = json.loads((HERE.parent/"direct_cancel_joint/results.json").read_bytes())
for key,values in data["choice"]["theory"]["pairs"].items():
    print(key,values["rank"],values["informed"],{k:float(Fraction(v)) for k,v in values["finite"].items()})
print(data["choice"]["status"])
for name,panels in data["evaluation"]["panels"].items():
    for key,modes in panels.items():
        print(name,key)
        ref = old["evaluation"]["panels"][name][key]
        best = opt["evaluation"]["panels"][name][key]
        def show(k,row):
            print(k,*(round(row[v]/1e12,6) for v in ("expected_calls","variance","loss_pairs")),
                 row["calls"],row["bytes"],row.get("minimum",0)/1e12)
        for k in ("independent","rank"):
            show(k,ref[k])
        for k in ("local","global"):
            show("best "+k,best[k])
        for k,row in modes.items():
            show(k,row)
            if k.startswith("global"):
                advantage = (best["local"]["expected_calls"]-row["expected_calls"])*Fraction(key.split("/",1)[1])
                print("E(B)",row["expected_bytes"]/1e12,"cap vs best local",float(advantage/row["expected_bytes"]),
                      "matched cap",float(Fraction(row["break_even"])))
