"""Posthoc root moments: original 160-bit CE graph and fixed-epsilon rational bounds."""
from exact_cost import need
from interval_math import ce
from npz_ce_core import CEFold,ROLES
from saved_error_budget import record

EPSILON={"numerator_hex":"0x1","denominator_hex":"0x200"}


class ExternalCEFold(CEFold):
    """Inherit the original pair graph verbatim; only retained-summary semantics differ."""
    def finish(self,old_summary,old_decision):
        need(self.rows==512 and len(self.saved_moments)==512,"all_external_rows_before_new_root")
        need(old_summary["CE_evaluation_status"]=="not_evaluated"
             and old_summary["CE_rows_completed"]==0
             and all(old_summary[key] is None for key in
                     ("root_moment","root_net_CE","root_net_CE_gain","mean_conditional_net_CE_gain"))
             and old_decision["checks"]["root_net_CE_strict_increase"] is None
             and old_decision["checks"]["robust_root_strict_increase"] is None,
             "original_external_CE_not_evaluated_preserved")
        with self.budget.block("root",self.seed) as event:
            moments={role:value.over(512) for role,value in self.moments.items()}
            roots={role:ce(value) for role,value in moments.items()}
            gain=roots["candidate"]-roots["baseline"]
            conditional=self.conditional.over(512)
        status=("exact_zero" if gain.lo==gain.hi==0 else "strict_increase" if gain.lo>0 else "strict_decrease" if gain.hi<0
                else "nonincrease" if gain.hi==0 else "nondecrease" if gain.lo==0 else "unresolved")
        return {"schema":"ndu.external-saved-posthoc-CE.trial.v1","seed":self.seed,"k":self.k,
                "rows":512,"input_ids":self.ids,
                "root_moment":{role:value.record() for role,value in moments.items()},
                "root_net_CE":{role:value.record() for role,value in roots.items()},
                "root_net_CE_gain":gain.record(),"uniform_gain_classification":status,
                "mean_conditional_net_CE_gain":conditional.record(),
                "mean_conditional_CE_is_not_root_NDU":True,
                "new_uniform_root_strict_increase":gain.lo>0,
                "new_uniform_root_strict_decrease":gain.hi<0,
                "negative_rows":self.negatives,
                "negative_counts":{key:len(value) for key,value in self.negatives.items()},
                "root_COUNTS_delta":event["delta"],"original_decision":old_decision,
                "original_CE_status":old_summary["CE_evaluation_status"],
                "CE_evaluation_status":"new_posthoc_evaluation",
                "new_reference_Armijo":None,"new_reference_Armijo_status":"not_evaluated",
                "original_gates_changed":False,"new_candidate_selection":False,"production_adopted":False}


def robust_root(rows,ids,work,checkpoint):
    """The two endpoints use each SAME vertex in (511/512)u+(1/512)Delta."""
    need(len(rows)==len(ids)==512,"all_fixed_external_contexts_for_robust_root")
    base=[];candidate=[]
    for index,row in enumerate(rows):
        need(row["input_index"]==index and row["identifier"]==ids[index],"all_moment_IDs_in_original_order")
        base.append(work.grid(row["baseline"],positive=True))
        candidate.append(work.grid(row["candidate"],positive=True))
    sums=[[work.isum(pair[endpoint] for pair in group) for endpoint in (0,1)]
          for group in (base,candidate)]
    ratios=[]
    for index in range(512):
        checkpoint()
        def bound(numerator_endpoint,denominator_endpoint):
            numerator=work.iop("add",work.iop("mul",511,sums[1][numerator_endpoint]),
                              work.iop("mul",512,candidate[index][numerator_endpoint]))
            denominator=work.iop("add",work.iop("mul",511,sums[0][denominator_endpoint]),
                                work.iop("mul",512,base[index][denominator_endpoint]))
            return work.ratio(numerator,denominator)
        lo,hi=bound(0,1),bound(1,0)
        need(0<lo<=hi,"positive_same_context_vertex_ratio")
        ratios.append((lo,hi))
    lower_index=max(range(512),key=lambda index:ratios[index][0])
    upper_index=max(range(512),key=lambda index:ratios[index][1])
    rlo,rhi=ratios[lower_index][0],ratios[upper_index][1]
    one=work.ratio(1)
    gain_lower=work.div(work.sub(one,rhi),5)
    gain_upper=work.div(work.sub(work.div(one,rlo),one),5)
    need(gain_lower<=gain_upper,"ordered_log_free_worst_root_gain_bounds")
    status=("all_context_laws_strict_increase" if rhi<1 else
            "some_context_law_strict_decrease" if rlo>1 else
            "not_all_context_laws_strict_increase" if rlo==1 else "unresolved")
    return {"schema":"ndu.external-saved-posthoc-CE.fixed-epsilon-root.v1",
            "epsilon":EPSILON,"context_count":512,
            "context_set":"(511/512)*uniform_512+(1/512)*simplex_512",
            "candidate_to_baseline_moment_ratio_max":{"lo":record(rlo),"hi":record(rhi)},
            "worst_root_CE_gain":{"lo":record(gain_lower),"hi":record(gain_upper)},
            "worst_gain_quantity":"inf_same_mu(J_candidate(mu)-J_baseline(mu))",
            "zero_log_bound":"(1-r_upper)/5 <= worst_gain <= (1/r_lower-1)/5",
            "lower_ratio_vertex":{"input_index":lower_index,"identifier":ids[lower_index]},
            "upper_ratio_vertex":{"input_index":upper_index,"identifier":ids[upper_index]},
            "all_vertex_ratio_bounds":[{"input_index":index,"identifier":ids[index],
                "lo":record(pair[0]),"hi":record(pair[1])} for index,pair in enumerate(ratios)],
            "strict_increase_for_every_context_law":rhi<1,
            "worst_context_gain_strict_negative":gain_upper<0,
            "classification":status,"new_exp_log_calls":0,
            "original_robust_gate_changed":False,
            "scope":"Moment interval enclosure; no new context/candidate search and no TV-ball substitution."}
