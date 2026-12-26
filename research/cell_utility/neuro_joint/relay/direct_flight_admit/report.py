import json
from .run import HERE
from .admission import CAPS,POLICIES
from .study import summary


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    x = read("results")
    for name in ("original","exchanged"):
        all_rows = x[name]["observed"]["panels"]
        for group,panels in (("original",all_rows[:1]), ("reordered",all_rows[1:])):
            for fee in ("absolute","context"):
                costs = [p["wire"]+p["info"][fee]["fee"]+13*p["m"] for p in panels]
                print(name,group,fee, "min-max",min(costs),max(costs),
                      "outside",sum(any(p["info"][fee]["outside"]) for p in panels))
            for mode in ("instant","close","next_close","after_audit"):
                cases = [summary(panels,"context",mode,b) for b in CAPS]
                print(name,group,mode)
                for method in POLICIES:
                    print(method,[r[method]["replay"]["admitted"] for r in cases])
                print("informed",[r["informed"] for r in cases])
                if group == "reordered" and mode in ("instant","close"):
                    for n in ((512,1535,1548,1608) if mode == "instant" else (9535,9548,9608)):
                        print(n, cases[CAPS.index(n)]["visible"])
    for k in ("time","time_repeat"):
        t = read(k)
        print(k, t["total"],*[list(map(sum,zip(*t[n]["admissions_and_oracles"],strict=True)))
                              for n in ("original","exchanged")])


if __name__ == "__main__":
    display()
