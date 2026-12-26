from fractions import Fraction as F
import json
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    for name,item in data["prices"].items():
        print(name,item["lower"],item["upper"],item["iterations"],item["charges"])
        for key,entry in item["targets"].items():
            print(key,*(float(F(entry[label])) for label in
                        ("real_joint","synthetic_joint","real_min_full","synthetic_min_full")))
    print(data["increase"],data["ceiling"],data["cost"],data["strict_reuse"])
