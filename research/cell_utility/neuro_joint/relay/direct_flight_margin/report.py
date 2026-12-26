from fractions import Fraction as F
import json
from .run import HERE,BASIS,PAYLOAD


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    base = json.loads((BASIS/"results.json").read_bytes())
    print("first crossing",data["boundary"])
    print("counterexamples",data["counterexample"])
    for horizon in sorted(data["proof"],key=int):
        proof = data["proof"][horizon]
        print(horizon,proof["transitions"],proof["valid"],proof["charges"])
    for n,key in base["exchanged"]["matched"]["fresh"].items():
        print(n,{mode:round(float(F(data["charges"][key][mode]["mixed"][2])),6)
                 for mode in PAYLOAD})


if __name__=="__main__":
    report()
