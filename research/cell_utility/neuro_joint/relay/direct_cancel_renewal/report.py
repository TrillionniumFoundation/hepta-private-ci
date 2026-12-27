import json
from .run import HERE
from fractions import Fraction


obj = json.loads((HERE/"results.json").read_bytes())
old = json.loads((HERE.parent/"direct_cancel_prefix/results.json").read_bytes())
for name,x in obj["choice"]["bounds"].items():
    print(name,x["counts"],float(Fraction(x["max_gap"])),x["prices"])
for tag,prices in obj["evaluation"]["panels"].items():
    for p,row in prices.items():
        if tag not in ("all","unseen") and p!="1/20":
            continue
        anchor = old["evaluation"]["panels"][tag][p]["policies"]
        v = row["renewal"]
        print(tag,p,"buys/calls/losses",v["buy"],v["actual"],v["losses"],
              "floor/expected",*(round(t[k]/1e12,9) for t in (anchor["rebid"],v,anchor["joint"])
                                               for k in ("floor","expected")))
