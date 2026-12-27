"""Reconcile public aggregate receipts. Does not run a checkpoint or train on traces."""
from fractions import Fraction as F
from itertools import product
from math import factorial, isclose
from pathlib import Path
from statistics import median
import json
import sys
from scan_steps import check, material


def e6(m):
    d = m["comparison/DIRECT_ADAM_PUBLIC_AUDIT.json"]
    a = m["comparison/ADAM_FULL_ACTOR_PUBLIC_RECEIPT.json"]
    p = m["holdout/PAIRED_STATISTICS.json"]
    h = m["holdout/EMPIRICAL_POOLED_ENCLOSURES.json"]
    check(d["parent_checkpoint_sha256"]==a["original_checkpoint"]["sha256"])
    check(a["passed"] and a["inputs_unchanged"] and not a["TEST_reads"] and not a["production_eligible"])
    check(a["counts"]["complete_Actor_calls"]==2772 and a["changed_count"]==2)
    costs = {}
    candidates = []
    for label in ("direct","adam"):
        r = d["methods"][label]
        check(r["candidate_checkpoint"]==p["binding"]["candidate_bindings"][label])
        rows = r["cases"]
        check([t["tick"] for t in rows]==list(range(6)))
        valid = [t for t in rows if t["candidate_valid_in_saved_anchor"]]
        choice = max(valid,key=lambda z:(z["component_gains"]["J_lower"],-z["stored_delta_L2"],-z["tick"]))
        check(choice["tick"]==r["selected_tick"]==4 and choice["changed_rows"]==2)
        candidates.append(choice["component_gains"])
        costs[label] = [r["internal_CPU_seconds"],r["internal_wall_seconds"],choice["stored_delta_L2"]]
        work = d["derived_counts"]
        if label=="adam":
            check(r["candidate_checkpoint"]==a["candidate_checkpoint"])
            check(sum(t["optimizer_update_gradient_evaluations"] for t in rows)==work["adam_updates"]==6144)
            for k in ("QP_calls","QP_iterations","full_constraint_checks"):
                check(sum(t["projection"][k] for t in rows)==work["adam_"+k])
        else:
            check(work["direct_solver_CPU_seconds"] is None and work["direct_Python_process_CPU_seconds"] is None)
            check(isclose(sum(t["LP_solver_wall_seconds"] for t in rows),work["direct_LP_solver_wall_sum"]))
    check(candidates[0]==candidates[1] and candidates[0]["J_lower"]==a["difference_display"]["J"])
    check(d["selected_changed_physical_rows_exactly_equal"] and d["selected_saved_anchor_component_gains_exactly_equal"])
    check(not p["production_adoption"] and not h["production_eligible"] and p["pairs"]==h["pairs"]==128)
    check(p["input_records"]==256 and not p["current_population_qualification"])
    actors = ("e6","direct","adam")
    cols = ("J","mean","risk","calls")
    rows = {}
    for r in h["rows"]:
        key = r["cohort"],r["law"],r["label"]
        check(key not in rows and not r["population_confidence_interval"] and r["worlds"]==(256 if key[0]=="pooled" else 128))
        vals = {k:list(map(F,r[k])) for k in cols}
        check(all(lo<=hi for lo,hi in vals.values()))
        for i in (0,1):
            check(vals["J"][i]==vals["mean"][i]-vals["risk"][1-i]/4-vals["calls"][1-i]/100)
        rows[key] = vals
    check(set(rows)==set(product(("iid","ood","pooled"),("learned","independent"),actors)))
    def key4(t):
        return t["cohort"],t["law"],t["candidate"],t["parent"]
    bounds = {key4(t):t for t in p["summaries"]}
    check(len(bounds)==len(p["summaries"])==len(h["differences"])==18)
    passes = []
    pooled = {}
    for r in h["differences"]:
        u,w,c,b = key4(r)
        z = bounds.pop((u,w,c,b))
        check([w,c,b] in p["binding"]["groups"] and z["independent_observations"]==128)
        check(F(z["lower_bounds"]["J"])<0 and not z["finite_sample_inequalities_pass"])
        positive = True
        observed = []
        for k in cols:
            x,y = rows[u,w,c][k], rows[u,w,b][k]
            if k in ("calls","risk"):
                x,y = y,x
            interval = [x[i]-y[1-i] for i in (0,1)]
            check(interval==list(map(F,r["improvement_intervals"][k])))
            check(list(map(float,interval))==r["display"][k])
            positive &= interval[0]>0
            observed.append(float(interval[0]))
        check(positive==r["empirical_joint_pass"])
        if positive:
            passes.append(list(key4(r)))
        if u=="pooled":
            pooled["/".join((w,c,b))] = observed
    budget = m["clock_scope/TWO_STUDY_ERROR_BUDGET.json"]
    total = F(0)
    for study in budget["studies"]:
        x = study["frozen_log_factor"]
        v = sum(F(x**j,factorial(j)) for j in range(study["positive_exponential_partial_sum_terms"]))
        allowance = F(study["familywise_failure_allowance"])
        check(v==F(study["exact_partial_sum"])>F(study["exact_required_threshold"])==2*study["family_size"]/allowance)
        total += allowance
    check(total==F(budget["combined_failure_upper_bound"])==F(1,20))
    return dict(cpu_wall_norm=costs,train_J=candidates[0]["J_lower"],paired=128,
                pooled_improvement_J_mean_risk_calls=pooled,empirical=passes,certified=0)


