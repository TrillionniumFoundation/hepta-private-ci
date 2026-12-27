from .run import HERE
import json


def report(obj):
    print("tables",{k:(v["labels"],v["numbers"]) for k,v in obj["training"]["tables"].items()})
    print("audit",obj["evaluation"]["audit"])
    print("physical",obj["choice"]["calls"])
    for name,panel in obj["evaluation"]["panels"].items():
        print(name,panel["tasks"],panel["accounts"])
        for k,row in panel["policies"].items():
            if name.startswith("unseen") and name!="unseen" and k not in ("none","early","value"):
                continue
            if name=="matched" and k not in ("none","early","value"):
                continue
            print(k,row["reads"],row["hits"],row["false_confirm"],row["changed"],
                  *(round(row[t]/1e12,7) for t in ("raw","expected","gain")),
                  [(p,round(v["net"]/1e12,6)) for p,v in row["prices"].items()])


if __name__=="__main__":
    report(json.loads((HERE/"results.json").read_bytes()))
