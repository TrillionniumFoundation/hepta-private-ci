from collections import Counter
import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def pooled(rows,key,fields):
    values = [r["oracle"] if key=="oracle" else r["methods"][key] for r in rows]
    return dict(zip(fields,map(sum,zip(*(v["counts"] for v in values),strict=True)),strict=True))


def display():
    both = read()
    for name in ("original","exchanged"):
        source = both[name]["observed"]
        fields,p = source["fields"],source["panels"]
        print(name,both[name]["physical"])
        for group in (p[:1],p[1:]):
            r = [v for row in group for v in row["positive"]]
            print(len(group),sum(row["direct"] for row in group),sum(row["attempts"] for row in group),
                  list(map(sum,zip(*(row["old"] for row in group),strict=True))))
            print(Counter((v["kind"],v["gate"]) for v in r))
            print(Counter((v["one"].bit_count(),len(v["two"])) for v in r if v["kind"]!="local"))
            print("shares /5040",list(map(sum,zip(*(v["shares"] for v in r),strict=True))))
            for k in ["oracle",*group[0]["methods"]]:
                b = pooled(group,k,fields)
                if len(group)==1 and k not in ("oracle","forward_7_open_all","forward_7_local_stop"):
                    continue
                print(k,*(b[x] for x in ("hit","two","queries","empty","sent","repeated","requests_wire",
                                         "authorization_wire","net_active","net_new","overhead_8",
                                         "overhead_32","rounds","setup")))
                if k in ("oracle","forward_7_open_all","forward_7_open_stop"):
                    print(b)
    for fn in ("time","time_repeat"):
        t = read(fn)
        print(fn,t["total"],*[sum(a[0] for a in t[name]["projection_and_coverage"])
                          for name in ("original","exchanged")])


if __name__ == "__main__":
    display()
