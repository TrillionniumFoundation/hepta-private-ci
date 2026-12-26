"""Descriptive only. No new fits or tests selected by score."""
import json
from pathlib import Path
from statistics import mean,median

HERE = Path(__file__).resolve().parent
MAIN = "first_task_parent"


def read(name):
    return json.loads((HERE/name).read_bytes())


def summary():
    result = read("results.json")
    rows = result["panels"]
    print("all contrasts",result["success"])
    for k in ("last","local","hash"):
        contrasts = [p["compared"][k] for p in rows.values()]
        print(k,"mean",mean(c["delta"] for c in contrasts),"wins",sum(c["delta"]<0 for c in contrasts),
              "adjusted",sum(c["interval"][1]<0 for c in contrasts),
              "max upper",max(c["interval"][1] for c in contrasts))
    primary = lambda p:p["cases"][MAIN]["shared"]["brier"]
    for k in ("previous","guard","plain","full"):
        losses = [(p[k] if k=="previous" else p["controls"][k])["brier"] for p in rows.values()]
        print(k,mean(losses),"wins vs",sum(primary(p)<v for p,v in zip(rows.values(),losses,strict=True)))
    print("panel main last local hash guard upper-last upper-local upper-hash")
    for key,p in rows.items():
        values = [primary(p),p["previous"]["brier"],p["cases"][MAIN]["local"]["brier"],
                  p["cases"]["hash_task_parent"]["shared"]["brier"],p["controls"]["guard"]["brier"],
                  *[p["compared"][k]["interval"][1] for k in ("last","local","hash")]]
        print(key,*(round(x,6) for x in values))
    base = next(iter(rows.values()))
    print("name, Brier shared/local, hit, cleaned Brier, called, missing, local_missing")
    for key in sorted(base["cases"]):
        cases = [p["cases"][key] for p in rows.values()]
        scores = [mean(c[scope][metric] for c in cases) for scope,metric in
                  (("shared","brier"),("local","brier"),("shared","hit"),("shared","clean_brier"),
                   ("shared","called"))]
        print(key,*(round(x,7) for x in scores),sum(c["missing"] for c in cases),
              sum(c["local_missing"] for c in cases))
    for teacher in ("gpt","o4"):
        panel = rows[teacher+"_first_8"]["cases"]
        print(teacher,{k:v["query"] for k,v in panel.items() if k.endswith("task_parent")})
    for group in ("task","event",MAIN):
        certs = [c["certificate"] for p in rows.values() for k,c in p["cases"].items() if group in k]
        print(group,"exact",mean(c["exact"] for c in certs),"max abs",max(abs(c["delta"]) for c in certs),
              "max bound",max(c["bound"] for c in certs))
    for file in ("timing.json","timing_repeat.json"):
        logs = read(file)
        print(file,"wall, CPU s",*[v/1e9 for v in logs["total"]],"build",logs["build"]["total"][0]/1e9,
              "archive",logs["projection"][0]/1e9)
        for group in ("task","event"):
            cases = [c for p in logs["panels"].values() for k,c in p["cases"].items() if group in k]
            for name in ("hia","c","python"):
                print(group,name,"fit wall,CPU,count wall us",*[round(median(c["fits"][name][i] for c in cases)/1e3,3)
                                                         for i in range(3)])
            ratio = lambda i:median(c["fits"]["hia"][i]/c["fits"]["c"][i] for c in cases)
            print("fit and count ratios",ratio(0),ratio(2),"query, scoring us",
                  *(median(c[k][0] for c in cases)/1e3 for k in ("query","score")))


if __name__=="__main__":
    summary()
