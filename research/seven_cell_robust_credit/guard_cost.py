"""Recheck posted seven-arm intervals and price verification inside returns and tail risk."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from dec26_audit import HERE,digest,inspect,require,tree
from grow_clock import NEW as OLD
from hour_tip import AREA,parent_of,read

NEW = "731ae66ebe30e5b4591a149c1204d91d143eb571"
GUARDS = ("fosd_direct","fosd_adam")
REGIONS = ("iid","ood","pooled")
LAWS = ("learned","independent")
FIELDS = ("mean","risk","calls","J")


def price(mean,risk,calls,j):
    # Lower bounds. Equality can be used for non-strict component constraints.
    require(min(mean,risk,calls)>=0 and j>0)
    fixed = min(mean,risk,4*j/5)
    average = min(mean,risk/20,j/6)
    return dict(fixed=fixed,average=average)


def exact(tab,audit,source,cost):
    require(not tab["production_eligible"] and not audit["production_eligible"])
    require(tab["pairs"]==audit["fresh_pairs"]==source["pairs"]==512)
    require(audit["fresh_worlds"]==source["worlds"]==1024 and audit["finite_sample_joint_passes"]==0)
    require(source["candidate_frozen_unix_ns"]<source["holdout_started_unix_ns"])
    require(audit["complete_joint_and_marginal_PMF_checks"]==source["complete_conditional_PMFs"]==14336)
    require(not audit["auxiliary_compute_in_original_J"] and not source["auxiliary_compute_priced_in_original_J"])
    require(audit["whole_child_process_cost"]==cost and cost["child_exit_code"]==0)
    require(audit["plain_five_arm_Actor_calls"]+audit["FOSD_parent_and_candidate_Actor_calls"]+
            audit["FOSD_reference_Actor_calls"]+audit["clock_reference_Actor_calls"]==
            audit["full_original_Actor_calls_including_auxiliary_and_reference"]==63400)
    data = {(r["cohort"],r["law"],r["label"]):r for r in tab["rows"]}
    require(len(data)==len(tab["rows"])==42)
    for (cohort,law,method),r in data.items():
        require(cohort in REGIONS and law in LAWS and method in source["policies"])
        require(not r["population_confidence_interval"] and r["worlds"]==(1024 if cohort=="pooled" else 512))
        m,v,n,j = [list(map(F,r[k])) for k in FIELDS]
        require(all(a<=b for a,b in (m,v,n,j)) and m[0]-v[1]/4-n[1]/100<=j[0]<=j[1]<=m[1]-v[0]/4-n[0]/100)
    differences = {}
    for row in tab["differences"]:
        cohort,law,a,b = [row[k] for k in ("cohort","law","candidate","parent")]
        diff = {}
        for k in FIELDS:
            x,y = [list(map(F,data[cohort,law,h][k])) for h in (a,b)]
            if k in ("risk","calls"):
                x,y = y,x
            interval = [x[0]-y[1],x[1]-y[0]]
            require(interval==list(map(F,row["improvement_intervals"][k])))
            diff[k] = interval
        keep = all(diff[k][0]>=0 for k in FIELDS) and diff["J"][0]>0
        require(keep==row["empirical_joint_pass"])
        differences[cohort,law,a,b] = (keep,diff)
    require(len(differences)==len(tab["differences"])==audit["difference_rows"]==42)
    passed = sum(pair[0] for pair in differences.values())
    require(passed==audit["empirical_joint_passes"]==26)
    priced = {}
    for a in GUARDS:
        rows = []
        for cohort in REGIONS:
            for law in LAWS:
                ok,diff = differences[cohort,law,a,"e6"]
                require(ok)
                row = {k:diff[k][0] for k in FIELDS}
                rows.append(dict(cohort=cohort,law=law,**row,**price(*row.values())))
        limits = {}
        for label in ("fixed","average"):
            r = min(rows,key=lambda t:t[label])
            limits[label] = dict(value=str(r[label]),display=float(r[label]),cohort=r["cohort"],law=r["law"])
        priced[a] = dict(worst=limits,rows=[{k:float(v) if isinstance(v,F) else v for k,v in r.items()}
                                           for r in rows])
    return dict(axes=len(differences)*len(FIELDS),passed=passed,prices=priced)


def transfer(law):
    cases = {(r["cohort"],r["law"],r["candidate"]):r for r in law["rows"]}
    require(len(cases)==len(law["rows"])==12 and law["root_distribution_comparisons"]==4096)
    outcomes = []
    violation = None
    for label in GUARDS:
        for model in LAWS:
            rows = [cases[c,model,label] for c in REGIONS]
            for k in ("worlds","FOSD_pass","FOSD_fail","mean_positive","J_positive","per_world_joint_pass"):
                a,b,c = [r["counts"].get(k,0) for r in rows]
                require(a+b==c)
            counts = rows[-1]["counts"]
            require(counts["worlds"]==1024 and counts["FOSD_pass"]+counts.get("FOSD_fail",0)==1024)
            require(counts["mean_positive"]==counts["J_positive"]==counts["per_world_joint_pass"])
            outcomes.append([label,model,counts["FOSD_pass"],counts["J_positive"]])
            if counts["FOSD_pass"]<1024:
                bad = rows[-1]["first_FOSD_violation"]
                require(violation is None and bad==rows[1]["first_FOSD_violation"] and
                        counts["FOSD_pass"]==1023 and (model,label)==("independent","fosd_direct"))
                gap = F(bad["parent_CDF"])-F(bad["guarded_CDF"])
                require(gap==F(bad["parent_minus_guarded_CDF"])<0<F(bad["mean_gain"]))
                violation = dict(index=bad["index"],cohort=bad["split"],threshold=bad["cdf_threshold"],
                                 gap=str(gap),display=float(gap),mean_gain=float(F(bad["mean_gain"])))
    require(violation is not None)
    return dict(counts=outcomes,violation=violation)


def planning(study,result):
    require(study["passed"] and study["exact_global_optimality"] and not study["deployment_eligible"])
    require(not study["external_population_validity"] and not study["neural_realizability_proven"])
    require(study["exact_feasible_policies_recovered"]+study["exact_infeasible_thresholds"]==
            study["thresholds"]==237 and not study["unknown_infeasibility_thresholds"])
    def values(label):
        row = study[label]
        m,v,n,j = [F(row[k]) for k in ("mean","CVaR95_loss","calls","J")]
        require(j==m-v/4-n/100)
        return m,v,n,j
    x,y = values("parent"),values("selected")
    require(y[-1]==F(study["exact_global_upper"]) and F(study["exact_global_gap"])==0)
    diff = [y[0]-x[0],x[1]-y[1],x[2]-y[2],y[3]-x[3]]
    require(min(diff)>0 and diff==[F(study["improvements"][k]) for k in
            ("mean_improvement","CVaR_reduction","task_calls_saved","J_improvement")])
    counts = result["counts"]
    require(result["passed"] and counts["complete_Actor_calls"]==2772 and counts["complete_world_PMFs"]==256)
    n = counts["worlds_completed"]
    require(n==128 and counts["physical_states_parsed"]==57635)
    actual = result["difference"]
    require(actual["risk"]==0)
    # The TRAIN aggregate was posted as floating-point data, not exact fractions.
    err = [abs(F(str(actual[k]))-v/n) for k,v in
           (("mean",diff[0]),("calls",-diff[2]),("J",diff[0]+diff[2]/100))]
    require(max(err)<F(1,10**16))
    return dict(gain=[float(v) for v in diff],worlds=n,train=actual,
                max_display_error=float(max(err)),unpooled_tail_term=float(diff[1]/(4*n)))


def report(repo):
    previous = json.loads((HERE/"grow_clock.json").read_bytes())
    require(OLD==previous["main"] and parent_of(repo,NEW)==OLD)
    a,prior = tree(repo,OLD)
    b,seal = tree(repo,NEW)
    require(prior==previous["manifest"] and a.keys()<=b.keys())
    delta = {k.decode():[v[1].decode()] for k,v in b.items() if v!=a.get(k)}
    require([k for k in delta if k.encode() in a]==[AREA+"README.zh.md"] and
            all(k.startswith(AREA) for k in delta))
    stats = inspect(repo,delta)
    whole = inspect(repo,{k.decode():[v[1].decode()] for k,v in b.items()},True)
    old_readme = read(repo,a[(AREA+"README.zh.md").encode()][1])
    require(whole["path_bytes"]==previous["all_main"]["path_bytes"]+stats["path_bytes"]-len(old_readme))
    def get(name):
        key = (AREA+name+".json").encode()
        require(key.decode() in delta)
        return json.loads(read(repo,b[key][1]))
    base = "model_fosd/audit/"
    hold = base+"observed/fresh_fosd_holdout_v1/"
    book = exact(get(hold+"EMPIRICAL_POOLED_ENCLOSURES"),get(base+"INDEPENDENT_FOSD_AUDIT.public"),
                 get(hold+"RESULT.public"),get(base+"observed/FOSD_PROCESS_COST.public"))
    changes = transfer(get(base+"observed/LAW_TRANSFER_DESCRIPTIVE_REVIEW.public"))
    fixed = planning(get("finite_planning/constrained_reference_v2/RESULT.public"),
                     get("finite_planning/target46_actual/FORWARD_AND_PMF_RESULT.public"))
    return dict(source=digest(Path(__file__)),main=NEW,prior=OLD,manifest=seal,all_main=whole,
                delta=stats,rust=sum(k.endswith(b".rs") for k in b),
                hia=sum(k.endswith((b".hia",b".hepta")) for k in b),trial=book,transfer=changes,planning=fixed)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
