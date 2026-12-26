import json
from .run import HERE


if __name__=="__main__":
    result = json.loads((HERE/"results.json").read_bytes())
    for table in ("cases","excluding_inversions"):
        for d,panel in result[table].items():
            print(table,d,panel["tasks"])
            for key,values in panel["policy"].items():
                print(key,values["fourth"]["solved"],values["all"]["solved"],values["all"]["switches"])
    print(json.dumps(result["time"],indent=2))
