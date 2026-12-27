from collections import Counter
from .run import HERE,check,json,lock,PINS


def read():
    obj = json.loads((HERE/"results.json").read_bytes())
    check(obj["source"]==lock() and obj["methods"]==PINS,"source")
    return obj


def total(panel):
    out = Counter()
    for record in panel["teachers"].values():
        out.update(record)
    out["max_writes"] = max(r["max_writes"] for r in panel["teachers"].values())
    return out


if __name__=="__main__":
    for d,v in read()["domains"].items():
        print(d,"unrepresented write methods",v["unseen"])
        for k in ("train","held"):
            group = v[k]
            print(k,"targets",group["gold"])
            print(k,"observations",dict(total(group)))
            print(k,"groups",group["groups"])
