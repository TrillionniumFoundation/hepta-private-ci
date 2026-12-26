import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def show(name,row):
    meta,r = row["summary"],row["results"]
    v = r["trained"]
    print(name,meta["complete"],meta["classes"],meta["eligible"],meta["eligible_rows"],
          r["strict_low"]["selected"],r["strict_low"]["switches"],
          *(r[k]["units"] for k in ("strict_low","strict_high","partial_low","partial_high")),
          "trained",v["admissible"],v["switches"],v["maximum"],v["low"],v["high"])


def report():
    data = read("results.json")
    print("complete tasks, classes, eligible classes/rows, profitable classes/switches, strict and partial units")
    for relation in ("text","bits"):
        print(relation)
        for scale,tables in data["results"][relation].items():
            print(scale)
            for mode,row in tables.items():
                show(mode,row)
        for name,row in data["panels"][relation].items():
            show(name,row)
    for path in ("timing.json","timing_repeat.json"):
        t = read(path)
        print(path,"total wall,CPU s",*[round(a/1e9,4) for a in t["total"]])
        cells = []
        for bundle in t["cases"].values():
            for key,clock in bundle.items():
                cells.extend(list(clock.values()) if key in ("trial","balanced") else [clock])
        print("optimization and verification ms",*[round(sum(c[part][0] for c in cells)/1e6,3)
                                                     for part in ("optimize","verify")])


if __name__=="__main__":
    report()
