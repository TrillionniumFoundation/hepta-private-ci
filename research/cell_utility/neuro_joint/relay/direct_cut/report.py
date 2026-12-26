import json
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def show(k,r):
    c = r["certificate"]
    print(k,r["classes"],r["selected"],r["switches"],*[round(x,6) for x in
         [r["robust"],*[r["other"][j] for j in ("uniform","same","unmatched_zero","unmatched_one")]]],
         *(c[key] for key in ("supply","flow","units","denominator")))


def report():
    data = read("results.json")
    print("scope, classes, chosen, switches, worst, uniform, fixed, missing 0 and 1, supply, flow, units, denom")
    for key,record in data["results"].items():
        print(key,record["earlier"])
        for name,v in record["classes"].items():
            show(name,v)
    for k,v in data["panels"].items():
        show(k,v)
    for name in ("timing.json","timing_repeat.json"):
        data = read(name)
        print(name,"total s",*[x/1e9 for x in data["total"]])
        for weight in ("trial","balanced"):
            rows = list(data["clocks"][weight].values())
            print(weight,"median wall/CPU us",[(k,*[round(median(v[k][i] for v in rows)/1e3,3) for i in (0,1)])
                                               for k in ("construct","solve","verify")])


if __name__=="__main__":
    report()
