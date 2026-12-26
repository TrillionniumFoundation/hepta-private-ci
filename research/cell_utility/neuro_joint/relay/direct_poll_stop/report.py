import json
from .run import HERE


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    r = read("results.json")
    training = read("training.json")
    for name,item in r["reports"].items():
        role,quota,cost,mode = name.split("/")
        if role=="pooled" or quota=="guard" and cost=="1":
            print(name,item["k"],training["policies"][name]["net_milli"],item["net"],
                  *[item[k]["sum_grid"] for k in ("fixed","zero","full","oracle")],
                  item["fixed"]["width"],item["fixed"]["min"],item["fixed"]["max"])
    print("plans",len(r["plans"]))
    for k,v in r["plans"].items():
        print(k,v["grid"],v["stops"])


if __name__=="__main__":
    show()
