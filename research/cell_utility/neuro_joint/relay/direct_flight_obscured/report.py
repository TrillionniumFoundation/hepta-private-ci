import json
from fractions import Fraction as F
from .run import HERE


def amount(x):
    return round(float(F(x)),5)


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for name in ("old","fresh"):
            for key,token in data[role][name].items():
                item = data["tables"][token]
                print(role,name,key,"controls",min(map(amount,item["controls"].values())))
                for label in ("hidden","revealed"):
                    r = item[label]
                    print(label,amount(r["lower"]),amount(r["upper"]),r["columns"],r["stored"],r["cold"])
                for name2,tr in item["transfer"].items():
                    print(name2,amount(tr["worst"]),amount(tr["best_control"]))


if __name__=="__main__":
    report()
