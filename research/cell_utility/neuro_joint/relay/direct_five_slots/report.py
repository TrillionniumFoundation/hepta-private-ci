import json
from fractions import Fraction as F
from .run import HERE


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    report = read("results.json")
    for n,r in sorted(report["controls"].items()):
        print(n,r["solved"],r["switches"],float(F(r["net"])),float(F(r["agent_cost"])),float(F(r["user_cost"])))
    for k in ("rolling","uniform"):
        distribution = report[k]
        for field in ("solved","net10"):
            row = distribution[field]
            print(k,field,distribution["total"],row["better"],row["equal"],float(F(row["mean"])))
    for mode,d in sorted(report["response"].items()):
        print(mode,d["intervals"],d["distinct_paths"],d["differs_us"],d["wins_static_us"],d["ties_static_us"])
        for lag,v in d["grid"].items():
            a = v["summary"]
            print(lag,v["match"],a["changed"],a["deviations"],a["solved"],a["net"],a["on_time"],a["late"])
        for key,v in d["matched"].items():
            print(key,v["total"],v["net10"]["better"],v["net10"]["equal"],d["width_by_match"][key])


if __name__=="__main__":
    show()
