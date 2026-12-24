"""Pair original physical TRACE with optional CE_TRACE; every saved cheap/moment row is consumed."""
from saved_error_budget import need,record,pair_record,GRID
from saved_error_math import N,mean_grid,robust,decompose
from saved_error_mac import paired
from saved_error_words import consume

ROLES=("baseline","candidate")
METRICS=("quality","reward","correct","pixel_error","macs")
FLAGS=("CE_upper_negative","CE_lower_nonpositive","quality_decreases","reward_decreases",
       "MAC_increases","correctness_decreases","pixel_error_increases")
CHEAP=("mean_quality_nondecrease","mean_pixel_error_nonincrease","mean_path_MAC_nonincrease")


def identical(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:return set(a)==set(b) and all(identical(a[k],b[k]) for k in a)
    if type(a) is list:return len(a)==len(b) and all(identical(x,y) for x,y in zip(a,b,strict=True))
    return a==b


def payload(value):
    need(type(value) is dict and set(value)=={"reward","numerators"},"complete_two_CE_payload_pins")
    for name,width in (("reward",2560),("numerators",10240)):
        pin=value[name]
        need(type(pin) is dict and set(pin)=={"bytes","sha256"} and type(pin["bytes"]) is int
             and pin["bytes"]==width and type(pin["sha256"]) is str and len(pin["sha256"])==64
             and all(c in "0123456789abcdef" for c in pin["sha256"]),"exact_saved_CE_payload_extent_SHA")


def align(row,ce,seed,index,identifier,enabled):
    need(type(enabled) is bool and row["complete"] is True and type(row["seed"]) is int
         and type(row["input_index"]) is int and type(row["identifier"]) is int
         and (row["seed"],row["input_index"],row["identifier"])==(seed,index,identifier)
         and set(row["endpoints"])==set(row["staged_CE_payload"])==set(ROLES)
         and row["root_mixture_row_moments"] is None
         and row["CE_evaluation_status"]=="not_evaluated","same_complete_physical_row_without_CE")
    if enabled:
        need(type(ce) is dict and ce["complete"] is True
             and all(type(ce[k]) is int for k in ("seed","input_index","identifier"))
             and (ce["seed"],ce["input_index"],ce["identifier"])==(seed,index,identifier)
             and ce["CE_evaluation_status"]=="evaluated" and set(ce["endpoints"])==set(ROLES),
             "same_complete_separate_CE_row")
    else:need(ce is None,"never_fabricate_unevaluated_CE")
    for role in ROLES:
        endpoint=row["endpoints"][role]
        expected={"seed":seed,"weight_role":role,"input_index":index,"identifier":identifier}
        need(identical(endpoint["spec"],expected) and endpoint["baseline_restored"] is True
             and endpoint["metrics"]["qplus_CE"] is None
             and endpoint["metrics"]["CE_evaluation_status"]=="not_evaluated"
             and endpoint["metrics"]["readiness"]=="cheap_ready","same_physical_endpoint_role")
        original=row["staged_CE_payload"][role];payload(original)
        if enabled:
            item=ce["endpoints"][role]
            need(set(item)=={"qplus_CE","root_mixture_row_moment","payload"}
                 and identical(item["payload"],original),"CE_consumed_same_physical_payload_pins")


class Fold:
    def __init__(self,seed,k,ids,summary,decision,proposal,w):
        need(type(ids) is list and len(ids)==len(set(ids))==N
             and all(type(x) is int for x in ids),"full_fixed_input_order")
        self.seed,self.k,self.ids,self.summary,self.decision,self.w=seed,k,ids,summary,decision,w
        self.enabled=summary.get("CE_evaluation_status")=="evaluated"
        need(summary.get("CE_evaluation_status") in ("evaluated","not_evaluated")
             and summary.get("CE_rows_completed")==N*int(self.enabled)
             and summary.get("CE_staged_payload_bytes")==13107200,"original_CE_stage_extent")
        self.p,self.word=consume(proposal,seed,k,ids,w)
        self.rows=0;self.moments=[];self.conditional=[]
        self.means={role:{name:w.ratio(0) for name in METRICS} for role in ROLES}
        self.signed={name:[] for name in ("negative_quality_delta","pixel_delta","MAC_delta")}
        self.negatives={name:([] if self.enabled or name not in FLAGS[:2] else None) for name in FLAGS}
        self.mac_grid=[0,0];self.mac_bound=w.ratio(0)
        self.finished=False

    def add(self,row,ce):
        w=self.w;i=self.rows
        need(not self.finished and i<N,"one_complete_trial_row_in_order")
        align(row,ce,self.seed,i,self.ids[i],self.enabled)
        values={}
        for role in ROLES:
            expected=row["endpoints"][role]["metrics"]["expected"]
            need(set(expected)==set(METRICS),"all_five_saved_cheap_metrics")
            values[role]={name:w.saved(expected[name],1312,True) for name in METRICS}
            need(all(0<=values[role][name]<=1 for name in ("quality","correct","pixel_error"))
                 and 6080<=values[role]["macs"]<=14496
                 and values[role]["reward"]<=values[role]["quality"],"actual_leaf_score_MAC_domain")
            for name in METRICS:self.means[role][name]=w.add(self.means[role][name],values[role][name])
        delta={name:w.sub(values["candidate"][name],values["baseline"][name]) for name in METRICS}
        original=row["paired"]
        need(original["paired_CE_gain"] is None and original["CE_evaluation_status"]=="not_evaluated"
             and set(original["expected_deltas"])==set(METRICS)
             and all(w.saved(original["expected_deltas"][name],1312,True)==value for name,value in delta.items()),
             "same_exact_saved_cheap_deltas")
        flags={"CE_upper_negative":None,"CE_lower_nonpositive":None,
            "quality_decreases":delta["quality"]<0,"reward_decreases":delta["reward"]<0,
            "MAC_increases":delta["macs"]>0,"correctness_decreases":delta["correct"]<0,
            "pixel_error_increases":delta["pixel_error"]>0}
        need(identical(original["negative_or_unresolved"],flags),"all_actual_cheap_negative_flags")
        need(type(original["changed_image_slots"]) is int and 0<=original["changed_image_slots"]<=111,
             "saved_actual_changed_image_slot_count")
        source_TV={}
        for key in ("history_qplus_TV","output_bytes_qplus_TV"):
            value=w.saved(original[key],1312,True)
            need(0<=value<=1,"saved_finite_TV_range")
            source_TV[key]=record(value)
        MAC=paired(row["endpoints"]["baseline"],row["endpoints"]["candidate"],delta["macs"],w)
        normal=w.pair(MAC["normalized_saved_actor2_delta"])
        for j in (0,1):
            multiplier,rem=w.iop("divmod",GRID,normal[j].denominator)
            need(rem==0,"MAC_projection_remains_on_common_grid")
            self.mac_grid[j]=w.iop("add",self.mac_grid[j],w.iop("mul",normal[j].numerator,multiplier))
        self.mac_bound=w.add(self.mac_bound,w.saved(MAC["paired_quantization_absolute_bound"],4096,True))
        self.signed["negative_quality_delta"].append(w.mul(delta["quality"],-1))
        self.signed["pixel_delta"].append(delta["pixel_error"])
        self.signed["MAC_delta"].append(delta["macs"])
        moments=gain=None
        if self.enabled:
            moments={role:w.grid(ce["endpoints"][role]["root_mixture_row_moment"],True) for role in ROLES}
            interval={role:w.grid(ce["endpoints"][role]["qplus_CE"]) for role in ROLES}
            gain=(w.iop("sub",interval["candidate"][0],interval["baseline"][1]),
                  w.iop("sub",interval["candidate"][1],interval["baseline"][0]))
            ce_flags={"CE_upper_negative":gain[1]<0,"CE_lower_nonpositive":gain[0]<=0}
            need(w.grid(ce["paired_CE_gain"])==gain and identical(ce["negative_or_unresolved"],ce_flags),
                 "same_original_conditional_CE_pair_and_flags")
            flags.update(ce_flags);self.moments.append(moments);self.conditional.append(gain)
        for name,flag in flags.items():
            if flag is True:self.negatives[name].append({"input_index":i,"identifier":self.ids[i]})
        self.rows+=1
        return {"input_index":i,"identifier":self.ids[i],"seed":self.seed,"k":self.k,
            "delta":{name:record(value) for name,value in delta.items()},"negative_or_unresolved":flags,
            "CE_evaluation_status":"evaluated" if self.enabled else "not_evaluated",
            "moments":None if moments is None else {
                role:{"lo":str(p[0]),"hi":str(p[1]),"denominator_power":160} for role,p in moments.items()},
            "conditional_gain":None if gain is None else {"lo":str(gain[0]),"hi":str(gain[1]),"denominator_power":160},
            "MAC":MAC,"saved_path_TV":source_TV,"path_TV_recomputed_here":False,
            "changed_image_slots":original["changed_image_slots"],
            "payload_pins":row["staged_CE_payload"]}

    def finish(self):
        w,s,d=self.w,self.summary,self.decision
        need(not self.finished and self.rows==N,"complete_512_before_any_new_summary")
        self.finished=True
        need(s["schema"]=="hepta.root-law-bias.staged-actual-acceptance.v1" and s["seed"]==self.seed
             and s["rows"]==N and identical(s["input_ids"],self.ids)
             and identical(s["negative_rows"],self.negatives)
             and identical(s["negative_counts"],{key:None if value is None else len(value)
                                                for key,value in self.negatives.items()}),
             "full_saved_summary_and_all_negatives")
        need(s["pointwise_quality_nondecrease"] is (not self.negatives["quality_decreases"])
             and s["pointwise_pixel_error_nonincrease"] is (not self.negatives["pixel_error_increases"]),
             "mean_constraints_do_not_erase_individual_negatives")
        for role,field in (("baseline","mean_before"),("candidate","mean_after")):
            need(all(w.saved(s[field][name],1312,True)==w.div(self.means[role][name],N) for name in METRICS),
                 "all_five_original_mean_values")
        delta={name:w.div(w.sub(self.means["candidate"][name],self.means["baseline"][name]),N) for name in METRICS}
        need(all(w.saved(s["mean_delta"][name],1312,True)==value for name,value in delta.items())
             and s["integer_MAC_identity_verified"] is True
             and w.saved(s["mean_integer_MAC_delta"],1312,True)==delta["macs"],"exact_original_mean_deltas")
        cheap=dict(zip(CHEAP,(delta["quality"]>=0,delta["pixel_error"]<=0,delta["macs"]<=0),strict=True))
        need(identical(s["cheap_actual_checks"],cheap) and self.enabled is all(cheap.values()),
             "same_original_cheap_short_circuit")
        expensive={"root_net_CE_strict_increase":None,"actual_reference_Armijo_quarter":None}
        decomposition=None
        if self.enabled:
            means={role:mean_grid([row[role] for row in self.moments],w) for role in ROLES}
            need(all(w.grid(s["root_moment"][role],True)==means[role] for role in ROLES),
                 "same_original_rowwise_outward_moment_mean")
            ce0,ce1=(w.grid(s["root_net_CE"][role]) for role in ROLES)
            G=(w.iop("sub",ce1[0],ce0[1]),w.iop("sub",ce1[1],ce0[0]))
            C=mean_grid(self.conditional,w)
            need(w.grid(s["root_net_CE_gain"])==G and w.grid(s["mean_conditional_net_CE_gain"])==C,
                 "saved_root_distinct_from_conditional_mean")
            first3={"root_net_CE_strict_increase":G[0]>0,**{key:cheap[key] for key in CHEAP[:2]}}
            need(identical(s["independent_acceptance_checks"],first3)
                 and s["accepted_for_retained_training_domain"] is all(first3.values()),
                 "original_summary_three_gates_are_not_five_gates")
            expensive={"root_net_CE_strict_increase":G[0]>0,
                "actual_reference_Armijo_quarter":w.ratio(G[0],GRID)>=w.div(self.p,4)}
            decomposition=decompose(means["baseline"],means["candidate"],G,C,self.p,w)
        else:
            need(all(s[name] is None for name in ("root_moment","root_net_CE","root_net_CE_gain",
                 "mean_conditional_net_CE_gain","independent_acceptance_checks","accepted_for_retained_training_domain")),
                 "original_uncomputed_CE_fields_preserved")
        gates={**cheap,**expensive};accepted=all(value is True for value in gates.values())
        disposition="accepted" if accepted else "evaluated_rejected" if self.enabled else "cheap_rejected"
        need(identical(d["checks"],gates) and d["accepted"] is accepted and d["disposition"]==disposition
             and identical(d["actual_root_gain"],s["root_net_CE_gain"])
             and w.saved(d["reference_prediction"],8192)==self.p
             and w.saved(d["armijo_rhs"],8192)==w.div(self.p,4)
             and type(d["reference_parameter_dimension"]) is int and d["reference_parameter_dimension"]==96
             and all(d[name] is False for name in ("finite_search_success_guaranteed",
                 "actual_qplus_gradient_claimed","real_holdout_qualified","production_adopted"))
             and identical(d["rejected_by"],sorted(key for key,value in gates.items() if value is False))
             and identical(d["check_evaluation"],{key:"not_evaluated" if value is None else "evaluated"
                                                  for key,value in gates.items()}),
             "same_original_five_gate_decision_not_new_selection")
        norm=(w.ratio(self.mac_grid[0],GRID*N),w.ratio(self.mac_grid[1],GRID*N))
        bound=w.div(self.mac_bound,N)
        quant=(w.sub(delta["macs"],norm[1]),w.sub(delta["macs"],norm[0]))
        zero=w.ratio(0);negative=w.sub(zero,bound)
        intersection=(max(quant[0],negative),min(quant[1],bound))
        need(intersection[0]<=intersection[1],"mean_paired_MAC_quantization_bound")
        return {"seed":self.seed,"k":self.k,"rows":N,"original_decision":d,
            "original_accepted":accepted,"original_disposition":disposition,
            "mean_delta":{name:record(value) for name,value in delta.items()},
            "negative_counts":s["negative_counts"],"word":self.word,
            "pointwise_quality_nondecrease":s["pointwise_quality_nondecrease"],
            "pointwise_pixel_error_nonincrease":s["pointwise_pixel_error_nonincrease"],
            "CE_decomposition":decomposition,
            "mean_MAC":{"normalized_delta":pair_record(norm),"paired_quantization_residual_raw":pair_record(quant),
                        "paired_quantization_residual":pair_record(intersection),"absolute_bound":record(bound)},
            "fixed_epsilon_diagnostic":robust(self.moments if self.enabled else None,self.signed,w),
            "new_exp_log_calls":0,"old_acceptance_or_selection_changed":False,
            "reference_curvature_or_AD_error_identified":False}
