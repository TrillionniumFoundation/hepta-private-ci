from fractions import Fraction as F
import json
from .run import HERE,DOMAINS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    counts = read("results.json")["held"]
    records = read("decisions.json")["roster"]
    print("arm | successes | nominal fourth | last | switches | net | agent | user | wait_s | service_s")
    for name,row in counts["pooled"]["counts"].items():
        print(name,row["solved"],row["nominal_fourth"],row["last"],row["switches"],float(F(row["net"])),
              *[round(float(F(row[k])),4) if row[k] is not None else "missing" for k in ("agent_cost","user_cost")],
              round(row["wait_us"]/220e6,2),round(row["service_us"]/220e6,2))
    for d in DOMAINS:
        print(d,"issued | consumed | late | missing | peak | same task | interval receipts | cumulative | held success")
        for name,row in records[d]["main"].items():
            s = row["held"]
            print(name,row["issued"],row["consumed"],row["late"],row["missing"],row["peak_unreported"],
                  s["prior_same_task"],s["new"],s["visible_sum"],counts[d]["counts"][name]["solved"])
    for label in ("clock.json","clock_repeat.json"):
        for mode in ("global","keyed"):
            row = read(label)[mode]
            print(label,mode,row["updates"],[(k,r["wall_ns"],r["cpu_ns"]) for k,r in row["timing"].items()])


if __name__=="__main__":
    show()
