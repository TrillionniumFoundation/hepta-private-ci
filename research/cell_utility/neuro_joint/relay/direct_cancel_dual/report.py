import json
from .run import HERE
from fractions import Fraction


def load(name):
    return json.loads((HERE.parent/("direct_cancel_"+name)/"results.json").read_bytes())


obj = load("dual")
for mode,entry in obj["choice"]["bounds"].items():
    print(mode,entry["counts"],"max gap",float(Fraction(entry["max_gap"])))
print(obj["choice"]["calls"])
coin,guard = [load(j)["evaluation"]["panels"] for j in ("coin","guard")]
for tag,group in obj["evaluation"]["panels"].items():
    print(tag,group["accounts"])
    for p,r in group["prices"].items():
        a = guard[tag]["prices"][p]
        v = coin[tag]["prices"][p]["face"]
        print(p,r["buy"],r["multi"],r["possible_loss"],r["losses"],r["hits"],
              *(round(r[j]/1e12,9) for j in ("floor","expected","sample","worst")),
              r["sample_accounts"],r["expected_accounts"])
        print("path/shift/one",*(round(t/1e12,9) for t in (a["safe1"]["gain"],v["expected"],a["one"]["gain"])),
              "calls",a["safe1"]["calls"],v["buy"],a["one"]["calls"],"delta floor",round((r["floor"]-v["certificate"])/1e12,10))
