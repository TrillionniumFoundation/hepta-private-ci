import json
from .run import HERE
from .task import METHODS


def report(obj):
    print("training",obj["model"]["training"])
    data = obj["evaluation"]
    print("exposure",{k:v for k,v in data.items() if k not in ("accounts","rows")})
    for key,rows in data["rows"].items():
        print(key,rows["tasks"],rows["valid"],"hindsight",rows["min_valid_queries"])
        print("queries",[rows[m+"/queries"] for m in METHODS],
              "gap",[rows.get(m+"/gap",0) for m in METHODS])
    print("accounts",data["accounts"]["all"])
    print("all",data["rows"]["all"])


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
