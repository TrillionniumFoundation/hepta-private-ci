import json
from fractions import Fraction as F
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    print(data["design"])
    for key,line in data["targets"].items():
        print(key,line["goals"],line["charges"]["joint"]["approved"],
              float(F(line["joint_risk"]["independent"][0])))
    for origin,values in data["controls"].items():
        for label,stats in values.items():
            print(origin,label,float(F(stats["joint"])),stats["amortized"])
