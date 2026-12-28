"""One predeclared training/comparison matrix. Importing does not execute it."""
from fractions import Fraction
import math

import protocol as P
import model
import exact_oracle
from records import Vector

def _brief(item):
    keys=("recursive_training_NDU","external_hard_net_CE","mean_hard_quality",
          "mean_refinements","mean_actor_calls")
    return {k:item[k] for k in keys}

def _fd_report(gradient,direction,plus,minus):
    analytic=math.fsum(a*b for a,b in zip(gradient,direction))
    finite_difference=(plus-minus)/(2.0*P.FD_STEP)
    error=abs(analytic-finite_difference)
    tolerance=P.FD_ATOL+P.FD_RTOL*max(abs(analytic),abs(finite_difference))
    return {"gradient":Vector(tuple(gradient)),"direction":Vector(tuple(direction)),
            "plus":plus,"minus":minus,"analytic":analytic,"finite_difference":finite_difference,
            "absolute_error":error,"tolerance":tolerance,"passed":error<=tolerance,
            "counts":{"fd_checks":1},
            "scope":"one fixed initial direction of the actual smooth policy/continuation chain"}

def _oracle_summary(rows,results):
    ids={r["row_id"]:r for r in results}
    intervals=tuple(ids[r["row_id"]]["root_interval"] for r in rows)
    mids=tuple(float((lo+hi)/2) for lo,hi in intervals)
    context=model.aggregate(mids)
    preentry=tuple((max(r["quality"]-model.QPRICE*r["warmup_n"],lo),
                    max(r["quality"]-model.QPRICE*r["warmup_n"],hi)) for r,(lo,hi) in zip(rows,intervals))
    return {"row_ids":tuple(r["row_id"] for r in rows),"exact_row_intervals":intervals,
            "preentry_stop_or_DP_row_intervals":preentry,
            "midpoint_context_CE_diagnostic":context["objective"],
            "midpoint_context_return":context,"maximum_row_interval_width":max(hi-lo for lo,hi in intervals),
            "strict_row_reference":True,"context_CE_is_a_strict_enclosure":False,
            "not_an_IEEE_regret_bound":True}

