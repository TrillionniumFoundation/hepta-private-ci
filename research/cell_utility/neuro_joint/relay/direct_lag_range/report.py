from fractions import Fraction as F
from .run import HERE
import json


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    for group,arms in read("results.json")["panels"].items():
        for k,row in arms.items():
            print(group,k,row["intervals"],row["segments"],row["distinct"],row["first_change_after"])
            for field in ("solved","net","consumed"):
                item = row["fields"][field]
                print(field,float(F(item["min"])),float(F(item["max"])),item["first_max"],
                      item["max_width"],item["increases"],item["decreases"])
                for baseline in ("o4","leader"):
                    if "benchmarks" in item:
                        print(baseline,item["benchmarks"][baseline])


if __name__=="__main__":
    show()
