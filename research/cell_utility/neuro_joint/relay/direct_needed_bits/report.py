import json
from .run import HERE,DOMAINS
from .replay import LAGS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    decision = read("decisions.json")["roster"]
    results = read("results.json")["outcomes"]
    for d in DOMAINS:
        print(d,decision[d]["timing"])
        for mode in ("global","keyed"):
            for lag in LAGS:
                tags = [f"{mode}/{lag}/{which}" for which in ("first","last")]
                r = results[d][tags[0]]
                x,y = [decision[d]["profiles"][k]["counts"] for k in tags]
                print(d,mode,lag,x["returned"],x["subscribe_until"],x["purchases"],y["purchases"],
                      r["offline_lower"],r["max_certificate"],r["unique_pivots"],r["unconditional"])


if __name__=="__main__":
    show()
