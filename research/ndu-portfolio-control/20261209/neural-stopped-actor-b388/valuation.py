"""Actual native payoffs and cross-independent-cluster proper risk, with QQ."""

from fractions import Fraction as F
import gzip
import json

from common import require,sha,write
from scalar_tree import bias_bounds,clusters,proper_risk_terms,terminal_weights
from numeric.certified_intervals import log_scalar
from numeric.subtree_eb import sqrt_up


def outward(lo,hi,bits=64):
    scale=1<<bits
    low=(lo*scale).numerator//(lo*scale).denominator
    high=-((-hi*scale).numerator//(-hi*scale).denominator)
    return F(low,scale),F(high,scale)


def evaluate(root,leaves,targets,weights,profile,directory):
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_data_v1.kernel_intervals import pair_record
    require(len(targets)==len(weights)>0 and all(w>0 for w in weights) and sum(weights,F())==1,
            "Full original rational Q required after all real deliveries")
    atoms={};origins={};by_address={}
    for leaf in leaves:
        key=array_sha(leaf["observation"]);atoms[key]=leaf["observation"];by_address[leaf["address"]]=key
        origins.setdefault(key,[]).append({"kind":"delivered_leaf","address":list(leaf["address"])})
    target_ids=[]
    for i,target in enumerate(targets):
        key=array_sha(target);atoms[key]=target;target_ids.append(key)
        origins.setdefault(key,[]).append({"kind":"full_Q","target_index":i})
    cache={};logical_calls=0
    def kernel(left,right):
        nonlocal logical_calls
        logical_calls+=1;key=tuple(sorted((left,right)))
        if key not in cache:cache[key]=pair_record(atoms[key[0]],atoms[key[1]],("image","audio","video","text"))
        row=cache[key]
        return F(*map(int,row["lower"])),F(*map(int,row["upper"]))
    for leaf in leaves:
        low,high=F(),F()
        for target,weight in zip(target_ids,weights,strict=True):
            a,b=kernel(by_address[leaf["address"]],target)
            low+=weight/(1+b);high+=weight/(1+a)
        lo,hi=outward(low,high)
        lo,hi=max(F(1,2),lo),min(F(1),hi)
        require(F(1,2)<=lo<=low<=high<=hi<=1,"FullQ terminal inverse enclosure failed")
        leaf["node"]["inverse_interval"]=[str(lo),str(hi)]
        write(leaf["directory"]/"VALUE.json",{"full_Q_inverse_interval":[str(lo),str(hi)],
            "definition":"sum_target_mass/(1+native_joint_kernel)","actual_media_were_delivered":True})
    bounds=bias_bounds(profile["income"],profile["beta"],profile["primary_branching"])
    def visit(node):
        if node["status"]=="delivered":return tuple(map(F,node["inverse_interval"]))
        entries=[visit(child) for child in node["children"]]
        lo,hi=(sum(pair[k] for pair in entries)/len(entries) for k in (0,1))
        c,beta=F(node["preference"]["income"]),F(node["preference"]["beta"])
        low,high=outward(lo/(beta+c*lo),hi/(beta+c*hi))
        d=node["depth"]
        low=max(F(bounds["active_lower"][d]),low);high=min(F(bounds["active_upper"][d]),high)
        require(low<=high,"Stopped harmonic enclosure left its analytic range")
        node["finite_tree_inverse_interval"]=[str(low),str(high)]
        return low,high
    root_interval=visit(root)
    measures=clusters(root)
    total_lo,total_hi=F(),F()
    def add(pair,coefficient):
        nonlocal total_lo,total_hi
        a,b=pair
        total_lo+=coefficient*(a if coefficient>=0 else b)
        total_hi+=coefficient*(b if coefficient>=0 else a)
    term_counts={"PP":0,"PQ":0,"QQ":0}
    for kind,left,right,coefficient in proper_risk_terms(measures,list(zip(target_ids,weights,strict=True))):
        a=by_address[left] if isinstance(left,tuple) else left
        b=by_address[right] if isinstance(right,tuple) else right
        add(kernel(a,b),coefficient);term_counts[kind]+=1
    risk=(max(F(-1,4),total_lo),min(F(2),total_hi))
    require(risk[0]<=risk[1],"Cross-cluster proper-risk range failed")
    law=terminal_weights(root)
    cost=sum(law[leaf["address"]]*leaf["receipt"]["service_account"]["spent_service_credits"] for leaf in leaves)
    with gzip.open(directory/"NATIVE_KERNEL_INTERVALS.json.gz","xt") as handle:
        json.dump({"origins":origins,"records":[{"pair_key":list(key),"record":row} for key,row in cache.items()]},
                  handle,sort_keys=True,allow_nan=False)
    receipt={"native_root_inverse_interval":list(map(str,root_interval)),"native_cross_cluster_proper_risk_interval":list(map(str,risk)),
        "four_independent_normalized_first_cluster_measures":[[{"address":list(a),"mass":str(m)} for a,m in row.items()] for row in measures],
        "complete_cluster_PP_pairs":term_counts["PP"],"complete_cluster_PQ_pairs":term_counts["PQ"],"full_QQ_pairs":term_counts["QQ"],
        "within_cluster_PP_excluded":True,"full_QQ_retained":True,"flat_random_leaf_average_used":False,
        "recursive_pathlaw_weighted_service_credits":str(cost),
        "unique_native_kernel_interval_pairs":len(cache),"logical_native_kernel_interval_calls":logical_calls,
        "kernel_file_sha256":sha(directory/"NATIVE_KERNEL_INTERVALS.json.gz"),
        "actual_complete_output_count":len(leaves),"uniform_stopped_Jensen_bounds":bounds,
        "all_targets_used_only_after_complete_tree_delivery":True}
    write(directory/"VALUATION.json",receipt)
    return root_interval,receipt


def certificate(intervals,profile):
    require(len(intervals)==8,"Exactly eight complete primary roots per fixed input are required")
    bounds=bias_bounds(profile["income"],profile["beta"],profile["primary_branching"])
    a,b=F(bounds["active_lower"][0]),F(bounds["active_upper"][0])
    require(all(a<=lo<=hi<=b for lo,hi in intervals),"An interval lies outside the stopped root envelope")
    n,alpha=8,F(1,60)
    lo,hi=(sum(row[k] for row in intervals)/n for k in (0,1))
    radius=sqrt_up((b-a)**2*log_scalar(2/alpha).hi/(2*n))
    jlo,jhi=max(a,lo-radius),min(b,hi+radius)
    bias=F(bounds["root_bias_bound"])
    wlo,whi=max(a,jlo),min(b,jhi+bias)
    require(wlo<=whi,"The registered stopped-tree confidence set is empty")
    return {"primary_independent_trees":8,"alpha_per_fixed_input":"1/60","three_input_family_alpha":"1/20",
        "one_fixed_look_no_switching":True,"finite_tree_expectation_J_interval":list(map(str,(jlo,jhi))),
        "one_sided_stopped_tree_Jensen_bias_upper":str(bias),"population_W_interval":list(map(str,(wlo,whi))),
        "population_U_interval":list(map(str,(1/whi,1/wlo))),"root_Hoeffding_radius_upper":str(radius),
        "population_gradient_equality_claimed":False,"source_and_random_law_totality_IID_assumptions_retained":True,
        "controls_or_prior_paths_included":False,"not_a_fresh_OS_familywise_model_improvement_test":True}
