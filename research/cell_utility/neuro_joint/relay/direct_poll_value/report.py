from fractions import Fraction as F
import json
from .run import HERE


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    for key,group in read()["panels"].items():
        print(key,group["segments"])
        for name,row in group["configs"].items():
            print(name,row["candidates"],len(row["good"]),len(row["bad"]),row["impossible_uniform"],
                  row["x"],row["y"],row["hull"])
            print([row["probes"][k]["lengths"][2] for k in ("zero","byte_half","round_half","joint")])


if __name__=="__main__":
    show()
