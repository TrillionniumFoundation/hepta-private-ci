"""Recompute aggregate identities from the published summaries only."""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise ValueError(message)


def close(a,b):
    check(math.isclose(a,b,abs_tol=1.e-9,rel_tol=1.e-10),"numerical identity")


def check_budget(info):
    totals = dict(fits=0,action_draws=0,word_draws=0,steps=0)
    for name,item in info.items():
        for key in ("actions","tools","symbols","replies"):
            check(sum(t[key] for t in item["events_by_teacher"])==item[key],"source sums")
        check(item["steps"]==(16*item["actions"]+127)//128,"step count")
        check(item["draws"]==dict(words=1024*item["steps"],actions=128*item["steps"]),"draws")
        for hashes in item["weights"].values():
            check(len(set(hashes))==len(hashes)==3,"seed locks")
        fits = 3*len(item["weights"])
        totals["fits"] += fits
        totals["action_draws"] += fits*item["draws"]["actions"]
        totals["word_draws"] += fits*item["draws"]["words"]
        totals["steps"] += fits*item["steps"]
    for key in ("steps","tools","actions","replies"):
        check(len({info[k][key] for k in ("gpt","claude","equal")})==1,"unequal matched exposure")
    for source in info["equal"]["events_by_teacher"]:
        check(2*source["actions"]==info["equal"]["actions"] and
              2*source["replies"]==info["equal"]["replies"],"mixed count")
    return totals


def audit(result):
    panel,metrics = result["panel"],result["metrics"]
    tests,passed = result["tests"],result["passed"]
    check(len(tests)==15 and set(passed)=={"basic","source","matched"},"comparisons")
    for row in tests:
        sign = -1 if row["metric"]=="language" else 1
        a,b = [metrics[row[k]][row["metric"]] for k in ("student","baseline")]
        close(sign*(a-b),row["difference"])
        check(row["wins"]+row["ties"]+row["losses"]==panel["tasks"],"paired tasks")
        check(row["passed"]==(row["interval"][0]>0),"lower bound")
    for family,ok in passed.items():
        check(sum(row["family"]==family for row in tests)==(7 if family=="basic" else 4),
              "family size")
        check(ok==all(row["passed"] for row in tests if row["family"]==family),"verdict")
    groups = ("absent","rare","frequent")
    for item in metrics.values():
        if "language" in item:
            check(sum(item[k]["blocks"] for k in groups)==panel["blocks"],"block partition")
            check(sum(item[k]["symbols"] for k in groups)==panel["symbols"],"symbol partition")
            check(item["opening"]["blocks"]==item["terminal"]["blocks"]==panel["replies"],
                  "one opening and terminal per reply")
            close(sum(item[k]["bits_per_block"]*item[k]["blocks"] for k in groups)/panel["symbols"],
                  item["micro"])
        if "accuracy" in item:
            check(0<=item["tool"]<=panel["tools"] and 0<=item["first"]<=panel["first"],
                  "decision counts")
        if "seeds" in item:
            for key in ("accuracy","language","opening_hits","first_with_opening"):
                close(sum(seed[key] for seed in item["seeds"])/3,item[key])
            check(item["first_with_opening"]<=item["first"],"joint first")
    base = metrics["kn90_half"]
    split = {}
    for name in ("joint","pooled","sham","blind"):
        item = metrics[name]
        # Absent training blocks can only take the escape route. Jensen's lower bound
        # remains valid on the average over all seeds and blocks.
        gap = item["absent"]["bits_per_block"]-base["absent"]["bits_per_block"]
        lower = -math.log2(item["absent"]["gate"])
        check(gap >= lower-1.e-9,"unknown block escaped too cheaply")
        gains = {k:(base[k]["bits_per_block"]-item[k]["bits_per_block"])*item[k]["blocks"]
                 for k in groups}
        close(sum(gains.values())/panel["symbols"],base["micro"]-item["micro"])
        split[name] = dict(gain_bits=gains,loss_on_absent=gap,jensen_floor=lower)
    return split


def report():
    lock = json.loads((HERE/"lock.json").read_text())
    result = json.loads((HERE/"results.json").read_text())
    return {d:dict(resources=check_budget(lock[d]),breakdown=audit(result[d]))
            for d in ("airline","retail")}


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2,allow_nan=False))
