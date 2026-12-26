from fractions import Fraction as F
import json
from .run import HERE


def short(x):
    return round(float(F(x)),5) if x is not None else None


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for key in ("matched","gate","local"):
        for n,token in data["exchanged"][key]["fresh"].items():
            rec = data["tables"][token]
            print(key,n,"candidate count",rec["eligible"],
                  "common net",short(F(rec["gate_net"])-rec["setup"]),
                  "upper",short(rec["mixed_information_bound"]),"known",short(rec["mixed_known_law"]))
            for method in ("stop","always","latch","edit","fixed","reset","cold"):
                row = rec["strategies"][method]
                print(method,{"uniform":[short(row[v]["net"][2]) for v in ("iid","persistent","mixed")],
                      "observed":short(row["mixed"]["net"][0]),
                      "replay_iid":list(map(short,row["replayed"]["iid"])),
                      "rebuy":row["transfer"]})


if __name__=="__main__":
    report()
