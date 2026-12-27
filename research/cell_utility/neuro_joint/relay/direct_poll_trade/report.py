from fractions import Fraction as F
from .run import HERE,root,json,check,lock


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"program")
    return v


if __name__=="__main__":
    v = read()
    print(v["base"],v["old"],v["fixed"])
    for field in ("log","bill"):
        t = v[field]
        print(field,t["lookup"],t["best"])
        for row in t["options"]:
            print(row)
