from fractions import Fraction as F
import json
from .run import HERE


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    for name,panel in read()["panels"].items():
        print(name,panel["nodes"],panel["branches"],panel["measure"],panel["worlds"])
        for price,v in panel["prices"].items():
            print(price,v["k"],v["training"],v["best_fixed"],v["cut"],v["omniscient"])
            for cap in ("0","100","500","1000","None"):
                row = v["records"][cap]
                print(cap,row["mean"],float(F(row["mean"])),*[row[k] for k in
                      ("least","best","served","win","loss","nodes","branching","biggest_wire","biggest_rounds")])


if __name__=="__main__":
    show()
