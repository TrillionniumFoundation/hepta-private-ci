from fractions import Fraction as F
from .run import HERE,root,check,lock,json


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"sources")
    return v


if __name__=="__main__":
    v = read()
    print(v["validation"])
    for key in ("log","bill"):
        arm = v[key]
        print(key,{k:item for k,item in arm.items() if k not in ("details","matches")})
        if "details" in arm:
            d = arm["details"]
            print({k:item for k,item in d.items() if k!="schedules"})
            for row in d["schedules"]:
                print(row["n"],row["reserve"],{k:[float(F(x["mean_calls"])),float(F(x["fixed"])),
                    float(F(x["sequential"]))] for k,x in row["invoices"].items()})
