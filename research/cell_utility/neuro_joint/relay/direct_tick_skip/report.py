from statistics import median
import json
from .run import HERE,DOMAINS,LAGS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    panels = read("results.json")["panels"]
    fields = ("assignment","control","payload","total","polls","multiple","zero_poll","extra_command",
              "deferred","total_deferred_ticks","missed_before_last","late","lost")
    print(" ".join(fields))
    for tag in sorted(panels[DOMAINS[0]]):
        print(tag,*[sum(panels[d][tag][k] for d in DOMAINS) for k in fields])
    for file in ("clock.json","clock_repeat.json"):
        timings = read(file)
        for mode in ("fixed","eager","guard","one"):
            tags = [x for x in panels[DOMAINS[0]] if x.endswith("/"+mode)]
            def cost(k):
                return round(median(sum(timings[d]["runs"][tag][k] for d in DOMAINS) for tag in tags)/1e6,3)
            print(file,mode,*map(cost,("setup","replay","teardown","total","cpu","workers")))


if __name__=="__main__":
    show()
