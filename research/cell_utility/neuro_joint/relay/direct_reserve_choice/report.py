import json
from fractions import Fraction as F
from .run import HERE,DOMAINS


def read(name):
    return json.loads((HERE/name).read_bytes())


def rows(results,label):
    return {name:dict(zip(results["columns"],values,strict=True))
            for name,values in results["panels"][label]["rows"].items()}


def charges(frozen,d):
    panel = frozen["roster"][d]
    return {name:dict(zip(panel["legend"],values,strict=True))
            for name,values in panel["counts"].items()}


def show():
    scores,selection = read("results.json"),read("decisions.json")
    table = rows(scores,"pooled")
    ledger = [charges(selection,d) for d in DOMAINS]
    print("policy success switches net net_vs_fallback proposals overrides credits observed late spent")
    for name,s in table.items():
        print(name,s["solved"],s["switches"],float(F(s["net"])),float(F(s["net_minus_fallback"])),
              *[sum(r[name][k] for r in ledger) for k in
                ("offered","accepted","credits","reported","late","spent10")])
    for file in ("clock.json","clock_repeat.json"):
        for mode in ("global","keyed"):
            row = read(file)[mode]
            print(file,mode,row["updates"],row["max_abs"],
                  [(k,r["wall_ns"],r["cpu_ns"]) for k,r in row["timing"].items()])


if __name__=="__main__":
    show()
