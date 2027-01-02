"""One saved-field audit. No RNE, path, solver, score or candidate materialization."""
from fractions import Fraction as Q
import hashlib
import arithmetic as A
import domain_reader as D
import saved_custody as C
import shared as S

_STARTED=False
OLD_RUN="wsp-bd719729-primary12-hcsn-fixed-kkt-f32-path-v1"
TAGS=("HCSN_L1","HCSN_L2")

def digest_row(h,name,wire):
    body=S.json_bytes({"name":name,"slack":wire})
    h.update(len(body).to_bytes(8,"big"));h.update(body)

def decode_word(word,a):
    S.need(a.mark("physical_F32_decode_attempted")<=384,"PHYSICAL_DECODE_CAP")
    a.due();S.need(type(word) is int and 0<=word<1<<32,"EXACT_U32_WORD")
    e=(word>>23)&255;m=word&0x7fffff
    S.need(e!=255,"FINITE_F32_REQUIRED")
    n=m if e==0 else (1<<23)+m
    power=-149 if e==0 else e-150
    value=Q(n<<power) if power>=0 else Q(n,1<<(-power))
    if word>>31:value=-value
    a.check(value);a.mark("physical_F32_decode_completed");return value

def decoded(raw,a):
    S.need(type(raw) is bytes and len(raw)==384,"EXACT_2X48_F32_BYTES")
    words=tuple(int.from_bytes(raw[k:k+4],"little") for k in range(0,384,4))
    values=tuple(decode_word(w,a) for w in words)
    return words,values

def original_structure(current,parent,domain_payload,anchor,a):
    cw,cv=decoded(current,a);pw,pv=decoded(parent,a)
    for j in range(48):
        S.need(cv[j]==-cv[48+j] and pv[j]==-pv[48+j],"CENTERED_ORIGINAL_ROWS")
    S.need(all(pv[48*r+j]==0 for r in range(2) for j in range(24,48)),
           "ORIGINAL_PARENT_ZERO_POSTERIOR")
    old=tuple(domain_payload["domain"]["original_old24_words"])
    S.need(cw[:24]+cw[48:72]==old,"ORIGINAL_48_WORDS_MATCH_SAVED_DOMAIN")
    halves=[];effective=[]
    for j in range(12):
        positions=(24+2*j,25+2*j,72+2*j,73+2*j)
        t=cv[positions[2]]
        S.need(t>=0 and tuple(cv[k] for k in positions)==(-t,t,t,-t),
               "ORIGINAL_POSTERIOR_FOUR_WORD_TEMPLATE")
        halves.append(cw[positions[2]]&0x7fffffff)
        effective.append(a.mul(Q(2),t,"effective"))
    S.need(tuple(effective)==anchor,"ORIGINAL_ANCHOR_FROM_ACTUAL_F32_WORDS")
    a.mark("original_structure_completed")
    return {"words":cw,"half_words":tuple(halves),"old48":old}

def saved_field_structure(raw,current,state,a):
    a.mark("saved_field_structure_attempted")
    words,values=decoded(raw,a)
    S.need(raw[:96]==current[:96] and raw[192:288]==current[192:288],
           "OLD_48_WORDS_BIT_EQUAL")
    for j in range(48):S.need(values[j]==-values[48+j],"CENTERED_SAVED_FIELD")
    half_words=[];point=[];allowed=set()
    for j in range(12):
        positions=(24+2*j,25+2*j,72+2*j,73+2*j)
        t=values[positions[2]];w=words[positions[2]]&0x7fffffff
        S.need(t>=0 and tuple(values[k] for k in positions)==(-t,t,t,-t),
               "SAVED_POSTERIOR_FOUR_WORD_TEMPLATE")
        if w==state["half_words"][j]:
            S.need(tuple(words[k] for k in positions)==tuple(state["words"][k] for k in positions),
                   "UNCHANGED_MAGNITUDE_PRESERVES_ALL_ZERO_SIGNS_AND_WORDS")
        else:
            S.need(tuple(words[k] for k in positions)==(w|0x80000000,w,w,w|0x80000000),
                   "CHANGED_MAGNITUDE_CANONICAL_FOUR_WORDS")
            allowed.update(positions)
        half_words.append(w);point.append(a.mul(Q(2),t,"effective"))
    changed=[j for j in range(96) if words[j]!=state["words"][j]]
    S.need(set(changed)<=allowed,"FIXED_POSTERIOR_WRITE_SET")
    a.mark("saved_field_structure_completed")
    return tuple(point),{"half_words":half_words,"changed_word_indices":changed,
                         "changed_words":len(changed),"old48_words_bit_equal":True,
                         "centered_and_four_word_template":True,
                         "new_payload_materialized":False}

