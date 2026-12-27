from fractions import Fraction as F
from .run import HERE,json,lock,root,check


def read():
    records = json.loads((HERE/"results.json").read_bytes())
    check(records["source"]==lock(),"program lock")
    return records


if __name__=="__main__":
    v = read()
    p = v["prices"].index("5")
    for name,item in v["panels"].items():
        print(name,item["sizes"],item["rates"])
        for mode in ("grid","continuous"):
            x = item[mode]
            print(mode,x["cases"],float(F(x["source_gain"])),float(F(x["source_cost"])))
            for d,row in x["delays"].items():
                caps = [u["ceiling"] for u in (row,row["return"],row["poll"])]
                caps = [round(float(F(v)),7) if v is not None else "inf" for v in caps]
                prices = [round(float(F(u["fee"]["live1"]["values"][p])),6)
                          for u in (row["return"],row["poll"])]
                print(d,row["first_receiver"],caps,prices,row["return"]["fee"]["live1"]["positive"])