def editing(m):
    base = m["qwen_full/report.json"]
    q = m["qwen_full/report-extra.json"]
    check(q["config"]==base["config"] and q["config"]["meta"]["unique_parameters"]==852985920)
    check(len(set(j["forward"] for j in q["jobs"].values()))==1)
    for name in ("jobs","comparisons","generation"):
        check(all(q[name][k]==v for k,v in base[name].items()))
    records = {}
    for mode in ("off","on"):
        for model in ("base","both","lower","upper"):
            key = model+"_"+mode
            val = q["generation"][key]
            check(val["n"]==40)
            for budget in ("16","64","128"):
                fields = val["results"][budget]
                full = fields["all"]
                check(all(sum(row[k] for group,row in fields.items() if group!="all")==v for k,v in full.items()))
                if model!="base":
                    z = q["comparisons"][f"{mode}_{budget}_base_to_{model}"]
                    check(sum(z.values())==40 and z["both"]+z["gain"]==full["correct"])
                    check(z["both"]+z["loss"]==q["generation"]["base_"+mode]["results"][budget]["all"]["correct"])
                    check(z["gain"]==0 and z["loss"]==int(mode=="off"))
            records[key] = [full[k] for k in ("correct","format","stop","tokens")]
    w = m["official_solver/wsp4vla_solver_result.json"]
    check(not w["optimizer_updates"] and w["fit_call_count"]==len(w["fit_calls"])==20)
    c = w["conflicting_representation"]
    check(c["edited_clean_correct"]==sum(c["clean_decisions_after"][i]==c["clean_decisions_before"][i] for i in range(4))==0)
    check(c["lost"]==c["recovered"]==c["examples"]==4)
    check(isclose(float(F(c["exact_child_first_row"])),c["child_weight"][0][0]))
    return dict(generation=records,contradiction=[c["recovered"],c["lost"]])


def matched(m):
    a = m["action_transfer/matched_eval.json"]
    t = m["action_transfer/matched_ns.json"]["final"]["trials"]
    lock = m["action_transfer/matched_lock.json"]
    check(lock["final"]["bytes"]==lock["final"]["rows"]*769*8)
    check(len(t)==4 and all(len(v)==7 and set(dict(v))==set(a["rows"]) for v in t))
    scores = {}
    for k,item in a["rows"].items():
        z = item["selected"]
        check(float.fromhex(lock["calibration"][k]["limit"])==z["threshold"])
        d = z["free"]
        check(d["correct"]==sum(d["by_class"])==3971-d["false_call"]+d["hits"])
        check(z["old_gates"]==[d["complete"]>=200,d["hits"]>=1389,d["false_call"]<=426])
        check(item["base"]["threshold"]==0)
        scores[k] = [d[y] for y in ("complete","hits","false_call","correct")]
        scores[k].extend([median(dict(run)[k] for run in t[1:]),all(z["old_gates"])])
    return scores


