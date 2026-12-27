"""Reconstruct HIA training, block refits and paid decision totals without test labels."""
from itertools import product
import json
from pathlib import Path
import sys

from room_data import HERE, PRICES, Q, SIZES, TEST, check, digest, encode
from room_fit import X,Z,fit
from room_forecast import ARMS,load_policy
from room_gpu import run
from room_vote import PRICE, frozen_model, identity


def read(name):
    return json.loads((HERE/("room_"+name+".json")).read_bytes())


def retrain(libs):
    _,t = load_policy()
    counts = read("blocks")
    table = {k:1 for k in product(X,Z,Z,X,Z,Z)}
    keys = list(table)
    for block in counts:
        for k,n in block:
            table[keys[k]] += 256*n
    check(digest(encode(sorted(table.items())))==t["population"],"training count reconstruction")
    fresh = fit(table,libs)
    check(all(t[k]==v for k,v in fresh.items()),"native replay")
    cpu = read("cpu")
    check(identity(run(counts,False))==identity(cpu),"CPU resampling")
    frozen_model()
    return cpu["output"]


def check_score(s,n,p,rec):
    check(0<=s["first"]<=(n+1)//2 and 0<=s["second"]<=n//2 and
          s["first"]+s["second"]==rec["reads"]<=(n+1)//2,"reads")
    check(0<=s["correct"]<=n and s["accuracy"]==s["correct"]/n,"accuracy")
    check(s["brier_q44"]+rec["reads"]*p*Q==s["cost_q44"] and
          s["brier"]==s["brier_q44"]/(n*Q*Q) and s["paid"]==s["cost_q44"]/(n*Q*Q),
          "integer billing")
    return s["cost_q44"]


def attribution(panel,name):
    doc = read("diagnostic")[name]
    totals = doc["total"]
    groups = list(doc["first_state"].values())
    n = SIZES[name]
    check(len(groups)==8 and totals["minutes"]==n and totals["positive"]==panel["positive"],
          "panel membership")
    for k in ("pairs","minutes","positive","skip","late","saved","quality","paid","reuse",
              "singleton","switch"):
        check(totals[k]==sum(r[k] for r in groups),"group sum")
    for r in [totals,*groups]:
        check(r["saved"]==r["skip"]-r["late"] and r["paid"]==r["quality"]-Q*PRICE*r["saved"]
              and r["contribution"]==r["paid"]/(n*Q*Q),"state accounting")
        ref = r["quality"]/(r["saved"]*Q*Q) if r["saved"] else None
        check(r["break_even_frozen"]==ref,"price at fixed actions")
    s = panel["prices"][str(PRICE)]["scores"]
    check(s["two"]["cost_q44"]-s["first"]["cost_q44"]==totals["paid"] and
          s["forget"]["cost_q44"]-s["two"]["cost_q44"]==totals["reuse"] and
          s["two"]["transitions_in_pairs"]==totals["switch"],"control deltas")


def results():
    out = read("score")
    freezes = read("frozen")
    second = read("vote_frozen")
    first = out["primary"]
    check(first["forecasts"]==digest((HERE/"room_frozen.json").read_bytes()) and
          out["vote_forecasts"]==digest((HERE/"room_vote_frozen.json").read_bytes()),"index pins")
    check(first["policy"]==freezes["policy"]==second["policy"]==load_policy()[0],"policy")
    check(second["ensemble"]==frozen_model()[0],"ensemble")
    for k,pin in second["files"].items():
        check(pin==digest((HERE/k).read_bytes()),"ensemble sources")
    wins = []
    for name in TEST:
        n = SIZES[name]
        panel = first["panels"][name]
        attribution(panel,name)
        rec = freezes["files"][name]["records"]
        check(len(rec)==18 and n==panel["rows"],"complete")
        for p in PRICES:
            case = panel["prices"][str(p)]
            scores = case["scores"]
            costs = {a:check_score(scores[a],n,p,rec[f"{name}-{p}-{a}.json"]) for a in ARMS}
            controls = ("never","first","second","myopic")
            order = min(controls,key=costs.get)
            narrower = min(controls[:3],key=costs.get)
            check(case["beats_all"]==(costs["two"]<costs[order]) and
                  case["best_static"]==narrower,"primary decision")
            check(all(scores["two"][k]==scores["forget"][k] for k in ("first","second")),
                  "memory ablation")
            if p==PRICE:
                wins.append(case["beats_all"])
                more = out["vote"][name]
                comp = check_score(more["scores"],n,p,second["entries"][name])
                check(more["best_control"]==order and more["beats_control"]==(comp<costs[order]) and
                      more["beats_primary"]==(comp<costs["two"]),"supplement")
    check(first["primary_passed"]==all(wins),"joint pass")


if __name__=="__main__":
    print(retrain(sys.argv[1]),flush=True)
    if len(sys.argv)>2:
        check(identity(read("cpu"))==identity(read("t4")),"T4")
        results()
        print("ok original training, vote, native and GPU parity, and paid arithmetic")
