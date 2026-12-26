from fractions import Fraction as F
from collections import Counter
import json
from .run import HERE


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    result = read("results.json")
    frozen = read("decisions.json")
    print("prefix boxes",frozen["boxes"],"sets",frozen["sets"])
    for label in ("first_change","first_nonpositive","first_negative"):
        print(label,result[label])
    for q in result["critical"]:
        print(q["id"],q["width_us"]/2e6,q["strict"],q["success_delta"],q["net10_delta"],
              float(F(q["cost_delta"])),q["switches_avoided"])
    for s in ("grid","single"):
        print(s,sorted(Counter(x["id"] for x in result[s]).items()))


if __name__=="__main__":
    show()