def history(inputs,a,save):
    failure=S.parse_json(inputs["failed_result"])
    terminal=S.parse_json(inputs["failed_worker"])
    outer=S.parse_json(inputs["failed_outer"])
    S.need(failure.get("schema")=="hepta.primary12-hcsn.f32-path.failure.v1" and
           failure.get("execution_id")==OLD_RUN and failure.get("exception_type")=="ValueError" and
           failure.get("message")=="RUNTIME_AFTER_UNCHANGED","PINNED_ORIGINAL_FAILURE")
    S.need(terminal.get("schema")=="hepta.primary12-hcsn.f32-path.worker-terminal.v1" and
           terminal.get("execution_id")==OLD_RUN and terminal.get("mode")=="science" and
           type(terminal.get("intended_exit_code")) is int and terminal["intended_exit_code"]==1,
           "ORIGINAL_WORKER_EXIT_ONE")
    S.need(outer.get("schema")=="hepta.primary12-hcsn.f32-path.outer-observation.v1" and
           outer.get("execution_id")==OLD_RUN and outer.get("mode")=="science" and
           outer.get("returncode")==1 and outer.get("child_reaped") is True and
           outer.get("success_before_archive") is False and
           outer.get("source_freeze_sha256")==S.sha(inputs["failed_source_freeze"]),
           "ORIGINAL_OUTER_FAILURE_CHAIN")
    lines=inputs["failed_trial_records"].splitlines(keepends=True)
    S.need(len(lines)==25,"ORIGINAL_FAILED_25_RECORDS")
    previous="0"*64;tau1=[];accepted={}
    for ordinal,line in enumerate(lines,1):
        a.due();S.need(line.endswith(b"\n") and len(line)<=65536,"ORIGINAL_TRIAL_LINE")
        r=S.parse_json(line)
        S.need(r.get("schema")=="hepta.primary12-hcsn.f32-path.event.v1" and
               r.get("execution_id")==OLD_RUN and type(r.get("ordinal")) is int and
               r["ordinal"]==ordinal and r.get("previous_record_sha256")==previous,
               "ORIGINAL_FAILED_JOURNAL_CHAIN")
        previous=S.sha(line);p=r["payload"]
        if r["event"]=="TRIAL_RETURN":
            index=p.get("target_index")
            S.need(type(index) is int and index in (0,1) and p.get("objective_label")==D.KINDS[index],
                   "ORIGINAL_TRIAL_TARGET_ID")
            if p.get("trial_index")==0:
                S.need(p.get("tau")=={"numerator":1,"denominator":1} and
                       p.get("all379_pass") is False,"ORIGINAL_TAU1_REJECTION")
                tau1.append({"target_index":index,"ordinal":ordinal,"line":line,"payload":p})
            elif p.get("trial_index")==1:
                S.need(index not in accepted and p.get("tau")=={"numerator":1,"denominator":2} and
                       p.get("all379_pass") is True,"ORIGINAL_TAU_HALF_ACCEPTED")
                accepted[index]=p
            else:raise ValueError("UNEXPECTED_ORIGINAL_TRIAL")
        if ordinal==25:
            S.need(r["event"]=="FAILURE" and p==failure,"FINAL_ORIGINAL_FAILURE_RECORD")
    S.need(previous==terminal["journal"]["last_record_sha256"] and
           terminal["journal"]["records_fsynced"]==25 and
           terminal["journal"]["bytes_fsynced"]==len(inputs["failed_trial_records"]) and
           [x["target_index"] for x in tau1]==[0,1] and set(accepted)=={0,1},
           "ORIGINAL_HISTORY_CLOSURE")
    copied=save("ORIGINAL_TAU1_RETURNS.private.jsonl",b"".join(x["line"] for x in tau1))
    save("ORIGINAL_FAILED_TRIAL_RECORDS.private.jsonl",inputs["failed_trial_records"])
    a.mark("original_failed_journal_records_checked",25)
    return accepted,{"original_execution_status":"FAILED","original_failed_run_upgraded":False,
        "original_failure":S.descriptor(inputs["failed_result"]),
        "original_worker_terminal":S.descriptor(inputs["failed_worker"]),
        "original_outer_observation":S.descriptor(inputs["failed_outer"]),
        "old_tau1_records":copied,
        "old_tau1":[{"target_index":x["target_index"],"ordinal":x["ordinal"],
                    "original_line":S.descriptor(x["line"]),
                    "saved_failed_row_indices":x["payload"]["failed_row_indices"],
                    "saved_parent_budget_slack":x["payload"]["original_parent_budget_slack"],
                    "saved_slack_sequence_sha256":x["payload"]["slack_sequence_sha256"]}
                   for x in tau1],
        "old_tau1_arithmetic_recomputed":False,
        "old_tau1_all_row_slacks_were_saved":False,
        "historical_runtime_after_available":False,
        "cp437_is_reproducible_omission_not_proven_complete_historical_cause":True}

