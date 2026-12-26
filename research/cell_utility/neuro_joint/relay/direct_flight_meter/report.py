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
        p = x[name]["observed"]["panels"]
        for panels in (p[:1],p[1:]):
            print(name,len(panels))
            for width,rule in CASES:
                key = f"{rule}_{width}"
                data = [r["profiles"][key] for r in panels]
                values = total(r["counts"] for r in data)
                stop = sum(r["stopped"] is not None for r in data)
                print(key,values,total(r["trace"] for r in data),sum(sum(r["senders"]) for r in data),
                      stop,max(r["background"] for r in data),*[sum(r[k] for r in data) for k in
                                                              ("up","down","fee","net")])
    for k in ("time","time_repeat"):
        x = read(k)
        print(k,x["total"],*[total(x[n]["meters_and_verification"]) for n in ("original","exchanged")])


if __name__ == "__main__":
    display()
