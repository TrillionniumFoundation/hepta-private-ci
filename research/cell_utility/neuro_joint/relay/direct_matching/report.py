import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def report():
    panels = read("results.json")["panels"]
    for k,v in panels.items():
        p = v["mix"]
        free = p["free"]
        c = free["conditional"]
        print(k,"m,actual,min,mean,max,p(>0)",free["switches"],round(free["observed"],6),
              *(round(c[key],6) for key in ("low","mean","high","probability")))
        for kind in ("bits","text"):
            a = p[kind]
            print(kind,*(a[key] for key in ("all_four","switch_tasks","impossible","affected","feasible_switches")),
                  "matches, bounds",*(tuple(a[name][key] for key in ("matched","low_units","high_units"))
                                     for name in ("fixed","maximum")))
    for policy in ("mix","mix16_risk","constant"):
        for mode in ("free","bits","text"):
            a = [row[policy][mode] for row in panels.values()]
            print(policy,mode,"tasks,switches,active,all_four,impossible,affected,feasible_switches",
                  *(sum(v[k] for v in a) for k in ("tasks","switches","switch_tasks","all_four","impossible",
                                                  "affected","feasible_switches")))
            print("fixed/maximum",*(tuple(sum(v[name][key] for v in a) for key in
                                            ("matched","unknown","low_units","high_units"))
                                     for name in ("fixed","maximum")))
    for item in ("timing.json","timing_repeat.json"):
        print(item,*[v/1e9 for v in read(item)["total"]])


if __name__=="__main__":
    report()
