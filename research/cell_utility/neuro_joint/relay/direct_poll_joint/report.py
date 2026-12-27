from fractions import Fraction as F
from .run import HERE,json,check,lock,root
from .coupling import at


def read():
    x = json.loads((HERE/"results.json").read_bytes())
    check(x["source"]==lock(),"lock")
    return x


if __name__=="__main__":
    for name,t in read()["panels"].items():
        for k,row in t.items():
            print(name,k,row["frequency"],row["first_receiver"],row["vertex_min"],
                  row["vertex_max"],row["strict_live"],row["strict_cold"],row["maximizing"])
            for p in ("shared","best_direction","all"):
                print(p,row[p]["vertices"],row[p]["fees"]["live1"])
