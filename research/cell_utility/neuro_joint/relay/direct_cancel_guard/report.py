from .run import HERE
import json


def report(obj):
    print(obj["choice"]["calls"])
    print("price rule reserved spent accepted exact early unresolved hits false wins losses worst gain macro per-account")
    for tag,group in obj["evaluation"]["panels"].items():
        print(tag,group["accounts"])
        for price,rows in group["prices"].items():
            for method,x in rows.items():
                if tag not in ("all","unseen") and method!="safe":
                    continue
                print(price,method,*(x[k] for k in ("reserved","calls","accepted","exact","early_exact","partial",
                                                  "hits","false_confirm","improved","lost")),
                      *(round(x[k]/1e12,8) for k in ("worst","gain","macro_gain")),x["accounts"])


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
