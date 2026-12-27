import json
from fractions import Fraction
from .run import HERE

data = json.loads((HERE/"results.json").read_bytes())
print(data["choice"])
for name,panels in data["evaluation"]["panels"].items():
    for key,modes in panels.items():
        a,b = modes["local"],modes["global"]
        print(name,key,"root/local means",b["expected_calls"]/1e12,a["expected_calls"]/1e12,
              "actual",b["calls"],a["calls"],"bytes",b["bytes"],"exposure",b["exposed"],
              "save",b["saved"]/1e12,"cap",float(Fraction(b["break_even"])),
              "variance",b["variance"]/1e12,a["variance"]/1e12,"loss pairs",b["loss_pairs"]/1e12,
              a["loss_pairs"]/1e12,"linked",b.get("linked_buyers",0),"lp",b.get("lp",0),
              "unresolved",b.get("unresolved",0))