def collective(m):
    r = m["cell_routing_20261226/collect_report.json"]
    check(r["wire"]==8*(40+6*(528+128)*4+32))
    result = {}
    for case,rows in r["changes"].items():
        stages = [r["results"][str(i)][case] for i in range(3)]
        for stage in stages:
            check(stage["counts"]==list(map(sum,zip(*stage["ranks"],strict=True))))
            check(stage["counts"][0]==512 and stage["counts"][6]==2880)
        for (i,j),z in zip(((0,1),(1,2),(0,2)),rows,strict=True):
            a,b = stages[i],stages[j]
            inc = [y[4]-x[4] for x,y in zip(a["ranks"],b["ranks"],strict=True)]
            check(inc==z["per_rank"] and sum(inc)==z["delta"])
            check(z["net"]==100*sum(inc)-b["counts"][5]+a["counts"][5])
            check(z["positive"]==(min(inc)>=0 and z["net"]>0))
        result[case] = [[v["counts"][1] for v in stages],inc,z["net"]]
    return result


def chain(m):
    a = m["v10b_route_capacity/readback.json"]
    b = m["v10b_causal_file_routing/readback.json"]
    check(not a["blind"] and not b["blind"] and not b["activation"])
    def average(rows):
        check(all(0<=n<=r[0] and r[0]>0 for r in rows for n in r))
        z = [sum(F(r[k],r[0]) for r in rows)/len(rows) for k in range(1,len(rows[0]))]
        return z
    def pair(rows,i,j):
        gain = [r[j]-r[i] for r in rows]
        return [sum(z>0 for z in gain),sum(z<0 for z in gain),sum(gain)]
    first,second = [],[]
    for left,right in zip(a["outer"],b["folds"],strict=True):
        group = left["panels"]["evaluation"]
        x,y = group["outcomes"],right["files"]
        check([r[:3] for r in x]==[r[:3] for r in y] and [r[4] for r in x]==[r[4] for r in y])
        check(list(map(lambda z:F(*z),right["accuracy"]))==average(y))
        check([pair(y,4,i) for i in range(4,13)]==right["comparisons"])
        check(F(*group["wide"])>F(*group["narrow"]))
        first.extend(x)
        second.extend(y)
    check(len(first)==150 and sum(r[0] for r in first)==1005)
    agg = a["pooled_outer"]
    p,q = average(first),average(second)
    check(p==[F(*z) for z in agg["union"]] and q==[F(*z) for z in b["held"]["accuracy"]])
    check(F(*agg["paired_gain"])==p[5]-p[3])
    check(pair(first,4,6)==[agg[k] for k in ("wins","losses","raw_change")])
    changes = [pair(second,4,i) for i in range(4,13)]
    check(changes==b["held"]["comparisons"])
    for i,v in enumerate(b["held"]["edits"]):
        check(v==list(map(sum,zip(*(g["edits"][i] for g in b["folds"]),strict=True))))
        check(v[0]-v[1]==changes[i][2])
    history = m["trajectory-useful-learning/cohort_release.json"]
    check(len(history)==13 and all(len(g)==8 and all(not r["authorized"] for r in g) for g in history.values()))
    check(all(r["isolated"]==[] and r["ambiguous"] for r in history["single"]))
    check(all(sorted(r["known"]+r["isolated"])==list(range(8)) and len(r["isolated"])==7
              for r in history["1_final0_extra0"]))
    return dict(wide=pair(first,4,6),file_delta=[str(z) for z in (p[5]-p[3],q[4]-q[3],q[5]-q[3])],
                router=changes[1],teacher=changes[2],isolated=7,
                changed=list(map(sum,zip(*(g["changed_slots"] for g in b["folds"]),strict=True))))


def recalc(m):
    return dict(e6=e6(m),editing=editing(m),matched=matched(m),collective=collective(m),chain=chain(m))


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"155")),sort_keys=True,separators=(",",":")))
