import json
from fractions import Fraction as F
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    for token,record in data["tables"].items():
        for label,sol in record.items():
            bank = sol["bank"]
            print(token,label,bank["nodes"],bank["states"],bank["width"],
                  sol["original"],sol["joined_bitmap"],bank["cold"],float(F(sol["one"])))
            for target,row in sol["targets"].items():
                print(target,row["wins"]["bank"],row["wins"]["moving"],
                      row["paid_vs_hidden"].get("bank",{}).get("span"))
