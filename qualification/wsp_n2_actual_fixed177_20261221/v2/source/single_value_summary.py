"""Exact summaries of the single new policy against fixed saved endpoints."""
from fractions import Fraction as F
from value_io import need
from support_contract import LAWS,ARMS

def differences(new,old,root,cost):
    need(len(new)==len(old)>0 and 0<=root<len(new),"complete paired extent")
    ds=[a-b for a,b in zip(new,old)]
    cost["paired_exact_value_difference_rows"]+=len(ds)
    summary={"states":len(ds),"positive":sum(x>0 for x in ds),"zero":sum(x==0 for x in ds),
             "negative":sum(x<0 for x in ds),"minimum_exact":str(min(ds)),
             "maximum_exact":str(max(ds)),"root_delta_exact":str(ds[root]),
             "negative_state_indices":[i for i,x in enumerate(ds) if x<0]}
    return summary,[str(x) for x in ds]

def aggregate(records,case_summaries):
    need(len(records)==len(case_summaries)==177,"all fixed cases, no missing-as-zero")
    groups={}
    for rec,row in zip(records,case_summaries):
        need(rec["case_id"]==row["case_id"],"same fixed report ordering")
        key=rec["source_group"]+"/"+rec["stratum"]
        groups.setdefault(key,[]).append(row)
    result={}
    for key,rows in groups.items():
        out={}
        for law in LAWS:
            out[law]={}
            for arm in ARMS:
                rs=[r["paired"][law][arm] for r in rows]
                ds=[F(r["root_delta_exact"]) for r in rs]
                avg=sum(ds,F(0))/len(ds)
                out[law][arm]={"worlds":len(rs),"states":sum(r["states"] for r in rs),
                    "positive_states":sum(r["positive"] for r in rs),"zero_states":sum(r["zero"] for r in rs),
                    "negative_states":sum(r["negative"] for r in rs),"positive_roots":sum(x>0 for x in ds),
                    "zero_roots":sum(x==0 for x in ds),"negative_roots":sum(x<0 for x in ds),
                    "root_mean_delta_exact":str(avg),"root_mean_delta_display":float(avg),
                    "root_min_delta_exact":str(min(ds)),"root_max_delta_exact":str(max(ds)),
                    "negative_root_cases":[r["case_id"] for r,d in zip(rows,ds) if d<0]}
        result[key]=out
    retention={}
    for arm in ARMS:
        retention[arm]={"all177_states_nondecreasing":all(r["paired"][l][arm]["negative"]==0 for r in case_summaries for l in LAWS),
                        "all177_roots_nondecreasing":all(F(r["paired"][l][arm]["root_delta_exact"])>=0 for r in case_summaries for l in LAWS)}
    return {"stratified_exact_comparisons":result,"full177_retention_vs_each_saved_endpoint":retention,
            "pooled_cross_cohort_mean_omitted":True,"new_holdout_claimed":False,
            "candidate_selected_from_report":False,"prior_results_reclassified":False,
            "new_deployment_admission":False}

