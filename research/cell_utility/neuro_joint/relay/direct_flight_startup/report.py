from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def sums(cases):
    return [list(map(sum,zip(*rows,strict=True))) for rows in zip(*cases,strict=True)]


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for k,v in data["sessions"].items():
        print(k,v)
    for role in ("original","exchanged"):
        for key,rows in data[role].items():
            print(role,key,"prior")
            for i,r in enumerate(rows[0]):
                print(i,r)
            print(role,key,"assigned")
            for i,r in enumerate(sums(rows[1:])):
                print(i,r)
    for f in ("time.json","time_repeat.json"):
        stamps = json.loads((HERE/f).read_bytes())
        for k in data["sessions"]:
            t = stamps[k]
            print(f,k,{j:round(v/1e6,3) for j,v in t.items()})


if __name__=="__main__":
    report()