def check_anchor(rows,anchor,saved,a,journal,save):
    journal.emit("ANCHOR_379_INTENT",{"rows":379,"source":"original saved domain ordinal53"})
    h=hashlib.sha256();zeros=[];budget=None
    S.need(set(saved)=={row[0] for row in rows},"ALL_ANCHOR_SLACK_NAMES")
    for i,row in enumerate(rows):
        value=a.row(row,anchor,"anchor");wire=A.qwire(value)
        a.mark("slack_sign_tests_completed")
        if wire!=saved[row[0]] or value<0:
            d=save("ANCHOR_ROW_MISMATCH.private.json",S.json_bytes({
                "index":i,"row":row[0],"actual":wire,"saved":saved[row[0]],
                "nonnegative":value>=0}))
            journal.emit("ANCHOR_ROW_MISMATCH",d)
            raise ValueError("ANCHOR_SAVED_SLACK_OR_NONNEGATIVE_MISMATCH")
        if value==0:zeros.append(i)
        if i==12:budget=value
        digest_row(h,row[0],wire)
    report={"all379_pass":True,"all379_saved_slacks_equal":True,
            "zero_slack_indices":zeros,"slack_sequence_sha256":h.hexdigest(),
            "original_parent_budget_slack":A.qwire(budget)}
    journal.emit("ANCHOR_379_RETURN",report);return report,budget

