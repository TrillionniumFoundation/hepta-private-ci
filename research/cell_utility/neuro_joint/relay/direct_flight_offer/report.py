import json
from .run import HERE
from .value import ORDERS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    data = read("results")
    for name in ("original", "exchanged"):
        print(name, data[name]["physical"])
        for mode in ("original", "reordered"):
            r = data[name][mode]
            print(mode, {k: v for k, v in r.items() if k not in ("shares", "drop")})
            print("endpoint fairhits fairbytes fairnet lasthits lastnet negative zeros min max savings")
            for i, (phi, drop) in enumerate(zip(r["shares"], r["drop"], strict=True)):
                h, b, u, last, net, bad, equal, low, high, saved = phi
                print(i, h/ORDERS, b/ORDERS, u/ORDERS/10000, last, net/10000, bad, equal,
                      low/10000, high/10000, saved, drop)
            panels = data[name]["observed"]["panels"][1 if mode == "reordered" else 0:]
            if mode == "original":
                panels = panels[:1]
            print("different purchase sets", sum(x["values"][i][0] != x["values"][-1][0]
                                                    for x in panels for i in range(256)))
        for clock in ("time", "time_repeat"):
            x = read(clock)
            print(clock, x["total"], x[name]["allocation_check"],
                  *[list(map(sum, zip(*x[name][k], strict=True))) for k in ("preparation", "enumeration")])


if __name__ == "__main__":
    display()
