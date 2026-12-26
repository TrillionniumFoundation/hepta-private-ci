from statistics import median
import json
from .run import HERE,DOMAINS,LAGS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    tables = read("results.json")["panels"]
    for p in ("global","keyed"):
        for lag in LAGS:
            for mode in ("old","single","fold","group"):
                tag = f"{p}/{lag}/{mode}"
                rows = [tables[d][tag] for d in DOMAINS]
                print(tag,*[sum(r.get(k,0) for r in rows)
                            for k in ("bundled","separate","payload","control","total","late","lost")])
    for file in ("clock.json","clock_repeat.json"):
        clocks = read(file)
        for mode in ("old","single","fold","group"):
            keys = [k for k in clocks[DOMAINS[0]]["runs"] if k.endswith("/"+mode)]
            def stat(k):
                return round(median(sum(clocks[d]["runs"][key][k] for d in DOMAINS)
                                    for key in keys)/1e6,3)
            print(file,mode,*map(stat,("setup","replay","teardown","total","cpu","workers")))


if __name__=="__main__":
    show()