def verify_rows(index,rows,point,raw,structure,inputs,accepted,a,journal,save):
    tag=TAGS[index];suffix="l1" if index==0 else "l2"
    physical=S.parse_json(inputs["physical_"+suffix])
    selection=S.parse_json(inputs["selection_"+suffix])
    S.need(physical.get("schema")=="hepta.primary12-hcsn.f32-path.physical-check.v1" and
           physical.get("all379_rows_pass") is True and
           physical.get("old48_words_bit_equal") is True and
           physical.get("payload_bytes")==384 and physical.get("payload_sha256")==S.sha(raw) and
           physical.get("actual_F64_consumer_checked") is False and
           physical.get("quality_or_NDU_improvement_claimed") is False,"SAVED_PHYSICAL_REPORT_IDENTITY")
    S.need(physical.get("physical_changed_word_indices")==structure["changed_word_indices"] and
           physical.get("physical_changed_words")==structure["changed_words"] and
           physical.get("changed_half_words")==structure["changed_effective_coefficients"],
           "PHYSICAL_WORD_CHANGES_MATCH")
    S.need(selection.get("target_index")==index and selection.get("objective_label")==D.KINDS[index] and
           selection.get("status")=="F32_FIXED_PATH_FEASIBLE_CHANGED" and
           selection.get("independent_all379_pass") is True and
           selection.get("old48_words_bit_equal") is True and
           selection.get("actual_F64_consumer_checked") is False and
           selection.get("quality_or_NDU_improvement_claimed") is False and
           selection.get("discrete_global_optimality_claimed") is False and
           selection.get("new_objective_computed") is False and
           selection.get("selected_trial")==accepted,"SAVED_SELECTION_RECORD_ONLY")
    selected=selection["selected_trial"]
    S.need(selected.get("half_words")==structure["half_words"] and
           selected.get("effective_coefficients")==[A.qwire(x) for x in point] and
           selected.get("physical_changed_words")==structure["changed_words"] and
           selected.get("changed_effective_coefficients")==structure["changed_effective_coefficients"] and
           selected.get("payload_sha256")==S.sha(raw),"SAVED_SELECTED_PHYSICAL_POINT")
    named={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]} for x in selection["files"]}
    S.need(named.get(tag+".f32le")==S.descriptor(raw) and
           named.get(tag+".PHYSICAL_CHECK.private.json")==S.descriptor(inputs["physical_"+suffix]),
           "SELECTION_BOUND_TWO_CONSUMED_FILES")
    prior=physical.get("rows")
    S.need(type(prior) is list and len(prior)==379,"ALL379_PRIOR_PHYSICAL_ROWS")
    journal.emit("SAVED_FIELD_379_INTENT",{"target_index":index,"payload":S.descriptor(raw),
                 "row_order":"forward; original physical checker used reverse accumulation"})
    h=hashlib.sha256();comparisons=[];budget=None
    for i,row in enumerate(rows):
        value=a.row(row,point,"saved_field");wire=A.qwire(value);p=prior[i]
        a.mark("slack_sign_tests_completed")
        good=(type(p) is dict and set(p)=={"name","nonnegative","slack"} and
              p["name"]==row[0] and p["nonnegative"] is True and p["slack"]==wire and value>=0)
        if not good:
            d=save(tag+".ROW_MISMATCH.private.json",S.json_bytes({
                 "index":i,"name":row[0],"actual":wire,"saved":p,"actual_nonnegative":value>=0}))
            journal.emit("SAVED_FIELD_ROW_MISMATCH",{"target_index":index,"evidence":d})
            raise ValueError("SAVED_PHYSICAL_ROW_MISMATCH_OR_NEGATIVE")
        comparisons.append({"index":i,"name":row[0],"slack":wire,"nonnegative":True,
                            "saved_physical_slack_exact_match":True})
        if i==12:budget=value
        digest_row(h,row[0],wire)
    S.need(selected.get("slack_sequence_sha256")==h.hexdigest() and
           selected.get("original_parent_budget_slack")==A.qwire(budget) and
           selected.get("rows_completed")==379 and selected.get("failed_row_indices")==[],
           "SAVED_TRIAL_ALL379_DIGEST_AND_BUDGET")
    evidence=save(tag+".INDEPENDENT_379.private.json",S.json_bytes({
        "schema":"hepta.primary12-hcsn.saved-fields-verifier.rows.v1",
        "execution_id":S.RUN,"payload":S.descriptor(raw),"saved_report":S.descriptor(inputs["physical_"+suffix]),
        "rows":comparisons,"row_partition":{"nonnegative":12,"parent_budget":1,"protected_TRAIN":354,"finite_hull":12},
        "all379_pass":True,"original_failed_run_upgraded":False}))
    report={"target_index":index,"label":tag,"payload":S.descriptor(raw),**structure,
            "all379_pass":True,"all379_saved_physical_slacks_equal":True,
            "saved_selected_tau":{"numerator":1,"denominator":2},
            "slack_sequence_sha256":h.hexdigest(),"rows_evidence":evidence,
            "original_parent_budget_slack":A.qwire(budget),
            "saved_npy_npz_files_checked":False,"RNE_or_path_called":False}
    journal.emit("SAVED_FIELD_379_RETURN",report)
    a.mark("saved_fields_verified");return report,budget

def objective_readout(label,point,cost,hessian,old_cost,a):
    S.need(a.mark("fixed_objective_readout_attempted")<=3,"ONLY_THREE_FIXED_OBJECTS")
    linear=Q(0);quadratic_sum=Q(0);terms=[]
    for j in range(12):
        a.due()
        t=a.mul(cost[j],point[j],"objective")
        square=a.mul(point[j],point[j],"objective")
        weighted=a.mul(hessian[j],square,"objective")
        linear=a.add(linear,t,"objective")
        quadratic_sum=a.add(quadratic_sum,weighted,"objective")
        terms.append({"coordinate":j,"a":A.qwire(point[j]),
                      "cost":A.qwire(cost[j]),"H":A.qwire(hessian[j]),
                      "linear_term":A.qwire(t),"a_squared":A.qwire(square),
                      "unhalved_quadratic_term":A.qwire(weighted)})
    half=a.div(quadratic_sum,Q(2),"objective")
    physical=a.mul(Q(2),half,"objective_scale")
    total=a.add(old_cost,linear,"parent_budget_readout")
    slack=a.sub(Q(4),total,"parent_budget_readout")
    report={"label":label,"terms":terms,"posterior_linear_L1":A.qwire(linear),
            "half_aT_H_a":A.qwire(half),"physical_posterior_squared":A.qwire(physical),
            "original_old_part_L1":A.qwire(old_cost),"original_parent_total_L1":A.qwire(total),
            "original_parent_budget_slack":A.qwire(slack),
            "same_saved_domain_weights":True,"actual_RMS_reconstructed_from_TRAIN":False,
            "objective_units":"half_aT_H_a is original QP objective; physical posterior squared is twice it"}
    a.mark("fixed_objective_readout_completed")
    return report,(linear,half,physical),slack

