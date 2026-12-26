import json
from fractions import Fraction as F
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    print(data["wire"]["error"])
    for token,solutions in data["tables"].items():
        for name,groups in solutions.items():
            print(token,name)
            for target,row in groups.items():
                q = row["warm"]
                print(target,float(F(q["minimum"])),float(F(q["maximum"])),
                      float(F(q["independent"][0])),float(F(q["shared"])),
                      row["rollout"]["one"]["uses"])
    for path in ("time.json","time_repeat.json"):
        clocks = json.loads((HERE/path).read_bytes())
        print(path,clocks["labels"])
        for method,sample in clocks["modes"].items():
            print(method,sample["elapsed"]["median"],sample["reads"]["sum"])
