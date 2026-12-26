import json
from .run import HERE
from .verify import ARMS


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def summarize(rows):
    return [sum(r[k] for r in rows) for k in ("wire","sales","background","controls","net")]+[
        sum(r["writes"]-2079 for r in rows),*[sum(r["adjusted"][i] for r in rows) for i in (1,2)],
        sum(r["prior_net"][2] for r in rows)]


def display():
    x = read()
    print(x["verified"],{k:x["artifacts"][k]["size"] for k in ("hia","c")})
    for name in ("original","exchanged"):
        p = x[name]["observed"]["panels"]
        for r,w,_ in ARMS:
            key = f"{r}_{w}"
            print(name,key,summarize([p[0][key]]),summarize([v[key] for v in p[1:]]))
    for name in ("time","time_repeat"):
        c = read(name)
        print(name,c["total"],c["build"])
        a = [c[k]["ipc"] for k in ("original","exchanged")]
        for k in a[0]["native"]:
            rows = a[0]["native"][k]+a[1]["native"][k]
            loops = c["loops"] if k.endswith("_driver") else 1
            print(k,len(rows),*[round(sum(t)/(len(rows)*loops)) for t in zip(*rows,strict=True)])
        for key in a[0]:
            if key == "native":
                continue
            rows = a[0][key]+a[1][key]
            print(key,*[round(sum(t)/len(rows)/(1 if j == 5 else (7e6 if j>5 else 1e6)),3)
                        for j,t in enumerate(zip(*rows,strict=True))])


if __name__ == "__main__":
    display()
