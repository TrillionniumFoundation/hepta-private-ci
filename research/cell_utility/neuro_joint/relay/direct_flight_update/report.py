import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    r = read()
    for name in ("original","exchanged"):
        print(name,[sum(v) for v in zip(*(a["counts"] for a in r[name]),strict=True)])
    for f in ("time","time_repeat"):
        x = read(f)
        print(f,x["total"],x["build"])
        for arm,rows in x["original"]["native"].items():
            paired = x["exchanged"]["native"][arm]
            parts = {}
            for stage,(w,c,n) in rows.items():
                a,b,m = paired[stage]
                denom = (m+n)*(r["repeated"] if stage=="driver" else 1)
                parts[stage] = (round((a+w)/denom),round((b+c)/denom),n+m)
            print(arm,parts)


if __name__=="__main__":
    display()
