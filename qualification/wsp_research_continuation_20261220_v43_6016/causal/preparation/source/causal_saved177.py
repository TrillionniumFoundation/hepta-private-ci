"""Finite read-only diagnosis of the actual fixed177 R3/one-sweep endpoints."""
from pathlib import Path,PurePosixPath
from fractions import Fraction as F
import gzip,io,json,re,time,traceback,zipfile
from value_io import need,sha,checked_file,Evidence
from exact_saved_rows import ObservedRationals,prepare_law_observed,saved_row,f64_word_fraction,negative_path,TERMINAL
KEY="wsp601614-fixed177-saved-negative-witness-20261220-v1"
ARMS=("reference_r3","native_final")
LAWS=("independent","learned")
MODEL_SHA={"reference_r3":"90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff",
           "native_final":"fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348"}
CORE_SHA="b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
def sign(x):return "negative" if x<0 else "positive" if x>0 else "zero"
def obj(b,name):return json.loads(gzip.decompress(b) if name.endswith(".gz") else b)
class SavedInputs:
    def __init__(self,p):
        self.p=p;roles=p["input_pins"]
        self.objects={k:json.loads(checked_file(v)) for k,v in roles.items() if k!="original_bundle"}
        self.binding=self.objects["old_binding"];self.manifest=self.objects["original_manifest"]
        m=self.manifest
        need(m["scientific_reexecution"] is False and m["source_parent_sha256"]==roles["old_parent"]["sha256"],"actual completed original provenance")
        self.saved={r["name"]:r for r in m["files"]}
        need(len(m["files"])==len(self.saved)==2904,"full original result namespace")
        for name in self.saved:
            q=PurePosixPath(name);need(not q.is_absolute() and ".." not in q.parts and "\\" not in name,"safe original name")
        need(Path(p["original_execution_root"]).is_absolute(),"explicit original physical root")
        for role in ("old_result","old_parent","all_comparisons","all_details"):
            v=self.objects[role]
            if role=="old_result":
                need(v["status"]=="COMPLETE_DIAGNOSTIC_PREVIOUS_REJECTIONS_RETAINED" and v["scientific_completed"] is True,"completed original diagnostic")
                need(v["scientific_key"]=="wsp601614-q147-native-adam-value-fixed177-20261220-v1" and v["support_cases"]==177 and v["support_states"]==76984,"same original science identity")
                need(v["Fresh6_read"] is False and not v["evaluation_law_claimed_candidate_own"],"original exposure/law scope")
                for arm,h in MODEL_SHA.items():need(v["models"][arm]["sha256"]==h,"fixed actual checkpoint")
            if role=="old_parent":
                need(v["success"] and v["scientific_completed"] and v["collection_complete"] and v["child_exit_code"]==0 and v["child_launch_attempts"]==1 and not v["errors"],"actual original parent terminal")
        self.zip=zipfile.ZipFile(io.BytesIO(checked_file(roles["original_bundle"])))
        self.zpins={r["name"]:r for r in self.binding["inventory"]}
        need(len(self.zpins)==len(self.binding["inventory"])==414 and set(self.zip.namelist())==set(self.zpins) and len(self.zip.namelist())==414,"unchanged complete original input namespace")
        for z in self.zip.infolist():
            q=PurePosixPath(z.filename);need(not q.is_absolute() and ".." not in q.parts and not z.is_dir(),"regular original member")
        need(all(roles["original_bundle"][k]==self.binding["bundle"][k] for k in ("bytes","sha256")),"same original complete bundle bytes")
        self.cases=self.zobj("CASES_FROZEN.json")["cases"]
        need(len(self.cases)==177 and len({r["case_id"] for r in self.cases})==177 and sum(r["states"] for r in self.cases)==76984,"complete frozen support")
        core=self.zraw(self.binding["original_sources"]["frozen_value_core.py"]["name"])
        need(len(core)==4912 and sha(core)==CORE_SHA,"original row semantics source; not imported or executed")
        self.reports=self.objects["all_comparisons"];self.details=self.objects["all_details"]
        need(len(self.reports)==len(self.details)==177,"complete original actual reports")
        self.negative=self.objects["negative_root_binding"]
        need(len(self.negative["negative_root_members"])==6 and self.negative["case_id_union_in_frozen_order"]==["old33_08_train_07","old33_10_train_09","exposed128_iid_46"],"actual predeclared negative members")
        self.expected_negative={(r["case_id"],r["law"]):r for r in self.negative["negative_root_members"]}
        need(len(self.expected_negative)==6,"six distinct case/law members")
    def zraw(self,name):
        p=self.zpins[name];b=self.zip.read(name)
        need(len(b)==p["bytes"] and sha(b)==p["sha256"],"original member whole bytes")
        return b
    def zobj(self,name):return obj(self.zraw(name),name)
    def raw(self,name):
        q=self.saved[name]
        pin={"path":str(Path(self.p["original_execution_root"])/name),"bytes":q["bytes"],"sha256":q["sha256"]}
        return checked_file(pin)
    def rawobj(self,name):return obj(self.raw(name),name)
    def match_scientific_pin(self,pin):
        name="work/scientific/"+pin["path"];q=self.saved[name]
        need(pin["bytes"]==q["bytes"] and pin["sha256"]==q["sha256"],"detail and full manifest agree")
        return name
    def close(self):self.zip.close()
