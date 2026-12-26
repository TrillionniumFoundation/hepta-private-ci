import json
from .run import HERE
from .study import CASES


def read(k="results"):
    return json.loads((HERE/(k+".json")).read_bytes())


def total(rows):
    return list(map(sum,zip(*rows,strict=True)))


def display():
    x = read()
    for name in ("original","exchanged"):
        panels = x[name]["observed"]["panels"]
        print(name)
        for width,rule,mode in CASES:
            key = f"{rule}_{width}_{mode}"
            old = panels[0]["profiles"][key]
            data = [p["profiles"][key] for p in panels[1:]]
            values = total(r["counts"] for r in data)
            stop = sum(r["stopped"] is not None for r in data)
            print(key,[old["trace"][0],old["net"]],values[7:],total(r["trace"] for r in data),
                  stop,max(r["background"] for r in data),*[sum(r[k] for r in data) for k in
                                                          ("up","down","fee","net")])
    for k in ("time","time_repeat"):
        x = read(k)
        print(k,x["total"],*[total(x[n]["meters_and_verification"]) for n in ("original","exchanged")])


if __name__ == "__main__":
    display()
