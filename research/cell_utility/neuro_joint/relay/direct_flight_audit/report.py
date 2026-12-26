import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def report():
    r = read("audit")["result"]
    print(r["setup"], r["serving"], r["extra"])
    print("day", r["days"])
    print("unknown", r["unresolved"], "mask bytes", r["logical_bytes"])
    for j in (0, 255, 256):
        print("column", j, r["data"][j], r["data"][j][0]+r["unresolved"])
    print("accounting", r["audited"])
    for name in ("time", "time_repeat"):
        row = read(name)
        print(name, row["total"], row["bitsets"], row["extra"])
    print(read("verification"))


if __name__ == "__main__":
    report()
