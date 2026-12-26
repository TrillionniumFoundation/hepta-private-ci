from fractions import Fraction as F
import json
from .run import HERE,ROLES,KEYS,LAWS


def charges(item,j):
    costs = item["cost"]
    target = F(item["ref"][j])
    row = item["laws"][j]
    avg = F(row["measures"][0][0])
    warm = [avg-F(x)-target for x in costs["notice"][:3]]
    cold = [warm[0]-F(costs["bank"]),avg-F(costs["selected"])-target,warm[2]-F(costs["bank"])]
    return dict(warm=warm,cold=cold,phase_revealed=F(row["public_phase"][0])-target-costs["notice"][2],
                shared_lifetime_batches=[1+int(F(costs["bank"])//u) if u>0 else None for u in warm],
                serial_batches=1+int(F(costs["resync"])//(avg-target)) if avg>target else None)


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ROLES:
        for key in KEYS:
            for view in ("clock","sizes"):
                for cut,panels in data[role][key][view].items():
                    for split,d in panels.items():
                        print(role,key,view,cut,split,d["cost"])
                        for i,law in enumerate(LAWS):
                            print(law,d["laws"][i],charges(d,i))


if __name__=="__main__":
    report()
