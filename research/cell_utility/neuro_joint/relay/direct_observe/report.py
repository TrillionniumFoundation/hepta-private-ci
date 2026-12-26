"""Display summaries collected by the two verification runs."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def present():
    data = read("results.json")
    print("panel threshold",data["success"])
    for d,record in data["domains"].items():
        print(d,"registries",[record["manifest"][k] for k in ("subset","full")],"fit",record["training"])
        for t,panel in record["panels"].items():
            print(t,panel["counts"])
            for k,v in panel["loss"].items():
                n = v["counts"]
                keys = ("coverage","charged","conditional","control","always_reply")
                print(" ",k,v["tasks"],v["represented_tasks"],n["targets"],n["calls"],n["represented"],
                      n["called"],n["miss"],n["false"],
                      *(None if v[a] is None else round(v[a],6) for a in keys))
            print("  frames/bytes",[(p,q["frames"],q["bytes"]) for p,q in panel["profiles"].items()])
    for file in ("timing.json","timing_repeat.json"):
        timing = read(file)
        print(file,"total",*[v/1e9 for v in timing["total"]])
        for d,record in data["domains"].items():
            clock = timing[d]
            print(" ",d,"fit wall,CPU",*[round(v/1e9,4) for v in clock["training"]["stream"]])
            for name in ("full","limited"):
                octets,frames = (sum(p["profiles"][name][key] for p in record["panels"].values())
                                 for key in ("bytes","frames"))
                wall,cpu = [sum(p[name]["stream"][i] for p in clock["panels"].values()) for i in (0,1)]
                print(" ",name,octets,frames,round(wall/1e9,4),round(cpu/1e9,4),
                      round(wall/frames/1e6,4),"ms/frame")


if __name__=="__main__":
    present()
