"""Exact rational comparison under the unchanged declared setup-price rule."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from tail_codec import words

PINS={
 "results/QUALIFICATION.json":(125584,"412bab7c56c5f737bedccc6f6550376cabb577e3cf58e9bd0f70dd57244f1a91"),
 "results/value_audit/VALUE_COMPARISON.json":(23508,"9039347d7dd15aae116c12fda7fb34e1b882c65c7d3bc30cfd68769500b981e1"),
 "results/COMMON_PROBLEM.json":(20650,"c707c49c38285070175ebb394057103f1c836543f1f7ef08f069403a2b81baf4")}
BEST="priority_speech_image_text_video"

def read_pinned(root,name):
    raw=(Path(root)/name).read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=PINS[name]:
        raise ValueError("prior setup input identity: "+name)
    return json.loads(raw)

def root_path(case,result):
    state=case["initial"];path=[]
    while case["nodes"][state]["layer"]<case["layers"]-1:
        node=case["nodes"][state];choice=result["states"][state]["choice"]
        if choice=="TAIL":
            path.extend([["wait",state]]*(case["layers"]-1-node["layer"]));break
        action=node["actions"][choice]
        path.append(["service",state,choice,action["next"]]);state=action["next"]
    if len(path)!=case["layers"]-1:raise ValueError("complete selected path length")
    return path

def compare_full_setup(root,case,result,old_result,receipt):
    q=read_pinned(root,"results/QUALIFICATION.json")
    values=read_pinned(root,"results/value_audit/VALUE_COMPARISON.json")
    common=read_pinned(root,"results/COMMON_PROBLEM.json");f=common["explicit_fields"]
    if (not q["passed"] or not q["execution_complete"] or q["values"]!=values
        or q["native_deployment_calls"]!=0 or q["original_A_rerun"]
        or common["original_graph_bindings"]!=case["bindings"]
        or f["profile_f64_words"]!=words(case["profile"])
        or f["setup_base_ticks"]!=10000000 or f["native_work_price_ticks"]!=1
        or f["ticks_per_cu"]!=10000000000 or f["horizon"]!=36
        or f["deterministic_quotient_variance"]!=0):
        raise ValueError("same explicit common problem and prior execution")
    summaries={x["policy"]:x for x in q["baseline_summaries"]}
    prior={x["policy"]:x for x in values["intervals"] if x["policy"]!="ndu"}
    if len(summaries)!=26 or set(prior)!=set(summaries) or BEST not in prior:
        raise ValueError("fixed prior baseline set")
    for x in summaries.values():
        if x["declared_native_work"]!=0 or x["setup_fee_ticks"]!=10000000:
            raise ValueError("prior baseline setup semantics")
    for new,old in zip(result["states"],old_result["states"]):
        if max(new["optimal"][0],old["optimal"][0])>min(new["optimal"][1],old["optimal"][1]):
            raise ValueError("new/old same-model optimal intervals disjoint")
    F=Fraction.from_float;delta,rho,lam,beta,bound,rate=map(F,case["profile"])
    work=result["work"];fee=Fraction(10000000+work,10000000000)
    if delta!=1 or not 0<=fee<=rate or work>10000000:
        raise ValueError("unchanged outer setup domain")
    low_slope,high_slope=1/(1+rho),1/(1+rho-lam)
    lo,hi=map(F,result["policy"]);rows=[]
    for name,item in prior.items():
        blo,bhi=map(F,item["generation"])
        dlow=lo-bhi-Fraction(work,10000000000)
        dhigh=hi-blo-Fraction(work,10000000000)
        lower=dlow*(high_slope if dlow<0 else low_slope)
        upper=dhigh*(low_slope if dhigh<0 else high_slope)
        if lower>upper:raise ValueError("setup comparison interval")
        rows.append(dict(policy=name,exact_inner_difference=[str(dlow),str(dhigh)],
          exact_full_setup_difference=[str(lower),str(upper)],
          sign="positive" if lower>0 else "negative" if upper<0 else "unresolved",
          prior_declared_native_work=0,prior_full_setup=item["full_setup"]))
    return dict(schema="hepta.cold-table-setup-comparison.v1",passed=True,
      generation_value_qualified=result["precision"],same_model_optimal_overlap_checked=len(result["states"]),
      full_setup_comparison=rows,best_observed_development_baseline=BEST,
      versus_best_observed=next(x for x in rows if x["policy"]==BEST),
      new_generation_interval=result["policy"],new_root_gap=result["gap"],
      new_declared_native_work=work,new_cold_operations=result["table"]["cold_operations"],
      new_native_wall_seconds=receipt["wall_seconds"],original_native_work=old_result["work"],
      same_old_A_selected_root_path=root_path(case,result)==root_path(case,old_result),
      original_A_disadvantage=values["ndu_minus_best_baseline"],
      scope="Same frozen finite successful model and declared tick price; no new decoder execution, no new holdout.",
      numeric_pass_is_separate_from_profit=True,positive_profit_is_not_acceptance_gate=True,
      actual_model_calls=0,old_solver_calls=0,old_baselines_rerun=0,
      unpriced_host_costs_not_inferred_from_work=True,threshold_416211_not_used_for_acceptance=True)

def compare_holding_setup(sealed_path,case,result,prior):
    raw=Path(sealed_path).read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(1689,
            "771a51f931bd1ded4ea423135bfaf1ce0b6913ccef54e35d688cf0873726d1d1"):
        raise ValueError("holding baseline seal")
    sealed=json.loads(raw)
    if (sealed["scale"]!=10_000_000_000 or
        sealed["qualification_sha256"]!="88c880a350bff7656de2445d50bd05c3b63dbfc3c904e96be75d661d3c382897"
        or words(case["profile"])!=words([1.,.02,.005,.1,4.,.02])):
        raise ValueError("holding unchanged profile/price")
    row=next(x for x in sealed["rows"] if x["budget"]==case["prior_budget"])
    if (row["native_work"]!=prior["old_work"] or
        max(row["native_generation"][0],prior["old_policy"][0])>
        min(row["native_generation"][1],prior["old_policy"][1])):
        raise ValueError("holding sealed original policy")
    F=Fraction.from_float;rho,lam=map(F,case["profile"][1:3])
    lower_slope,upper_slope=1/(1+rho),1/(1+rho-lam)
    lo,hi=map(F,result["policy"]);blo,bhi=map(F,row["baseline_generation"])
    delta_lo,delta_hi=lo-bhi-Fraction(result["work"],10**10),hi-blo-Fraction(result["work"],10**10)
    lower=delta_lo*(upper_slope if delta_lo<0 else lower_slope)
    upper=delta_hi*(lower_slope if delta_hi<0 else upper_slope)
    if not -4<=lo-Fraction(10**7+result["work"],10**10)<=0 or lower>upper:
        raise ValueError("holding full-setup domain")
    return dict(budget=case["prior_budget"],baseline=row["baseline"],
      exact_full_setup_difference=[str(lower),str(upper)],
      sign="positive" if lower>0 else "negative" if upper<0 else "unresolved",
      generation_interval=result["policy"],new_work=result["work"],
      original_full_difference=row["full_difference"],
      original_setup_negative_retained=True,positive_profit_is_not_acceptance_gate=True,
      scope="Original three-modal holding target; not the four-modal target or a new decoder execution.")
