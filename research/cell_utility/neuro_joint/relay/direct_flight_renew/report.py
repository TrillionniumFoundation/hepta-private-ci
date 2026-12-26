from fractions import Fraction as F
from .run import HERE
import json


def view(row):
    return None if not row else [round(float(F(x)),6) if x is not None else None for x in row]


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for copies,pair in data["exchanged"]["matched"]["fresh"].items():
        for token in pair:
            q = data["tables"][token]
            print(copies,q["deployments"],q["eligible"],q["preset"],q["best_hindsight"],q["lower"])
            for k,v in q["methods"].items():
                print(k,"worst",round(float(F(v["maximum"])),5),"up",v["up"][0],
                      "down",v["down"][0],"recovery",view(v["recovery"]))


if __name__=="__main__":
    report()