def run(p,protocol_pin,guard,denied):
    wall0=time.monotonic();cpu0=time.process_time();inp=None;active=None
    out=Evidence(p["scientific_output_root"],67108864,4194304)
    ops=ObservedRationals()
    cost={k:0 for k in ("cases_completed","saved_action_rows","changed_action_rows","saved_value_fraction_parses",
        "value_difference_rows","saved_Bellman_residual_rows","changed_action_advantage_rows",
        "law_graphs_parsed","all_action_edges_validated","saved_score_F64_words_decoded","score_pair_margin_rows",
        "witness_nodes","witness_Pdelta_rows","witness_Pdelta_edge_products","negative_root_witnesses",
        "Actor_calls","argmax_calls","DP_calls","occupancy_DP_calls","model_parameter_decodes","new_labels","new_worlds",
        "new_laws","solver_calls","training_steps","new_candidates","old_H_rows_read","max_world_states","fixed_law_root_sensitivity_rows","saved_Bellman_rows_started","changed_advantage_rows_started","law_graphs_started")}
    summaries=[];witnesses=[];actual_negative=[];residual_laws=[];case_scope=[]
    def budget():
        need(time.process_time()<19 and time.monotonic()-wall0<43,"fixed diagnostic CPU/wall stop")
        need(cost["saved_Bellman_residual_rows"]<=307936 and cost["value_difference_rows"]<=153968,"finite saved-row budget")
        need(cost["changed_action_advantage_rows"]<=153968 and cost["witness_Pdelta_rows"]<=36 and cost["witness_Pdelta_edge_products"]<=2304,"finite advantage/witness budget")
    try:
        need(p["scientific_key"]==KEY and p["checkpoint_sha256"]==MODEL_SHA,"fixed unique diagnostic/endpoints")
        out.json("INTENT.json",{"protocol":protocol_pin,"scope":"saved fixed177 R3 versus original one-sweep native",
            "original_Actor_or_DP_function_calls_before_intent":0,"existing_177_and_46686_outcomes_unchanged":True})
        inp=SavedInputs(p)
        out.json("NUMERICAL_SCOPE.json",{"python_integer_and_Fraction_only":True,
            "float_words_only_read_from_original_JSON_or_decoded_by_integer_bits":True,
            "NumPy_or_native_function_calls":0,"previous_non_Q_comparisons_reused_as_saved_evidence":True,
            "old_hidden_matrix_used":False,"law_semantics":"per-case original stored F64 converted to Fraction and normalized",
            "candidate_own_law_computed":False,"original_core_source_sha256":CORE_SHA,"runtime_guard":guard})
        for ordinal,rec in enumerate(inp.cases):
            budget();cid=rec["case_id"];n=rec["states"];root=rec["root"]
            cost["max_world_states"]=max(cost["max_world_states"],n)
            active={"ordinal":ordinal,"case_id":cid,"phase":"read_saved","law":None,"row":None}
            report=inp.reports[ordinal];detail=inp.details[ordinal]
            need(report["identity"]==detail["case_id"]==cid and report["root"]==detail["root"]==root==0,"complete case identity")
            need(detail["states"]==n and detail["source_group"]==rec["source_group"] and detail["world_index"]==rec["world_index"],"case support/provenance")
            need(set(detail["fixed_channel_comparisons"]["native_final"])=={"belief","logit","mass","bank","terminal_q"}
                and all(x==0 for x in detail["fixed_channel_comparisons"]["native_final"].values()),"original finite non-Q result")
            raw=inp.zobj(rec["world"]["name"])
            need(set(raw)=={"masks","public","raw_laws","root","states"} and len(raw["states"])==len(raw["masks"])==n
                and raw["root"]==root and set(raw["raw_laws"])==set(LAWS),"complete original raw world")
            need(raw["public"]["id"]==rec["public_id"],"original public identity")
            prefix="cases/%03d_%s"%(ordinal,cid)
            out.event({"kind":"CASE_BEGIN","ordinal":ordinal,"case_id":cid,"completed_cases":cost["cases_completed"]})
            actions={};forwards={}
            for arm in ARMS:
                ab=inp.raw("work/scientific/"+prefix+"/"+arm+"_ACTIONS.u8")
                need(len(ab)==n,"complete original action words")
                actions[arm]=list(ab)
                need(all(0<=a<6 and raw["masks"][j][a] for j,a in enumerate(actions[arm])),"saved actions legal")
                name=inp.match_scientific_pin(detail["forward_pins"][arm])
                need(name=="work/scientific/"+prefix+"/"+arm+"_FORWARD.f64le","same forward identity")
                forwards[arm]=inp.raw(name);need(len(forwards[arm])==400*n,"original fifty-word raw layout")
            old_actions,new_actions=(actions[a] for a in ARMS)
            score_pairs={};changed=[]
            for i,(old,new) in enumerate(zip(old_actions,new_actions)):
                cost["saved_action_rows"]+=1
                if old==new:continue
                cost["changed_action_rows"]+=1;changed.append(i);ops.where=[cid,"saved_Q_pair",i]
                def q(arm,a):
                    cost["saved_score_F64_words_decoded"]+=1
                    return f64_word_fraction(forwards[arm][400*i+8*a:400*i+8*a+8],ops)
                old_margin=ops.sub(q("reference_r3",old),q("reference_r3",new))
                new_margin=ops.sub(q("native_final",new),q("native_final",old))
                need(old_margin>=0 and (new>=old or old_margin>0),"saved old pair/tie order")
                need(new_margin>=0 and (old>=new or new_margin>0),"saved new pair/tie order")
                cost["score_pair_margin_rows"]+=1
                score_pairs[i]={"state_id":[cid,i],"old_action":old,"new_action":new,
                    "R3_old_minus_new_score_exact":str(old_margin),"native_new_minus_old_score_exact":str(new_margin),
                    "only_two_original_actions_compared":True,"new_argmax_call":False}
            out.json(prefix+"/SAVED_ACTION_CHANGES_AND_SCORE_PAIRS.json",list(score_pairs.values()))
            del forwards
            root_deltas={}
            for lawname in LAWS:
                budget();active.update(phase="saved_residuals",law=lawname,row=None)
                cost["law_graphs_started"]+=1
                law=prepare_law_observed(raw["raw_laws"][lawname],raw["states"],raw["masks"],cost,ops,cid,lawname)
                values={}
                for arm in ARMS:
                    name=inp.match_scientific_pin(detail["value_pins"][arm+"/"+lawname]);v=inp.rawobj(name)
                    need(set(v)=={"case_id","arm","law","root","values_exact"} and v["case_id"]==cid and v["arm"]==arm
                        and v["law"]==lawname and v["root"]==root and len(v["values_exact"])==n,"same complete saved value vector")
                    vv=[]
                    for i,s in enumerate(v["values_exact"]):
                        ops.where=[cid,lawname,i,arm+"_saved_value"]
                        need(type(s) is str,"exact original rational string")
                        x=ops.value(s);need(str(x)==s,"canonical original Fraction")
                        vv.append(x);cost["saved_value_fraction_parses"]+=1
                    values[arm]=vv
                v0,v1=(values[a] for a in ARMS)
                delta=[];adv=[];e0=[];e1=[];rows=[];negative_ids=[];residual_failures=[]
                signs={"negative":0,"zero":0,"positive":0}
                advantage_signs={"negative":0,"zero":0,"positive":0}
                loss_classes={"local_negative_advantage":0,"downstream_loss_with_nonnegative_advantage":0,"residual_unqualified":0}
                for i in range(n):
                    if i%64==0:budget()
                    active["row"]=i;ops.where=[cid,lawname,i,"Bellman_and_advantage"]
                    cost["saved_Bellman_rows_started"]+=1
                    t0=saved_row(law,old_actions,i,v0,ops);cost["saved_Bellman_residual_rows"]+=1
                    cost["saved_Bellman_rows_started"]+=1
                    t1=saved_row(law,new_actions,i,v1,ops);cost["saved_Bellman_residual_rows"]+=1
                    z0=ops.sub(v0[i],t0);z1=ops.sub(v1[i],t1)
                    dd=ops.sub(v1[i],v0[i]);cost["value_difference_rows"]+=1
                    if old_actions[i]==new_actions[i]:
                        aa=ops.neg(z0)
                    else:
                        cost["changed_advantage_rows_started"]+=1
                        old_under_new=saved_row(law,new_actions,i,v0,ops)
                        cost["changed_action_advantage_rows"]+=1
                        aa=ops.sub(old_under_new,v0[i])
                    delta.append(dd);adv.append(aa);e0.append(z0);e1.append(z1)
                    signs[sign(dd)]+=1;advantage_signs[sign(aa)]+=1
                    if z0!=0 or z1!=0:
                        residual_failures.append({"state_id":[cid,i],"epsilon_old_exact":str(z0),"epsilon_new_exact":str(z1)})
                    if dd<0:
                        negative_ids.append([cid,i])
                        key="local_negative_advantage" if aa<0 else "downstream_loss_with_nonnegative_advantage"
                        loss_classes[key]+=1
                    if dd!=0 or aa!=0 or z0!=0 or z1!=0:
                        downstream=ops.sub(ops.sub(dd,aa),z1)
                        rows.append({"state_id":[cid,i],"tick":raw["states"][i]["tick"],
                            "old_action":old_actions[i],"new_action":new_actions[i],"changed_action":old_actions[i]!=new_actions[i],
                            "value_old_exact":str(v0[i]),"value_new_exact":str(v1[i]),"delta_exact":str(dd),
                            "advantage_exact":str(aa),"epsilon_old_exact":str(z0),"epsilon_new_exact":str(z1),
                            "Pdelta_from_exact_identity_exact":str(downstream),
                            "Pdelta_direct_edge_sum_only_on_witness_path":True,
                            "saved_score_pair":score_pairs.get(i)})
                expected=report["laws"][lawname]["native_final_minus_reference_r3"]
                need(expected["states"]==n and expected["changed_actions"]==len(changed),"same original support/action count")
                need(all(expected[k]==signs[k] for k in signs) and expected["root_delta_exact"]==str(delta[root]),"all saved signs and root value reproduced")
                root_deltas[lawname]=delta[root]
                valid=not residual_failures
                if not valid:
                    residual_laws.append({"case_id":cid,"law":lawname,"failed_rows":len(residual_failures)})
                    loss_classes={"local_negative_advantage":0,"downstream_loss_with_nonnegative_advantage":0,"residual_unqualified":signs["negative"]}
                witness=None
                if delta[root]<0:
                    pair=(cid,lawname);actual_negative.append(pair)
                    need(pair in inp.expected_negative and inp.expected_negative[pair]["saved_root_delta_exact"]==str(delta[root]),"predeclared actual negative member")
                    if valid:
                        witness=negative_path(law,raw["states"],old_actions,new_actions,delta,adv,e0,e1,root,ops,cost,cid,lawname)
                        witnesses.append(witness);cost["negative_root_witnesses"]+=1
                        out.json(prefix+"/"+lawname+"_NEGATIVE_ROOT_WITNESS.json",witness)
                elif (cid,lawname) in inp.expected_negative:
                    raise ValueError("predeclared negative root no longer negative")
                summary={"case_ordinal":ordinal,"case_id":cid,"source_group":rec["source_group"],"cohort":rec["cohort"],
                    "stratum":rec["stratum"],"world_index":rec["world_index"],"law":lawname,"states":n,
                    "changed_actions":len(changed),"value_difference_signs":signs,"advantage_signs":advantage_signs,
                    "loss_classes_after_global_residual_gate":loss_classes,"negative_state_ids":negative_ids,
                    "root_delta_exact":str(delta[root]),"both_all_state_residuals_exact_zero":valid,
                    "negative_root_witness_completed":witness is not None,"saved_prior_rejections_unchanged":True}
                summaries.append(summary)
                out.json(prefix+"/"+lawname+"_SAVED_ROWS.json.gz",{"summary":summary,"nonzero_or_residual_rows":rows,
                    "all_other_rows_have_delta_advantage_and_both_residuals_zero":True,"residual_failures":residual_failures,
                    "complete_occupancy_attribution":False,"candidate_own_law_evaluated":False},True)
                out.event({"kind":"LAW_COMPLETE","case":ordinal,"law":lawname,"residuals_exact":valid,"cost":cost})
                budget()
            ops.where=[cid,"fixed_law_root_sensitivity"]
            sensitivity=ops.sub(root_deltas["learned"],root_deltas["independent"])
            cost["fixed_law_root_sensitivity_rows"]+=1
            case_scope.append({"case_id":cid,"source_group":rec["source_group"],"cohort":rec["cohort"],
                "root_delta_independent_exact":str(root_deltas["independent"]),"root_delta_learned_exact":str(root_deltas["learned"]),
                "learned_minus_independent_root_delta_exact":str(sensitivity),
                "fixed_two_law_sensitivity_only":True,"candidate_own_law_corrections_E0_E1":None,
                "common_own_law_assumed_equal_to_frozen_law":False,"same_actions_or_non_Q_words_imply_zero_own_law_correction":False,
                "original_fixed_channel_differences":detail["fixed_channel_comparisons"]["native_final"],
                "original_historical_R3_differences":detail["historical_R3_differences"]})
            cost["cases_completed"]+=1
            out.event({"kind":"CASE_COMPLETE","case":ordinal,"case_id":cid,"cost":cost,"capacity":ops.snapshot()})
            budget()
        need(cost["cases_completed"]==177 and cost["saved_action_rows"]==76984 and cost["law_graphs_parsed"]==354
            and cost["all_action_edges_validated"]==166956 and cost["saved_value_fraction_parses"]==307936
            and cost["value_difference_rows"]==153968 and cost["saved_Bellman_residual_rows"]==307936 and cost["fixed_law_root_sensitivity_rows"]==177,"complete fixed diagnostic axes")
        need(cost["saved_Bellman_rows_started"]==cost["saved_Bellman_residual_rows"]
            and cost["changed_advantage_rows_started"]==cost["changed_action_advantage_rows"]
            and cost["law_graphs_started"]==cost["law_graphs_parsed"],"all started row operations completed")
        need(cost["changed_action_advantage_rows"]==2*cost["changed_action_rows"]
            and cost["score_pair_margin_rows"]==cost["changed_action_rows"]
            and cost["saved_score_F64_words_decoded"]==4*cost["changed_action_rows"],"exact saved-score/advantage counts")
        need(set(actual_negative)==set(inp.expected_negative) and len(actual_negative)==6,"full predeclared actual negative roots")
        need(not denied,"no forbidden extra process/network/numeric-module attempt")
        if not residual_laws:need(len(witnesses)==cost["negative_root_witnesses"]==6,"all negative witnesses complete")
        out.json("ALL_CASE_LAW_SUMMARIES.json",summaries)
        out.json("FIXED_LAW_SENSITIVITY_AND_SCOPE.json",case_scope)
        out.json("NEGATIVE_ROOT_WITNESSES.json",witnesses)
        out.json("OBSERVED_RATIONAL_CAPACITY.json",ops.snapshot())
        out.json("RESIDUAL_FAILURES.json",residual_laws)
        if "EVENTS.jsonl" in out.streams:out.finish("EVENTS.jsonl")
        result={"schema":"wsp.fixed177.saved-values-causal-diagnostic.result.v1","scientific_key":KEY,
            "status":"COMPLETE_SAVED_DIAGNOSTIC_RESIDUALS_VERIFIED" if not residual_laws else "COMPLETE_SAVED_DIAGNOSTIC_RESIDUALS_FAILED",
            "scientific_completed":True,"all_residual_gates_passed":not residual_laws,"support_cases":177,"support_states":76984,
            "fixed_checkpoints":MODEL_SHA,"cost":cost,"actual_negative_members":[list(x) for x in actual_negative],
            "completed_negative_root_witnesses":len(witnesses),"residual_failed_laws":residual_laws,
            "normalized_rational_capacity":ops.snapshot(),"all_177_prior_outcomes_and_46686_rejections_unchanged":True,
            "Fresh6_read":False,"new_deployment_admission":False,"own_law_E_terms_computed":False,
            "negative_local_advantage_declared_universally_bad_action":False,
            "single_path_used_as_complete_attribution_or_optimal_repair":False,
            "actual_parent_wait4_required":True,"worker_process_cpu_snapshot_seconds":time.process_time(),
            "worker_cpu_increment_seconds":time.process_time()-cpu0,"worker_wall_seconds":time.monotonic()-wall0,
            "runtime_denials_observed":list(denied),"completed_artifacts":list(out.records.values())}
        out.json("RESULT.json",result);return result
    except BaseException as error:
        partial=out.close_open()
        failure={"schema":"wsp.fixed177.saved-values-causal-diagnostic.result.v1","scientific_key":KEY,
            "status":"DIAGNOSTIC_FAILED_PREFIX_RETAINED","scientific_completed":False,"active":active,"cost":cost,
            "error":{"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()},
            "capacity_observed_prefix":ops.snapshot(),"completed_artifacts":list(out.records.values()),
            "partial_closed_streams":partial,"runtime_denials_observed":list(denied),
            "worker_process_cpu_snapshot_seconds":time.process_time(),"worker_cpu_increment_seconds":time.process_time()-cpu0,
            "worker_wall_seconds":time.monotonic()-wall0,"automatic_retry":False,
            "prior_rejections_and_completed177_unchanged":True,"Fresh6_read":False}
        try:
            if not (out.root/"RESULT.json").exists():out.json("RESULT.json",failure)
            else:out.json("FINALIZATION_FAILURE.json",failure)
        except BaseException:
            import sys
            sys.stderr.write(json.dumps({"failure_receipt_not_fully_saved":True,"original_error":str(error),"active":active})+"\n")
        return failure
    finally:
        if inp is not None:inp.close()
        out.close_open()
