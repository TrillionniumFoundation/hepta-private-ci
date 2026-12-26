from fractions import Fraction as F
import json
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    for name,block in data["cases"].items():
        print(name,block["tasks"],block["ceiling"])
        for label,row in block["policy"].items():
            print(label,*(float(F(row[s][k])) for s in ("fourth","all")
                          for k in ("solved","switches","net10")))
        print(block["intervals"])
    print(json.dumps(data["overlap"],indent=2,sort_keys=True))
