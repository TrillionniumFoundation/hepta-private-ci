import json
from pathlib import Path
from statistics import mean


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def report(data):
    print("all primary comparisons",data["success"])
    for domain,record in data["domains"].items():
        info = record["manifest"]
        b = str(info["primary"])
        priors = record["choices"]
        print(domain,"calibration",info["cal_count"],"budget",b,"actions",priors[b])
        for t,p in record["panels"].items():
            card = p["policies"][b]
            print(t,"number strict at all budgets",sum(v["strict"] for v in p["policies"].values()),
                  "primary",card["strict"],"reply",round(p["always_reply"],6))
            for k,x in card["policies"].items():
                print(" ",k,*(round(x[z],6) for z in ("episodes","rows","represented","charged")))
            print("  ceiling",card["distribution"],"actual",p["streams"]["chosen"])
        print("b, chosen mask, frequent mask, calibration, held rows, gap, charged, strict panels")
        for n in range(1,info["k"]+1):
            sel = priors[str(n)]
            arms = [p["policies"][str(n)] for p in record["panels"].values()]
            stats = [sel["chosen"]["rows"],mean(r["policies"]["chosen"]["rows"] for r in arms),
                     mean(r["distribution"]["rows"]["gap"] for r in arms),
                     mean(r["policies"]["chosen"]["charged"] for r in arms)]
            print(n,sel["chosen"]["mask"],sel["frequent"]["mask"],*(round(v,6) for v in stats),
                  sum(r["strict"] for r in arms))


def clocks(data,table):
    print("total s",*[v/1e9 for v in table["total"]])
    for d,record in data["domains"].items():
        x = table[d]
        print(d,"wall/CPU ms for fit incl audit, calibration, target masses, zeta and scan")
        for field in ("fit","calibration","masses","transform","all_budgets","audit"):
            values = x[field] if field in x else [sum(q[field][i] for q in x["panels"].values()) for i in (0,1)]
            print(" ",field,*[round(v/1e6,3) for v in values])
        for name in ("full","chosen"):
            data_path = [v["streams"][name] for v in record["panels"].values()]
            print(" ",name,*[sum(r[f] for r in data_path) for f in ("bytes","frames","observed")],
                  "wall/CPU s",*[round(sum(p[name]["stream"][i] for p in x["panels"].values())/1e9,4)
                                 for i in (0,1)])


if __name__=="__main__":
    data = read("results.json")
    report(data)
    for key in ("timing.json","timing_repeat.json"):
        clocks(data,read(key))
