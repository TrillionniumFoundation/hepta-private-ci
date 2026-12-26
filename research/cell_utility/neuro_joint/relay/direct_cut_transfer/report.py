import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def report():
    train = read("training.json")
    values = read("results.json")
    panels = values["panels"]
    for size in ("4","8","16","all"):
        t = train["models"][size]["teacher"]
        print(size,"training teacher fit and logical pairs",t["net"],t["cost"])
        for key in ("teacher","global","domain","panel","foreign","teacher_constant","panel_constant",
                    "global_constant"):
            rows = [p["scores"][size][key] for p in panels.values()]
            print(" ",key,*(sum(r[name] for r in rows)
                        for name in ("seen","switches","wins","losses","low","actual","high","fixed","maximum")))
    for cap in ("4","8"):
        cells = [p["matched"][cap]["differences"] for p in panels.values()]
        for k in cells[0]:
            print(cap,k,*[sum(op(c[k]) for c in cells) for op in (lambda x:x>0,lambda x:x==0,lambda x:x<0)])
    for k,p in panels.items():
        row = p["scores"]["4"]["teacher"]
        print(k,"cap 4",row,"margins",p["matched"]["4"]["differences"])
    for file in ("timing.json","timing_repeat.json"):
        data = read(file)
        print(file,"total s",*[round(v/1e9,5) for v in data["total"]])
        print("fit, audit and projection s",*[round(obj[0]/1e9,5)
              for obj in (data["fit"]["total"],data["evaluation"],data["projection"])])
        fits = [v for panel in data["fit"]["tables"].values() for v in panel.values()]
        print("construct/solve/verification sum ms",
              *[round(sum(item[k][0] for item in fits)/1e6,3) for k in ("construct","solve","audit")])


if __name__=="__main__":
    report()