def objective_difference(label,value,anchor,a):
    names=("posterior_linear_L1","half_aT_H_a","physical_posterior_squared")
    diffs={};relations={}
    for name,x,y in zip(names,value,anchor):
        d=a.sub(x,y,"objective_difference")
        diffs[name]=A.qwire(d)
        relations[name]="LOWER" if d<0 else ("EQUAL" if d==0 else "HIGHER")
    return {"label":label,"candidate_minus_anchor":diffs,"exact_relation":relations,
            "used_for_candidate_selection":False,"optimality_or_quality_claimed":False}

def run(inputs,a,journal,save):
    global _STARTED
    S.need(_STARTED is False,"NO_VERIFIER_REENTRY");_STARTED=True
    a.mark("saved_fields_audit_attempted")
    accepted,historical=history(inputs,a,save)
    save("ORIGINAL_FAILURE_SCOPE.private.json",S.json_bytes(historical))
    journal.emit("SAVED_INPUT_CUSTODY_INTENT",{"original_failed_run_preserved":True})
    a.mark("saved_custody_attempted")
    records,custody=C.read_saved_archive(inputs["original_archive"],a.due)
    a.mark("saved_custody_completed")
    rows,anchor,cost,hessian,old_cost=D.load_domain(records,a)
    tables=D.saved_slacks(inputs,a)
    current,parent=D.physical_fields(inputs["original_archive"],a)
    domain_payload=D.record_at(records,53,"HCSN_DOMAIN")
    state=original_structure(current,parent,domain_payload,anchor,a)
    S.need(a.counts.get("rational_input_completed")==4964,"FIXED4964_DOMAIN_RATIONALS")
    S.need(a.counts.get("selected_member_CRC_reads_completed")==5 and
           a.counts.get("NPY_header_literal_parses_completed")==2,"SELECTED_BYTE_READ_COUNTS")
    save("BYTE_CUSTODY.json",S.json_bytes(custody))
    layout={"schema":"hepta.primary12-hcsn.saved-fields-verifier.domain-layout.v1",
            "execution_id":S.RUN,
            "rows":[{"index":i,"name":r[0]} for i,r in enumerate(rows)],
            "protected_TRAIN_metadata":domain_payload["source_rows"],
            "partition":{"nonnegative":12,"parent_budget":1,"protected_TRAIN":354,"finite_hull":12},
            "original_old48_words":list(state["old48"]),
            "current_payload":S.descriptor(current),"parent_payload":S.descriptor(parent),
            "full_coefficients_source":"pinned original journal HCSN_DOMAIN ordinal53; unchanged",
            "actual_RMS_and_TRAIN_features_reconstructed":False}
    save("DOMAIN_LAYOUT.private.json",S.json_bytes(layout))
    journal.emit("SAVED_INPUT_CUSTODY_RETURN",{"domain_rationals":4964,"rows":379,
                 "parent_current_F32_words":192,"saved_audit_chain_records":1186,
                 "raw_TRAIN_features_labels_decoded":False})
    anchor_report,anchor_budget=check_anchor(rows,anchor,tables["ANCHOR"],a,journal,save)
    save("ANCHOR_CHECK.private.json",S.json_bytes(anchor_report))
    journal.emit("FIXED_OBJECTIVE_READOUT_INTENT",{"label":"ORIGINAL_CURRENT_ANCHOR","selection":False})
    anchor_objective,anchor_values,anchor_objective_budget=objective_readout(
        "ORIGINAL_CURRENT_ANCHOR",anchor,cost,hessian,old_cost,a)
    S.need(anchor_objective_budget==anchor_budget,"ANCHOR_OBJECTIVE_BUDGET_IDENTITY")
    journal.emit("FIXED_OBJECTIVE_READOUT_RETURN",{
        "label":"ORIGINAL_CURRENT_ANCHOR","posterior_linear_L1":anchor_objective["posterior_linear_L1"],
        "half_aT_H_a":anchor_objective["half_aT_H_a"]})
    objective_reports=[anchor_objective];outcomes=[];differences=[]
    for index,suffix in enumerate(("l1","l2")):
        a.due();raw=inputs["field_"+suffix]
        point,structure=saved_field_structure(raw,current,state,a)
        structure["changed_effective_coefficients"]=sum(x!=y for x,y in zip(point,anchor))
        S.need(structure["changed_effective_coefficients"]==len([
               j for j,w in enumerate(structure["half_words"]) if w!=state["half_words"][j]]),
               "CHANGED_HALVES_AND_EXACT_EFFECTIVE_COORDINATES")
        report,budget=verify_rows(index,rows,point,raw,structure,inputs,accepted[index],a,journal,save)
        journal.emit("FIXED_OBJECTIVE_READOUT_INTENT",{"label":TAGS[index],"selection":False})
        objective,values,objective_budget=objective_readout(
            TAGS[index],point,cost,hessian,old_cost,a)
        S.need(objective_budget==budget,"FIXED_FIELD_OBJECTIVE_BUDGET_IDENTITY")
        objective_reports.append(objective)
        difference=objective_difference(TAGS[index],values,anchor_values,a)
        differences.append(difference);report["objective_comparison_to_anchor"]=difference
        journal.emit("FIXED_OBJECTIVE_READOUT_RETURN",{
            "label":TAGS[index],"posterior_linear_L1":objective["posterior_linear_L1"],
            "half_aT_H_a":objective["half_aT_H_a"],"comparison":difference})
        outcomes.append(report)
    objective_file=save("FIXED_OBJECTIVE_READOUTS.private.json",S.json_bytes({
        "schema":"hepta.primary12-hcsn.saved-fields-verifier.fixed-objectives.v1",
        "execution_id":S.RUN,"fixed_objects":objective_reports,"differences_to_anchor":differences,
        "per_object_each_declared_objective_computed_once":True,
        "parent_total_includes_original_old_cost":True,
        "units_from_original_source":"cost=rms_even+rms_odd; H=(rms_even^2+rms_odd^2)/2",
        "physical_squared_equals_twice_half_objective":True,
        "original_source_blob":"4e4436e3fc6d43cd90cf13d5e58c44da827592e9",
        "fresh_actual_RMS_reconstruction":False,"candidate_reselection":False,
        "new_optimality_quality_NDU_or_consumer_claim":False}))
    expected={"rational_input_attempted":4964,"rational_input_completed":4964,
              "rows_attempted":1137,"rows_completed":1137,"anchor_rows_completed":379,
              "saved_field_rows_completed":758,"row_mul_completed":13644,"row_add_completed":14781,
              "physical_F32_decode_attempted":384,"physical_F32_decode_completed":384,
              "effective_mul_completed":36,"slack_sign_tests_completed":1137,
              "fixed_objective_readout_attempted":3,"fixed_objective_readout_completed":3,
              "objective_mul_completed":108,"objective_add_completed":72,"objective_div_completed":3,
              "objective_scale_mul_completed":3,"objective_difference_sub_completed":6,
              "parent_budget_readout_add_completed":3,"parent_budget_readout_sub_completed":3,
              "saved_fields_verified":2,"saved_audit_chain_records":1186,
              "original_failed_journal_records_checked":25}
    S.need(all(a.counts.get(k)==v for k,v in expected.items()),"COMPLETE_FIXED_AUDIT_COUNTS")
    for name in ("RNE_attempted","trials_attempted","solver_calls","consumer_calls"):
        S.need(a.counts.get(name,0)==0,"FORBIDDEN_TARGET_CALL_COUNT")
    a.mark("saved_fields_audit_completed")
    return {"schema":"hepta.primary12-hcsn.saved-fields-verifier.result.v1","execution_id":S.RUN,
            "status":"COMPLETED_INDEPENDENT_SAVED_FIELD_VERIFICATION",
            "outcomes":outcomes,"anchor_check":anchor_report,"fixed_objective_readouts":objective_file,
            "objective_differences_to_anchor":differences,"historical_scope":historical,
            "domain_rows_per_fixed_object":379,"protected_TRAIN_rows":354,
            "exact_row_checks":1137,"parent_budget":4,
            "domain_coefficients_reconstructed_from_raw_TRAIN":False,
            "actual_RMS_reconstructed":False,"original_failed_run_upgraded":False,
            "old_tau1_all_row_slacks_reconstructed":False,
            "new_candidates":0,"RNE":0,"path_search":0,"solver_KKT_domain_builder":0,
            "C_score_model_forward_gradient":0,"task_RNG":0,"SDK_VM_native":0,
            "quality_or_NDU_improvement_claimed":False,"production_adoption_admitted":False,
            "outside_exit_required":True}
