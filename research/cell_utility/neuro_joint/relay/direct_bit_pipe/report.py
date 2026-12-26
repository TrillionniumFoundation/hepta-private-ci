import json
from statistics import median
from .run import HERE,DOMAINS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    rows = read("results.json")["panels"]
    for key in sorted(rows[DOMAINS[0]]):
        a = [rows[d][key] for d in DOMAINS]
        print(key,*[sum(r[k] for r in a) for k in
                    ("application","control","forward","backward","purchased","late_frames","lost_attempts")])
    for file in ("clock.json","clock_repeat.json"):
        clocks = read(file)
        for mode in ("counter","counter_sync","stop","push","ready","known"):
            tags = [k for k in clocks[DOMAINS[0]]["runs"] if k.endswith("/"+mode)]
            def measure(section,field):
                return round(median(sum(clocks[d]["runs"][tag][section][field] for d in DOMAINS)
                                    for tag in tags)/1e6,4)
            print(file,mode,*[measure("wall",k) for k in ("start_ns","replay_ns","end_ns","total_ns")],
                  measure("dispatcher","total_ns"),measure("dispatcher","worker_ns"))


if __name__=="__main__":
    show()
