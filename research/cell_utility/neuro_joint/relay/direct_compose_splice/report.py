from collections import Counter
from .run import HERE,lock,check,json,PINS


def read():
    out = json.loads((HERE/"results.json").read_bytes())
    check(out["source"]==lock() and out["methods"]==PINS,"source")
    return out


if __name__=="__main__":
    total = Counter()
    for d,v in read()["domains"].items():
        for s,p in v.items():
            print(d,s,p["pre"])
            for name,group in p["panels"].items():
                row = Counter(group["all"])
                total.update(row)
                print(name,[row[k] for k in ("valid","searched","single","pooled","prune/reward",
                      "reorder/reward","weave/reward","pool/reward","weave_over_reorder/reward",
                      "candidates","operations","cut")])
    print("all cohorts including repeated groups",dict(total))
