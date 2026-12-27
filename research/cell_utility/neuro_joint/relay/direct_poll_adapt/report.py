from fractions import Fraction as F
from .run import HERE,json,lock,root,check


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"program")
    return v


if __name__=="__main__":
    v = read()
    print(v["channels"])
    for risk,item in (v["cases"] or {}).items():
        print(risk,item["bound"],item["prior"],item["achieved"])
        if item["witness"]:
            print({k:float(F(n)) for k,n in item["witness"].items()})
