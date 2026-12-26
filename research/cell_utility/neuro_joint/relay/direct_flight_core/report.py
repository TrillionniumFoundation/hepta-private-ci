from fractions import Fraction
import json
from .run import HERE
from .verify import ORDERS


def read():
    return json.loads((HERE/"results.json").read_bytes())


def display():
    x = read()
    for name in ("original", "exchanged"):
        data = x[name]
        print(name)
        for group in ("prior", "separate", "fixed", "flexible"):
            contract = data[group]

            def score(row):
                return [round(a/(contract["scale"]*10000), 7) for a in row]

            print(group, contract["fees"], contract["net"], contract["packed"],
                  contract["duplicate_single"], contract["duplicate_packing"])
            print("target", score(contract["target"]), "subsidies", *map(score, contract["supplement"]))
            if group == "separate":
                print("free", contract["free"], "negative", contract["signed_negative"],
                      "violations", contract["signed_worst"])
            else:
                print("witness", contract["certificate"], "worst", contract["signed_worst"],
                      contract["clip_worst"], "packing", contract["packing"])
        for i, p in enumerate(data["panels"], start=1):
            print(i, p["net"], p["target"][1]//p["scale"], p["packed"],
                  Fraction(p["target"][2],p["scale"]), p["duplicate_single"], p["duplicate_packing"],
                  p["packing"], [round(n/ORDERS, 3) for n in [p["signed_worst"][1], p["clip_worst"][1]]])


if __name__ == "__main__":
    display()
