from .run import HERE
import json


def report(obj):
    print(obj["choice"]["calls"])
    print("price rule status_reads hits net_loss account_loss expected_net strict branch reached different_first changed_second different_path")
    for tag,group in obj["evaluation"]["panels"].items():
        print(tag,group["accounts"])
        for price,rows in group["prices"].items():
            for method,x in rows.items():
                if tag not in ("all","unseen") and method!="adaptive":
                    continue
                print(price,method,x["calls"],x["hits"],
                      *(round(x[k]/1e12,8) for k in ("net","macro","expected")),
                      *(x[k] for k in ("strict","branch","reached","different_first","changed_second","different_path")))


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
