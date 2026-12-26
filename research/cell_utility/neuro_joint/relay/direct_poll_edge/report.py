from fractions import Fraction as F
import json
from .run import HERE
from .bridge import DELAYS,MASKS


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    r = read()
    print(r["split"])
    for name,panel in r["panels"].items():
        print(name,panel["cases"],panel["measure"],panel["bytes"],panel["source"],
              "local",panel["local"])
        for d in DELAYS:
            for label in MASKS:
                t = panel["arms"][str(d)][label]
                print(d,label,t["nodes"],t["branches"],len(t["hull"]),t["existing"],t["dedicated"],
                      tuple(round(float(F(t["probes"][p][0])),7) for p in ("0","1/100","1/20","1")))


if __name__=="__main__":
    show()
