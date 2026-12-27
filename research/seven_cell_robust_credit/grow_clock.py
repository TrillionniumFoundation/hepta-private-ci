"""Refresh the full tree, inspect the posted clock trial, and certify a pooled mean bound."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from dec26_audit import HERE,digest,inspect,require,tree
from hour_tip import AREA,PIN as OLD,parent_of,read

NEW = "0767cb0774c4ef2829f6b432d2f503ae95d9851e"


def trial(tab,audit):
    require(not tab["production_eligible"] and tab["pairs"]==512)
    require(audit["non_target_parent_identity_checks"]+audit["target_candidate_identity_checks"]==
            audit["full_prediction_identity_checks"]==15390 and not audit["prediction_word_mismatches"])
    require(audit["joint_gate_rows"]==30 and audit["pooled_worlds"]==1024 and
            audit["independent_paired_units"]==512 and audit["finite_sample_joint_passes"]==0)
    data = {(r["cohort"],r["law"],r["label"]):r for r in tab["rows"]}
    require(len(data)==len(tab["rows"])==30)
    gains = []
    for outcome in tab["differences"]:
        cohort,law,a,b = [outcome[t] for t in ("cohort","law","candidate","parent")]
        delta = {}
        for name in ("mean","risk","calls","J"):
            first,second = [list(map(F,data[cohort,law,r][name])) for r in (a,b)]
            if name in ("calls","risk"):
                first,second = second,first
            pair = [first[0]-second[1],first[1]-second[0]]
            require(pair==list(map(F,outcome["improvement_intervals"][name])))
            delta[name] = pair
        ok = min(v[0] for v in delta.values())>=0 and delta["J"][0]>0
        require(ok==outcome["empirical_joint_pass"])
        j = [delta["mean"][i]+delta["risk"][i]/4+delta["calls"][i]/100 for i in range(2)]
        require(j[0]<=delta["J"][0]<=delta["J"][1]<=j[1])
        gains.append(dict(cohort=cohort,law=law,a=a,b=b,passed=ok,**{k:float(v[0]) for k,v in delta.items()}))
    require(len(gains)==30 and sum(r["passed"] for r in gains)==audit["empirical_joint_passes"]==4)
    certified = {}
    for law in ("learned","independent"):
        prev = F(data["pooled",law,"e6"]["mean"][0])
        losses = {}
        for name in ("direct","adam","gated_direct","gated_adam"):
            row = data["pooled",law,name]
            bound = prev-F(row["mean"][1])
            require(bound>F(8146,10**7) and not row["population_confidence_interval"])
            losses[name] = str(bound)
        certified[law] = losses
    return dict(rows=gains,pooled_bounds=certified)


def report(repo):
    previous = json.loads((HERE/"hour_tip.json").read_bytes())
    require(OLD==previous["changes"][-1]["commit"] and parent_of(repo,NEW)==OLD)
    a,prior = tree(repo,OLD)
    b,seal = tree(repo,NEW)
    require(prior==previous["manifest"] and a.keys()<=b.keys())
    delta = {k.decode():[v[1].decode()] for k,v in b.items() if v!=a.get(k)}
    require([k for k in delta if k.encode() in a]==[AREA+"README.zh.md"] and
            all(k.startswith(AREA) for k in delta))
    stats = inspect(repo,delta)
    whole = inspect(repo,{k.decode():[v[1].decode()] for k,v in b.items()},True)
    old_readme = read(repo,a[(AREA+"README.zh.md").encode()][1])
    require(whole["path_bytes"]==previous["full"]["path_bytes"]+stats["path_bytes"]-len(old_readme))
    def get(name):
        key = (AREA+"clock_scope/audit/"+name+".json").encode()
        return json.loads(read(repo,b[key][1]))
    clock = trial(get("observed/EMPIRICAL_POOLED_ENCLOSURES"),get("INDEPENDENT_CLOCK_AUDIT.public"))
    return dict(source=digest(Path(__file__)),main=NEW,prior=OLD,manifest=seal,all_main=whole,
                delta=stats,rust=sum(k.endswith(b".rs") for k in b),
                hia=sum(k.endswith((b".hia",b".hepta")) for k in b),clock=clock)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
