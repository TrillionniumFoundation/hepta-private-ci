import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def mean(parts,d=1):
    return [round(sum(row[i] for row in parts)/sum(row[2] for row in parts)/d) for i in (0,1)]


def work(row):
    return [sum(row[k][i] for k in ("prepare","single","decode")) for i in (0,1)]+[row["single"][2]]


def display():
    r = read()
    names = ("original","exchanged")
    entries = sum(x["counts"][1]+x["counts"][2] for n in names for x in r[n])
    closures = sum(len(r[n]) for n in names)*12*8
    print("entries, days",entries,closures)
    for layout,n in (("dense",closures*384),("active",entries)):
        print(layout,"bytes",16*closures+24*n,16*n)
    for f in ("time","time_repeat"):
        x = read(f)
        print(f,x["total"],x["build"])
        print("daily means ns [wall, cpu]")
        print("python",mean([x[n]["python"] for n in names]))
        for arm,rows in x["original"]["native"].items():
            paired = x["exchanged"]["native"][arm]
            parts = {}
            for stage,v in rows.items():
                parts[stage] = mean([v,paired[stage]],r["repeated"] if stage=="driver" else 1)
            print(arm,parts,"prepare+single+decode",mean([work(rows),work(paired)]))
        for k in sorted(x["density"],key=int):
            row = x["density"][k]
            print(k,{key:mean([work(value) if key!="python" else value]) for key,value in row.items()})


if __name__=="__main__":
    display()
