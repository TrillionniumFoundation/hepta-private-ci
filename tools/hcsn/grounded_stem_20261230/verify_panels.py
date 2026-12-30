"""Pure-Python consistency tests of paired outcomes. No external dataset needed."""
from pathlib import Path
import json
import math
from hashlib import sha256

HERE=Path(__file__).resolve().parent


def read(key):
    return json.loads((HERE/(key+".json")).read_bytes())


def need(x,key):
    if not x:
        raise ValueError(key)


def pin(key):
    return sha256((HERE/(key+".sha256")).read_bytes()).hexdigest()


def vision(d,n,mode):
    nine=mode=="nine"
    m=d["meta"]
    need(m["n"]==n and m["freeze_sha256" if nine else "freeze"]==pin(mode+"_frozen"),"vision lock")
    need(m["act" if nine else "responses"]["disagreed_with_logical"]==0,"ACT")
    result=d["arms"]
    need(len(result)==(20 if nine else 25),"arm count")
    base=result["scan_theta.base"]
    truth=list(map(sum,base["true_by_pred_then_reject"]))
    for label,r in result.items():
        mat=r["true_by_pred_then_reject"]
        need(len(mat)==10 and all(len(v)==11 for v in mat) and
             all(type(x)==int and x>=0 for row in mat for x in row),"digit count")
        need(sum(truth)==n==r["n"] and list(map(sum,mat))==truth,"denominator")
        c=sum(row[j] for j,row in enumerate(mat))
        a=sum(row[-1] for row in mat)
        need((c,n-a-c,a,c/n)==(r["correct"],r["wrong"],r["abstained"],r["accuracy"]),label)
        if nine:
            basec=result[label.split(".")[0]+".base"]["correct"]
            need(r["gained"]-r["lost"]==c-basec,label)
        else:
            need(r["gained_vs_base"]-r["lost_vs_base"]==c-base["correct"],"paired")
            need(sum(r["delta_by_class"])==c-base["correct"],"per digit")
    y=result["scan_theta."+("patch" if nine else "full")]
    ok=(y["correct"]>base["correct"] and
        y["true_by_pred_then_reject"][9][9] >= base["true_by_pred_then_reject"][9][9]+int(nine))
    need(ok==d["primary_improved" if nine else "improved"],"gate")
    return len(result)


def proposals(d,rows):
    need(d["model_lock"]==pin("BOUND_ACTION_FROZEN") and d["device_actions"]==0,"desktop lock")
    for panel in rows:
        need(panel["present"]+panel["absent"]==panel["n"],"population")
        for k,v in panel["models"].items():
            need(v["exception"]==0 and v["correct"]==v["correct_action"]+v["correct_reject"] and
                 v["correct_action"]+v["missed_action"]+v["wrong_action"]==panel["present"] and
                 v["correct_reject"]+v["false_action"]==panel["absent"],"outcomes "+k)
        for model,peers in panel["paired"].items():
            for other,c in peers.items():
                need(sum(c["transitions"].values())==panel["n"] and
                    c["gained"]-c["lost"]==panel["models"][model]["correct"]-panel["models"][other]["correct"],
                    "paired actions")


def probability(d):
    need(d["freeze"]==pin("JOINT_FROZEN") and d["device_actions"]==0,"risk lock")
    total=0
    need(len(d["results"])==len(d["gates"])==4,"stimuli")
    for case in d["gates"]:
        runs=d["results"][case["name"]]
        need(len(runs)==4 and all(v is True for k,v in case.items() if k!="name"),"coupling tests")
        for r in runs.values():
            total+=r["draws"]
            need(r["clock_error"]<1e-12 and r["mean_error"]<1e-12,"clock")
            C=r["covariance"]
            for label,x,y in [("difference",1,-1),("average",.5,.5)]:
                h=r[label]
                v=sum(w*z*C[i][j] for i,w in enumerate((x,y)) for j,z in enumerate((x,y)))
                mu=x*r["mean"][0]+y*r["mean"][1]
                need(abs(h["mean"]-mu)<1e-13 and abs(h["variance"]-v)<1e-13 and
                     abs(h["utility"]-(mu+1-math.sqrt(1+v)))<1e-13,"risk")
            mc=r["monte_carlo"]
            need(abs(mc["mean_delta"]/math.sqrt(r["difference"]["variance"]/r["draws"])-mc["z"])<1e-10
                 and abs(mc["z"])<=5,"path moment")
            for k,a in mc["order"].items():
                need(a["count"]*int(k)==r["draws"] and 0<=a["positive"]<=a["count"]-a["zero"],"path count")
    need(total==2097152==d["total_independent_population_draws"],"simulator count")
    return total


def words(d,b):
    need(d["freeze"]==pin("ALIAS_TRANSFER_FROZEN") and d["office"]["restored"],"Calc")
    s=d["scores"]
    m=d["reference"]["edges"]
    need(s["covered_rows"]==d["reference"]["covered"] and s["positive_rows"]==b["active_nodes"],"coverage")
    need(d["office"]["checked_values"]==3*s["attempted"]*len(s["reports"]),"numeric count")
    for line in s["reports"].values():
        v=line["true_pairs"]
        need(v+line["missed_pairs"]==m and line["f1"]==2*v/(v+m+line["extra_pairs"]),"word pairs")
        need(0<=line["positive_set"]<=line["strict_set"]<=line["restricted_set"]<=s["covered_rows"]
             and line["numeric_match"]==line["strict_set"]+line["accidental_total"],"set")
    states=b["min_fp_per_tp"]
    need(b["target_pairs"]==m and b["max_f1"]==max(2*int(t)/(int(t)+v+m) for t,v in states.items()) and
         b["min_pair_edits"]==min(m-int(t)+v for t,v in states.items()),"ceiling")
    need(sum(x["exact_rows"] for x in b["by_component"])==b["positive_exact_max"],"row bound")


def verify():
    arms=0
    for source,n in (("mnist",10000),("uci",1797),("usps",2007)):
        for mode in (("morph",) if source=="usps" else ("nine","morph")):
            arms+=vision(read(mode+"_"+source+"_results"),n,mode)
    for source in ("old","glance","bilingual"):
        d=read("bound_"+source)
        proposals(d,[d["results"]] if source=="glance" else d["results"].values())
    words(read("alias_transfer_results"),read("alias_ceiling_results"))
    return dict(visual_arms=arms,paired_paths=probability(read("joint_results")))


if __name__=="__main__":
    print(verify())
