import json
from .run import HERE
from .bank import MODES
from ..direct_flight_cooperate.game import score


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(panels):
    wire = {key:sum(v["wire"][key] for v in panels) for key in panels[0]["wire"]}
    diag = {key:totals(v["diagnostic"][key] for v in panels) for key in panels[0]["diagnostic"]}
    base = totals([*score(v["base"]),*v["base"][1:4]] for v in panels)
    result = {}
    for k in MODES:
        values = totals([*score(v["record"]),*v["record"][1:3],v["lost"],v["gain"],*v["details"]]
                        for p in panels for v in [p["modes"][k]])
        net = {}
        for scheme in ("bitmap","list"):
            net[scheme] = [values[1+j]-wire[scheme]-fee*wire["writes"]
                           for j,fee in enumerate((0,8,32))]
        result[k] = [values,net]
    return wire,diag,base,result


def report():
    results = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            print(role,start,summary(results[role]["observed"]["panels"][start:end]))


if __name__=="__main__":
    report()
