"""Check exported dispatch aggregates against the build pins and prior accounting."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("dispatch ledger")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def verify():
    prior = read("meter_build")
    rerun = read("dispatch_build")
    old = read("dispatch_profile")
    new = read("dispatch_equal")
    log = read("dispatch_ledger")
    trials = read("dispatch_history")
    check(rerun["change"]["profile"]==rerun["command"]["profile"]==prior["change"]["profile"])
    check(all(rerun[k]==prior[k] for k in ["source","lock","cargo","rustc","jobs","frozen"]))
    check(old["learning"]==new["learning"]==rerun["change"]["sha"]==log["binary"]==trials["anchor"])
    check(old["client"]==prior["cli"] and new["client"]==log["client"]==rerun["cli"]!=prior["cli"])
    check(rerun["cli"]==rerun["command"]["sha"] and old["tests"]==new["tests"])
    check(set(new["tests"])==set(trials["tests"]) and len(new["tests"])==2)
    for item in new["tests"].values():
        check(item["client"]==item["other"]==0 and item["learning"]==1)
        check(sum(n for k,n in item.items() if k.startswith("tool_") and not k.endswith("ENOENT"))==21)
    paid = read("meter_b_early")[2]
    ac = read("meter_ac_early")[2]
    check(paid["result"]["mode"]==ac["result"]["mode"]=="fremont2015" and log["year"]==2015)
    check(log["counts"]=={**paid["result"]["counts"],**ac["result"]["counts"]})
    check(len(paid["payments"])==log["panels"]==4)
    check(log["instrumented"] is True and log["same_host"] is True and log["post_relay_wait_ns"]>0)
    check(len(trials["ledger"])==3 and trials["ledger"][-1]["channel"]==log["channel"])
    check(len({r["channel"] for r in trials["ledger"]})==3)
    for row in trials["ledger"]:
        check(row["counts"]==log["counts"] and row["panels"]==4 and row["success"])
        check(row["slots"]==8 and min(row["ac_ns"],row["b_ns"])>0)
    stats = log["executables"]
    check(stats["client"]==stats["other"]==0 and stats["learning"]==log["expected_learning"]==24)
    check(stats["curated_ls-remote"]==8 and stats["curated_fetch"]==7)
    check(stats["curated_entries"]<=stats["tool_git"]+stats["tool_git-remote-https"])
    return dict(verified_exports=True,groups=log["panels"],client=stats["client"],
                learning=stats["learning"],post_relay_ns=log["post_relay_wait_ns"])


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