class Experiment:
    def __init__(self,store):
        self.store=store
        self.counts={k:0 for k in P.EXPECTED}
        self.checks={}
        self.row_receipts={}
        self.row_by_id={}
        self.metric_receipts={}
        self.extra={"metric_rows":0,"schedule_actual_refinements":0,"oracle_validation_F_evaluations":0}

    def add(self,result):
        for k,v in result.get("counts",{}).items():
            if k not in self.counts or type(v) is not int or v<0:
                raise ValueError("Unregistered or invalid returned work count")
            self.counts[k]+=v

    def check(self,name,passed,*,reference=None,details=None):
        row={"name":name,"passed":bool(passed),"details":details}
        group=self.checks.setdefault(name,{"passed":0,"failed":0})
        group["passed" if passed else "failed"]+=1
        if not passed:
            refs=() if reference is None else (reference,)
            self.store.snapshot("first_failed_check",row,references=refs)
            raise AssertionError(name)

    def finite_graph(self,graph,ref):
        w=graph["words"].values
        self.check("forward_complete_finite_graph",len(graph["nodes"])==21 and len(w)==576
                   and all(math.isfinite(x) for x in w),reference=ref)
        for meta in graph["nodes"]:
            _,remaining,n,d,_,off,length=meta
            self.check("hard_domain_and_layout",0<=Fraction(n,d)<=1 and length==(96 if remaining else 6),
                       reference=ref)
            if remaining:
                self.check("strict_positive_policy_support",
                           all(0.0<x<=1.0 for x in w[off+48:off+58]),reference=ref)
        self.check("returned_net_fee",graph["net_value"]==graph["value"]-graph["warmup_n"]*P.PRICE,reference=ref)

    def batch(self,rows,theta,theta_ref,arm,phase,*,gradient,metrics):
        values=[]
        gradients=[]
        graph_refs=[]
        gradient_refs=[]
        metric_items=[]
        metric_refs=[]
        for row in rows:
            rr=self.row_receipts[row["row_id"]]
            graph,ref=self.store.call("actor.row_forward",
                {"row_id":row["row_id"],"arm":arm,"phase":phase,
                 "row_original":rr,"parameter_original":theta_ref,
                 "parameter_field":"after" if phase!="initial" else "initial",
                 "all_actual_inputs_are_the_referenced_original_words":True},
                lambda row=row:model.forward(row,theta,arm),references=(rr,theta_ref))
            self.add(graph)
            self.finite_graph(graph,ref)
            graph_refs.append(ref)
            values.append(graph["net_value"])
            if gradient:
                bar,bref=self.store.call("actor.row_reverse",{"forward_original":ref,"root_seed":1.0},
                    lambda graph=graph:model.reverse(graph),references=(ref,))
                self.add(bar)
                self.check("full_row_gradient_finite",len(bar["gradient"].values)==115
                           and all(math.isfinite(x) for x in bar["gradient"].values),reference=bref)
                gradients.append(bar["gradient"].values)
                gradient_refs.append(bref)
            if metrics:
                item,mref=self.store.call("actor.hard_path_metrics",{"row_original":rr,"forward_original":ref},
                    lambda row=row,graph=graph:model.metrics(row,graph),references=(rr,ref))
                self.extra["metric_rows"]+=1
                self.check("complete_path_law",len(item["paths"])==21 and math.isfinite(item["external_hard_net_CE"])
                           and item["raw_probability_sum"]>0.0,reference=mref)
                metric_items.append(item)
                metric_refs.append(mref)
            # No list of all live graph objects is retained across rows.
        request={"arm":arm,"phase":phase,"rows":tuple(r["row_id"] for r in rows),
                 "row_forwards":tuple(graph_refs),"row_reverses":tuple(gradient_refs),
                 "warmup_fees_already_subtracted":True}
        context,cref=self.store.call("actor.context",request,
            lambda:model.aggregate(tuple(values),tuple(gradients) if gradient else None),
            references=tuple(graph_refs+gradient_refs))
        self.check("complete_context_finite",math.isfinite(context["objective"]),reference=cref)
        summary=None
        sref=None
        if metrics:
            summary,sref=self.store.call("actor.context_hard_metrics",
                {"arm":arm,"phase":phase,"row_metrics":tuple(metric_refs)},
                lambda:model.metric_summary(metric_items),references=tuple(metric_refs))
            self.check("metrics_match_context",summary["recursive_training_NDU"]==context["objective"],reference=sref)
        return context,cref,summary,sref,metric_items

    def arm(self,arm,train,evaluation):
        theta=(0.0,)*115
        theta_ref=self.store.snapshot("actor.initial_owner",
            {"arm":arm,"initial":Vector(theta),"layout":"5 row-major 22-weight vectors followed by 5 biases",
             "block_lengths":(110,5),"zero_origin":True})
        center,center_ref,before_train,btref,btrows=self.batch(
            train,theta,theta_ref,arm,"initial",gradient=True,metrics=True)
        _,_,before_eval,beref,berows=self.batch(
            evaluation,theta,theta_ref,arm,"initial",gradient=False,metrics=True)
        direction=model.fd_direction()
        fd_values={}
        fd_refs={}
        for sign in (-1,1):
            endpoint=tuple(x+sign*P.FD_STEP*d for x,d in zip(theta,direction))
            eref=self.store.snapshot("actor.fixed_FD_owner",
                {"arm":arm,"initial":Vector(endpoint),"baseline_original":theta_ref,
                 "direction":Vector(direction),"sign":sign,"h":P.FD_STEP},references=(theta_ref,))
            item,iref,_,_,_=self.batch(train,endpoint,eref,arm,"initial",gradient=False,metrics=False)
            self.counts["fd_endpoint_row_forward"]+=len(train)
            fd_values[sign]=item["objective"]
            fd_refs[sign]=iref
        fd,fref=self.store.call("actor.fixed_initial_FD",
            {"arm":arm,"center_gradient":center_ref,"minus_context":fd_refs[-1],"plus_context":fd_refs[1]},
            lambda:_fd_report(center["gradient"].values,direction,fd_values[1],fd_values[-1]),
            references=(center_ref,fd_refs[-1],fd_refs[1]))
        self.add(fd)
        self.check("fixed_smooth_chain_FD",fd["passed"],reference=fref,
                   details={"arm":arm,"no_retry_or_direction_selection":True})
        history=[]
        updates=[]
        for step in range(P.STEPS):
            history.append(center["objective"])
            proposal,uref=self.store.call("actor.single_block_normalized_update",
                {"arm":arm,"step_index":step,"parameter_original":theta_ref,"gradient_original":center_ref},
                lambda theta=theta,center=center:model.update(theta,center["gradient"].values),
                references=(theta_ref,center_ref))
            self.add(proposal)
            self.check("fixed_owner_box",len(proposal["after"].values)==115
                       and all(math.isfinite(x) and abs(x)<=P.BOX for x in proposal["after"].values),reference=uref)
            theta=proposal["after"].values
            theta_ref=uref
            updates.append(uref)
            if step+1<P.STEPS:
                center,center_ref,_,_,_=self.batch(
                    train,theta,theta_ref,arm,f"train_before_step_{step+1}",gradient=True,metrics=False)
        after_center,_,after_train,atref,atrows=self.batch(
            train,theta,theta_ref,arm,"after_fixed_step_16",gradient=False,metrics=True)
        _,_,after_eval,aeref,aerows=self.batch(
            evaluation,theta,theta_ref,arm,"after_fixed_step_16",gradient=False,metrics=True)
        history.append(after_center["objective"])
        result={"arm":arm,"final_owner_original":theta_ref,"all_update_originals":tuple(updates),
                "initial_FD_original":fref,"training_objective_history":Vector(tuple(history)),
                "before":{"train":_brief(before_train),"evaluation":_brief(before_eval)},
                "after":{"train":_brief(after_train),"evaluation":_brief(after_eval)},
                "metric_originals":{"before_train":btref,"before_evaluation":beref,
                                   "after_train":atref,"after_evaluation":aeref},
                "all_negative_results_are_retained":True,"parameters_are_policy_only":True,
                "per_row_metrics":{"before":tuple(self.metric_brief(x) for x in btrows+berows),
                                   "after":tuple(self.metric_brief(x) for x in atrows+aerows)}}
        ref=self.store.snapshot("actor.complete_arm",result,references=(theta_ref,btref,beref,atref,aeref,fref))
        return result,ref

    @staticmethod
    def metric_brief(item):
        return {k:item[k] for k in ("row_id","recursive_training_NDU","external_hard_net_CE",
                  "expected_hard_quality","expected_refinements","expected_actor_calls")}

    def baseline_stop(self,rows,train,evaluation):
        items={}
        refs={}
        for row in rows:
            rr=self.row_receipts[row["row_id"]]
            item,ref=self.store.call("baseline.preentry_stop",{"row_original":rr},
                lambda row=row:model.stop(row),references=(rr,))
            items[row["row_id"]]=item
            refs[row["row_id"]]=ref
        result={}
        for label,subset in (("train",train),("evaluation",evaluation)):
            selected=[items[r["row_id"]] for r in subset]
            chosen_refs=tuple(refs[r["row_id"]] for r in subset)
            summary,ref=self.store.call("baseline.stop_context",{"split":label,"row_originals":chosen_refs},
                lambda selected=selected:model.metric_summary(selected),references=chosen_refs)
            result[label]={"metrics":_brief(summary),"original":ref}
        return result

    def schedules(self,rows,train,evaluation):
        schedules=[()]+[(i,) for i in range(4)]+[(i,j) for i in range(4) for j in range(4)]
        candidates=[]
        candidate_refs=[]
        for actions in schedules:
            items=[]
            refs=[]
            for row in train:
                rr=self.row_receipts[row["row_id"]]
                item,ref=self.store.call("baseline.schedule_train_row",{"row_original":rr,"actions":actions},
                    lambda row=row,actions=actions:model.schedule(row,actions),references=(rr,))
                self.counts["schedule_train_rows"]+=1
                self.extra["schedule_actual_refinements"]+=len(actions)
                items.append(item)
                refs.append(ref)
            summary,sref=self.store.call("baseline.schedule_train_context",{"actions":actions,"row_originals":tuple(refs)},
                lambda items=items:model.metric_summary(items),references=tuple(refs))
            candidates.append({"actions":actions,"metrics":_brief(summary)})
            candidate_refs.append(sref)
        def select():
            best=max(range(len(candidates)),key=lambda i:candidates[i]["metrics"]["recursive_training_NDU"])
            return {"candidate_train_metrics":tuple(candidates),"selected_index":best,
                    "selected_actions":schedules[best],"selection_uses_evaluation":False,
                    "tie_rule":"first predeclared menu index"}
        chosen,cref=self.store.call("baseline.freeze_schedule",{"candidate_originals":tuple(candidate_refs)},
                                   select,references=tuple(candidate_refs))
        actions=chosen["selected_actions"]
        by_id={}
        refs={}
        for row in rows:
            rr=self.row_receipts[row["row_id"]]
            item,ref=self.store.call("baseline.selected_schedule_row",
                {"row_original":rr,"selection_original":cref,"actions":actions},
                lambda row=row:model.schedule(row,actions),references=(rr,cref))
            self.counts["schedule_evaluation_rows"]+=1
            self.extra["schedule_actual_refinements"]+=len(actions)
            by_id[row["row_id"]]=item
            refs[row["row_id"]]=ref
        result={"selection_original":cref,"selected_index":chosen["selected_index"],"selected_actions":actions,
                "train_candidate_metrics":tuple(candidates),"postselection_rows_include_all_96":True}
        for label,subset in (("train",train),("evaluation",evaluation)):
            selected=[by_id[r["row_id"]] for r in subset]
            chosen_refs=tuple(refs[r["row_id"]] for r in subset)
            summary,ref=self.store.call("baseline.selected_schedule_context",{"split":label,"row_originals":chosen_refs},
                lambda selected=selected:model.metric_summary(selected),references=chosen_refs)
            result[label]={"metrics":_brief(summary),"original":ref}
        return result

    def oracle(self,rows,train,evaluation):
        originals=[]
        refs=[]
        for row in rows:
            rr=self.row_receipts[row["row_id"]]
            result,ref=self.store.call("reference.exact_row_DP",{"row_original":rr,"bisections":P.BISECTIONS},
                lambda row=row:exact_oracle.row_oracle(row),references=(rr,))
            self.add(result)
            originals.append(result)
            refs.append(ref)
            validation,vref=self.store.call("reference.check_original_brackets",{"original":ref},
                lambda result=result:exact_oracle.validate_original(result),references=(ref,))
            self.extra["oracle_validation_F_evaluations"]+=80
            self.check("all_exact_original_brackets",validation["passed"],reference=vref)
        alias,aref=self.store.call("reference.reachable_alias",
            {"row_originals":tuple(self.row_receipts[r["row_id"]] for r in rows),"oracle_originals":tuple(refs)},
            lambda:exact_oracle.alias_report(rows,originals),
            references=tuple(self.row_receipts[r["row_id"]] for r in rows)+tuple(refs))
        result={"alias_original":aref,"alias_passed_groups":alias["passed_groups"],
                "alias_gates":tuple({"pattern":g["pattern"],"passed":g["alias_gate_passed"],
                    "some_row_regret_lower":g["some_row_regret_lower"]} for g in alias["groups"]),
                "not_a_deployed_oracle":True}
        for label,subset in (("train",train),("evaluation",evaluation)):
            summary,sref=self.store.call("reference.exact_rows_context_diagnostic",
                {"split":label,"row_ids":tuple(r["row_id"] for r in subset),"oracle_originals":tuple(refs)},
                lambda subset=subset:_oracle_summary(subset,originals),references=tuple(refs))
            result[label]={"original":sref,"midpoint_context_CE_diagnostic":summary["midpoint_context_CE_diagnostic"],
                           "maximum_row_interval_width":summary["maximum_row_interval_width"],
                           "context_CE_is_a_strict_enclosure":False}
        return result

    def run(self):
        declaration=self.store.snapshot("frozen_protocol",P.declaration())
        rows=[]
        for pattern in range(16):
            for prefix in range(6):
                row,ref=self.store.call("public.make_reachable_row",{"pattern":pattern,"prefix":prefix},
                                       lambda pattern=pattern,prefix=prefix:model.make_row(pattern,prefix))
                self.add(row)
                rows.append(row)
                self.row_receipts[row["row_id"]]=ref
                self.row_by_id[row["row_id"]]=row
        train=[r for r in rows if r["split"]=="train"]
        evaluation=[r for r in rows if r["split"]=="evaluation"]
        self.counts.update(rows=len(rows),train_rows=len(train),evaluation_rows=len(evaluation))
        self.check("fixed_parity_split",len(rows)==96 and len(train)==len(evaluation)==48)
        arms={}
        refs=[]
        for arm in P.ARMS:
            arms[arm],ref=self.arm(arm,train,evaluation)
            refs.append(ref)
        self.check("same_zero_owner_initial_metrics",arms["coarse"]["before"]==arms["raw_aware"]["before"],
                   details={"both_initial_owners_recorded":True,"no_evaluation_based_update":True})
        stop=self.baseline_stop(rows,train,evaluation)
        schedule=self.schedules(rows,train,evaluation)
        oracle=self.oracle(rows,train,evaluation)
        self.check("complete_predeclared_work_counts",self.counts==P.EXPECTED,
                   details={"actual":dict(self.counts),"expected":P.EXPECTED})
        comparison={}
        for split in ("train","evaluation"):
            raw=arms["raw_aware"]["after"][split]
            coarse=arms["coarse"]["after"][split]
            comparison[split]={
                "raw_minus_coarse_recursive_training_NDU":raw["recursive_training_NDU"]-coarse["recursive_training_NDU"],
                "raw_minus_coarse_external_hard_net_CE":raw["external_hard_net_CE"]-coarse["external_hard_net_CE"],
                "raw_minus_preentry_Stop_external_hard_net_CE":raw["external_hard_net_CE"]-stop[split]["metrics"]["external_hard_net_CE"],
                "raw_minus_fixed_schedule_external_hard_net_CE":raw["external_hard_net_CE"]-schedule[split]["metrics"]["external_hard_net_CE"]}
        result={"schema":P.PROFILE,"passed":True,"execution_authorization_is_external":True,
                "declaration_original":declaration,"arms":arms,"preentry_Stop":stop,"fixed_schedule":schedule,
                "full_state_reference":oracle,"comparison":comparison,"counts":dict(self.counts),
                "extra_actual_work":self.extra,"checks":self.checks,
                "mathematical_matrix_executions_in_this_process":1,"global_unique_launch_verified_here":False,
                "new_private_target_model_native_calls":0,
                "scope":"public finite sign-parity policy experiment; no natural-data or full-generator generalization"}
        result_ref=self.store.snapshot("complete_experiment_result",result,references=tuple(refs))
        return result,result_ref

def run(store):
    return Experiment(store).run()

