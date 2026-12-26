"""Read only the committed numerical reports. No simulator required."""
from collections import Counter
from pathlib import Path
from statistics import median
import json

HERE = Path(__file__).resolve().parent


def panel(rows,key,fields):
    cases = [r[key] for r in rows]
    amounts = dict(zip(fields,map(sum,zip(*(r["counts"] for r in cases),strict=True)),strict=True))
    delays = Counter(3-(e//8)%4 for r in cases for e,_ in r["sales"])
    directions = [sum(c["support"][j] for c in cases) for j in (0,1)]
    total = [sum(c["total"][j] for c in cases) for j in (0,1)]
    return dict(cost=amounts,wait=[delays[d] for d in range(4)],base=directions,total=total,
                positive=sum(c["counts"][11]>0 for c in cases),
                sessions=total[0]-sum(directions)-amounts["wire"])


def timer(data,key):
    fields = data["fields"]
    unit = [1 if k=="instrumentation" else 1e-6 for k in fields]
    samples = data["rows"][key][1:]
    return {k:round(median(r[j] for r in samples)*unit[j],3) for j,k in enumerate(fields)}


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    times = [json.loads((HERE/s).read_bytes()) for s in ("time.json","time_repeat.json")]
    for role in ("original","exchanged"):
        inputs = data[role]["observed"]
        for key in inputs["rules"]:
            print(role,key)
            print("prior",panel(inputs["panels"][:1],key,inputs["fields"]))
            print("assigned",panel(inputs["panels"][1:],key,inputs["fields"]))
            for timing in times:
                print("phase medians in ms, instrumentation in bytes",timer(timing[role],key))
    for timing in times:
        workers = sum(row[7] for role in ("original","exchanged")
                      for samples in timing[role]["rows"].values() for row in samples)
        a,b = timing["total"]
        print("wall, parent CPU, child CPU, parent plus child CPU in s",a/1e9,b/1e9,workers/1e9,(b+workers)/1e9)


if __name__=="__main__":
    report()
