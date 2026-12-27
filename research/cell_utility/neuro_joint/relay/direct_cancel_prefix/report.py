import json
from .run import HERE


obj = json.loads((HERE/"results.json").read_bytes())
print(obj["choice"])
for name,panel in obj["evaluation"]["panels"].items():
    for price,row in panel.items():
        if name in ("all","unseen") or price=="1/20":
            print(name,price,{k:v for k,v in row.items() if k!="policies"})
            for arm,c in row["policies"].items():
                print(arm,c["buy"],c["actual"],c["losses"],c["expected_losses"],
                      *(round(c[k]/1e12,9) for k in ("calls","floor","expected","sample")))
