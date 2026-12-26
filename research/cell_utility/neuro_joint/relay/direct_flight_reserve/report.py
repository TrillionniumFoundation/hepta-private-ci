import json
from .run import HERE
from .dynamic import TIMES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    data = read("results")
    print("synthetic", {k:{col:v for col,v in row.items() if col!="trace"} for k,row in data["synthetic"].items()})
    for name in ("original","exchanged"):
        x = data[name]
        for group in ("original","reordered"):
            y = x[group]
            print(name,group,y["possible"],y["checked"])
            for j,label in enumerate(TIMES):
                print(label,y["summaries"][20+j])
            for r in range(8):
                print(r, [s["maximum"] for s in y["summaries"][4*r:4*r+4]])
        for i,p in enumerate(x["observed"]["panels"]):
            for j,label in enumerate(TIMES):
                r = p["rows"][20+j]
                if r["peak"] > r["extreme"]:
                    print("mixed", i, label, r)
    for key in ("time","time_repeat"):
        t = read(key)
        print(key,t["total"],*[list(map(sum,zip(*t[name]["dynamic_and_enumeration"],strict=True)))
                              for name in ("original","exchanged")])


if __name__ == "__main__":
    display()
