"""Check pooled transcript decisions and distinguish the registered method from controls."""
from fractions import Fraction
import json
from intent_fit import PLAN,VIEWS,DOMAINS,MISSING
from intent_score import LOCK,RULES
from room_data import check,digest,encode
from site_data import read,HERE


def decide(v,metrics):
    return dict((name, bool(v["complete"]>y[0] and v["false"]<=y[1] and v["macro"]>=y[2]))
                for name,y in metrics.items())


def run():
    records=read(HERE/"intent_scores.json")
    lock=read(HERE/"intent_lock.json")
    check(digest(encode(lock))==LOCK==records["lock"] and records["plan"]==lock["plan"]==PLAN and
          lock["fit"]==digest((HERE/"intent_fit.py").read_bytes()),"published fit")
    check(records["native"]["rejected"]==lock["calls"]["rejected"]==0,"valid programs")
    mismatch=read(HERE/"intent_mismatch.json")
    check(sum(sum(v.values()) for v in read(HERE/"intent_oracle.json")["rows"].values())==384,"sample")
    train=test=0
    summary={}
    for domain in DOMAINS:
        prev=read(HERE/"batch_parent.json")["domains"][domain]["paired"]
        base=read(HERE/"batch_scores.json")["domains"][domain]
        prior=(prev["parallel"],prev["false"],prev["macro"])
        rows=records["domains"][domain]
        check(rows["held"]==base["archive"],"unchanged held tasks")
        t=lock["domains"][domain]
        n=sum(r["steps"] for r in t["training"]["sources"].values())
        m=base["pooled"]["single"]
        thresholds={}
        for view in VIEWS:
            cfg=t["views"][view]
            check(cfg["counts"]["comparisons"]==n*n and
                  rows["views"][view]["comparisons"]==m["steps"]*n and min(cfg["cut"],cfg["reuse"])>=0,
                  "task exclusions")
            train+=n*n
            test+=m["steps"]*n
            table=rows["views"][view]["arms"]
            check(set(table)==set(RULES),"alternatives")
            ceilings=rows["views"][view]["diagnostics"]
            for a,r in table.items():
                check(all(r[k]==m[k] for k in ("tasks","steps","calls","parallel","first","later","outside"))
                      and r["macro"]==float(Fraction(*r["macro_fraction"])),"denominators")
                check(r["complete"]==r["first_hit"]+r["later_hit"]<=r["detected"]<=r["parallel"] and
                      r["declared"]==r["detected"]+r["false"] and
                      r["call_exact"]<=r["calls"] and 0<=r["correct"]<=r["steps"],"counts")
                if r["false"]==0:
                    check(r["first_hit"]<=ceilings["first"] and r["later_hit"]<=ceilings["later"],"cell cap")
                    if a!="one":
                        check(r["complete"]<=ceilings["threshold_first"]+ceilings["threshold_later"],
                              "threshold cap")
            if cfg["reuse"]==0:
                check(table["zero"]==table["reuse"],"same numerical control")
            v=table["strict"]
            thresholds[view]=(v["complete"],v["false"],v["macro"])
        local=mismatch[domain]
        l=rows["views"]["L"]["arms"]["strict"]
        check(local["exact"]==l["complete"] and local["declared"]==l["declared"]==local["detected"]
              and local["length_alone"]+local["exact"]==l["declared"],"error allocation")
        summary[domain]={view:decide(rows["views"][view]["arms"]["strict"],dict(original=prior,**thresholds))
                         for view in VIEWS}
    wins={view:all(s[view]["original"] for s in summary.values()) for view in VIEWS}
    return dict(domains=summary,passed=wins["H"],controls=wins,
                training_comparisons=train,held_comparisons=test,
                pair_calls=records["native"]["calls"]+lock["calls"]["calls"])


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
