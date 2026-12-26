import json
from .run import HERE
from .ledger import RATES, TIMES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original","exchanged"):
        x = result[name]
        for group in ("original","reordered"):
            y = x[group]
            print(name,group)
            for j,mode in enumerate(TIMES):
                key = (len(RATES)+1)*len(TIMES)+j
                p = y["paid"][key]
                print(mode, p["peak"], p["loss"], p["temporary"], p["pre_max"],p["pre_loss"],
                      [row[0] for row in p["failed"]], p["stage"])
            print("stress", {k: [v[20]["peak"][1], v[20]["loss"]] for k,v in y.items()})
            if group == "reordered":
                for r, rate in enumerate(RATES):
                    for h, fee in enumerate(("absolute","context")):
                        vals = y["paid"][(len(RATES)*h+r)*4:(len(RATES)*h+r+1)*4]
                        print(fee,rate, "max", [v["peak"][1] for v in vals], "loss",vals[0]["loss"])
        for name_time in ("time","time_repeat"):
            t = read(name_time)
            print(name_time, t["total"], [sum(y) for y in zip(*t[name]["reserve_check"], strict=True)])


if __name__ == "__main__":
    display()
