"""Recalculate main evaluation criteria, paired policy gaps and public timing ledgers."""
from pathlib import Path
from statistics import median
import json
import sys
from scan_steps import check,material


def review(data):
    def item(s):
        names = [k for k in data if k.endswith("/"+s+".json")]
        check(len(names)==1)
        return data[names[0]]
    r = item("INDEPENDENT_FOSD_AUDIT.public")
    records = item("RESULT.public")
    sample = item("PAIRED_STATISTICS")
    check(not sample["current_population_qualification"] and not r["production_eligible"])
    check(sample["counts"]=={"iid":512,"ood":512,"pooled":512})
    count = sum(r[k] for k in ["plain_five_arm_Actor_calls","FOSD_parent_and_candidate_Actor_calls",
                               "FOSD_reference_Actor_calls","clock_reference_Actor_calls"])
    check(count==r["full_original_Actor_calls_including_auxiliary_and_reference"])
    check(records["complete_conditional_PMFs"]==r["complete_joint_and_marginal_PMF_checks"]==512*2*2*7)
    check(len(r["differences"])==r["finite_sample_joint_gate_rows"] and r["finite_sample_joint_passes"]==0)
    check(sum(z["empirical_joint_pass"] for z in r["differences"])==r["empirical_joint_passes"])
    gaps = {}
    for row in r["differences"]:
        a = row["candidate_minus_parent"]
        for i in (0,1):
            check(abs(a["mean"][i]-.25*a["risk"][i]-.01*a["calls"][i]-a["J"][i])<1e-12)
        if row["cohort"]=="pooled" and row["parent"]=="e6":
            gaps[row["candidate"]+"/"+row["law"]] = a["J"][0]
    native = item("desk_link_native")["reports"]
    work = [sum(v[k] for v in native.values()) for k in ("count","reverse","triangles")]
    fixed = item("settle_timing_result")["fixed"]
    response = {}
    for name,row in fixed.items():
        samples = []
        for entry in item("settle_time_first")+item("settle_time_reverse"):
            if entry["variant"]==name:
                check(entry["actor"]["stamps"]==entry["judge"]["stamps"])
                samples += entry["actor"]["elapsed_ns"]
        stats = [len(samples),min(samples),max(samples),median(samples),sum(samples),sum(t<=4000000000 for t in samples)]
        check(stats==[row[k] for k in ("complete","min_ns","max_ns","median_ns","work_ns","on_time")])
        response[name] = stats[-1]
    x = item("circuit_e")
    g = {k:v["measure"]["pooled"]["new"][1] for k,v in x["table"].items() if k.startswith("g")}
    selected = "g"+"".join(map(str,x["selected"]))
    fixed_name = "g"+"".join(map(str,x["fixed"]))
    check(len(g)==9 and g[selected]-g[fixed_name]==x["gain"][1])
    effects = item("circuit_effect")
    scores = {}
    for name,row in effects.items():
        hits = row["stats"]["pooled"]["new"][1]
        paired = row["new"]
        check(hits+paired["wins"]-paired["losses"]==effects["e_center_15_7_ridge"]["stats"]["pooled"]["new"][1])
        scores[name] = hits
    check(len(item("massive_counts"))==496)
    for name,n,dev,seen,new,unique in item("massive_counts"):
        check(0<=seen+new-unique<=2)
        if name.startswith("center_m_15_7"):
            check(scores["m_center_"+name.split("center_m_")[-1]]==new)
    calls = 0
    for enc in ("e","m"):
        traffic = item("massive_"+enc+"_traffic")
        check(sum(a[0] for a in traffic["ranks"])==114)
        check(traffic["directions"]==12 and traffic["native_calls"]==4*(12+8+8)*10)
        calls += traffic["native_calls"]
    check(item("massive_q")["panel"]==item("massive_e")["panel"])
    return dict(actor=count,empirical=r["empirical_joint_passes"],qualified=r["finite_sample_joint_passes"],
                pooled=gaps,links=work,timing=response,hia_calls=calls,selected=g[selected],
                above=sum(t>g[selected] for t in g.values()),scores=scores)


if __name__=="__main__":
    print(json.dumps(review(material(Path(sys.argv[1]),"190")),sort_keys=True,separators=(",",":")))
