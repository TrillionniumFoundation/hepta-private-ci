from .run import HERE
from .witness import UNIT,MASS,WEIGHT,MODES
import json


def report():
    den = UNIT*WEIGHT*WEIGHT
    rows = json.loads((HERE/"results.json").read_bytes())["reports"]
    for name,entry in rows.items():
        print(name,entry["hard"]["keys"])
        print("hard",entry["hard"]["optimum"]/UNIT,[v/UNIT for v in entry["hard"]["margins"]])
        for mode in MODES:
            r = entry[mode]
            print(mode,r["lower"]/den,r["upper"]/(den*MASS),[v/den for v in r["margins"]])


if __name__=="__main__":
    report()
