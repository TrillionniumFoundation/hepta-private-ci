"""Saved-only fixed conditional backoff; no fit, model, native, exp or log call.
Uses the original Reader callback and create-only freeze callbacks. No new Owner.
"""
from fractions import Fraction
import numpy as np
import pen_pair_critic as critic
from pen_pair_verify import Teacher, Test
from pen_constrained_backoff import (BASELINE, canonical, pin, exact, family,
    decode_scores, choose, gate, select_calibration, admit_test_phase, need)
from pen_backoff_saved_inputs import SavedInputs, metadata, saved_rows

def _errors(classes, labels, choices):
    n=len(choices)
    need(len(classes)==len(labels)==n and all(type(a) is int and 0<=a<3 for a in choices),
         "fixed_menu_choices_and_truth_shape")
    return [[int(int(classes[i,a,j])!=int(labels[i][j])) for j in range(2)]
            for i,a in enumerate(choices)]

def _freeze(callback, value, cap, work, kind, checkpoint):
    raw=canonical(value)
    need(len(raw)<=cap and work[kind+"_freeze_attempts"]==0, "bounded_one_freeze:"+kind)
    checkpoint();work[kind+"_freeze_attempts"]+=1
    observed=callback(raw)
    need(observed==pin(raw), "whole_create_only_freeze_readback:"+kind)
    work[kind+"_freeze_returns"]+=1
    checkpoint()
    return observed

def _old_test_join(parent, checker, work):
    work["old_count_comparisons"]+=256*4*2
    counts=critic.exact_counts(checker.classes,np.asarray(parent["labels"]["exposed_test"],dtype="u1"))
    q=parent["quality"]
    need(counts==q["actual_terminal_counts"] and
         checker.operations.tolist()==q["actual_test_operations"] and
         checker.reference==q["sequential_reference"] and
         [v["selected"] for v in checker.reference]==q["learned_choices"],
         "all_original_saved_test_classes_operations_scores")
    return counts

def _operations(operations, choices, checkpoint, work):
    need(operations.shape==(256,4,15) and len(choices)==256,"fixed_operation_projection")
    support=[]
    for j in range(15):
        checkpoint();d=[]
        for i,a in enumerate(choices):
            need(work["operation_delta_terms"]<3840,"bounded_operation_projection")
            work["operation_delta_terms"]+=1
            d.append(int(operations[i,a,j])-int(operations[i,BASELINE,j]))
        support.append(Fraction(511*sum(d)+256*max(d),512*256))
    return dict(selected_fixed_menu_minus_baseline=support,
        scope="already paid fixed-menu point/head vectors only; no new native backoff execution",
        added_critic_call_upper=256,
        critic_operations_per_pair=[192,192,192,576,576,2],
        extra_controller="one three-way argmin; one exact dyadic margin and threshold comparison",
        native_candidate_execution=None,complete_operation_gate=None,
        complete_physical_cost_passed=None)

def run_saved_backoff(read_saved, freeze_family, freeze_selection, *,
                       input_pins, accepted_reconciliation, checkpoint, work):
    """Root must authenticate exact inputs, qualification, numerical Epoch and the
    original reconciliation before calling. The family is durably frozen BEFORE
    read_saved is ever invoked. Selection is frozen before any test shard read.
    Both freeze callbacks use the caller's existing create-only/readback/fsync writer.
    This function preserves partial work on first failure and never retries.
    """
    need(type(work) is dict and not work and callable(checkpoint) and
         callable(read_saved) and callable(freeze_family) and callable(freeze_selection),
         "fresh_saved_backoff_call")
    work.update(phase="family_freeze",completed=False,first_error=None,inputs={},
        family_freeze_attempts=0,family_freeze_returns=0,
        selection_freeze_attempts=0,selection_freeze_returns=0,
        old_reference_score_attempts=0,old_reference_score_returns=0,
        score_word_decodes=0,controller_choices=0,calibration_gate_calls=0,test_gate_calls=0,
        quality_arithmetic=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),
        teacher_validation=None,test_validation=None,old_count_comparisons=0,
        operation_delta_terms=0,new_fit_calls=0,new_model_calls=0,new_Owner_calls=0,
        new_native_candidate_calls=0,new_exp_calls=0,new_log_calls=0)
    report=dict(schema="hepta.pen-pair.saved-constrained-backoff.v1",
        core_completed=False,status="started",family=None,selection=None,
        calibration=None,test=None,operation_projection=None,
        parent_H_exit_code=1,parent_quality_passed=False,
        calibration_certified_improvement=False,exposed_test_quality_passed=None,
        native_candidate_executed=None,complete_physical_cost_passed=None,
        independent_generalization_passed=None,caller_final_acceptance=None)
    work["report_prefix"]=report
    try:
        frozen_family=family(input_pins["science/critic.bin"],
                             input_pins["data/DATA_RECEIPT.json"]["sha256"])
        report["family"]=_freeze(freeze_family,frozen_family,16384,work,"family",checkpoint)
        work["phase"]="admit_reconciled_originals"
        reader=SavedInputs(input_pins,read_saved,checkpoint,work["inputs"])
        parent=metadata(reader,accepted_reconciliation);reader.data_sha=parent["data_sha"]
        need(parent["fit"]["calibration_baseline"]==BASELINE and
             pin(parent["raw"])==frozen_family["parent_critic"] and
             parent["data_sha"]==frozen_family["data_receipt_sha256"],"family_to_original_inputs")
        report.update(parent_critic=pin(parent["raw"]),fixed_baseline=BASELINE,
            reconciliation=accepted_reconciliation,
            inherited_exp_intervals=parent["quality"]["certified_atoms"],
            inherited_exp_work=parent["result"]["exp_work"],
            original_paid_work=parent["result"]["work_summary"],
            exposure="Original QUALITY and all LABELS bytes already exposed/admitted; selector takes only common-prefix scores. Test shards remain phase-gated.")
        work["phase"]="original_teacher_validation"
        digits=[d for split in ("critic_fit","baseline_calibration")
                for pair in parent["data"][split] for d in pair]
        teacher=Teacher(digits);work["teacher_validation"]=teacher.work
        for row in saved_rows(reader,"teacher",parent["result"],teacher):
            teacher(row)
        features,classes=teacher.arrays()
        work["phase"]="calibration_original_score_identity"
        cal_scores=[];score_records=[]
        old_scores=parent["fit"]["calibration_critic_proposals"]
        need(type(old_scores) is list and len(old_scores)==128,"original_128_calibration_scores")
        for i in range(128):
            checkpoint()
            need(work["old_reference_score_attempts"]<384,"old_score_reference_cap")
            work["old_reference_score_attempts"]+=1
            choice,words=critic.predict_words(parent["raw"],features[512+i].tolist())
            work["old_reference_score_returns"]+=1
            item=dict(pair=i,selected=choice,score_words=words)
            need(item==old_scores[i],"unchanged_parent_calibration_F64_words")
            cal_scores.append(decode_scores(words));work["score_word_decodes"]+=3
            score_records.append(item)
        cal_classes=classes[512:]
        cal_labels=parent["labels"]["baseline_calibration"]
        base_errors=_errors(cal_classes,cal_labels,[BASELINE]*128)
        records=[]
        work["phase"]="fixed_sixteen_calibration_rules"
        for rule in range(16):
            checkpoint()
            choices=[choose(scores,rule) for scores in cal_scores]
            work["controller_choices"]+=128;work["calibration_gate_calls"]+=1
            checked=gate(base_errors,_errors(cal_classes,cal_labels,choices),
                parent["lower"],parent["upper"],checkpoint,work["quality_arithmetic"])
            records.append(dict(rule_id=rule,choices=choices,gate=checked))
        decision=select_calibration(records)
        report["calibration"]=dict(score_records=score_records,rules=records,
            selection=decision,source="saved 128 calibration pairs only")
        selection=dict(schema="hepta.pen-pair.calibration-backoff-selection.v1",
            family=report["family"],critic=pin(parent["raw"]),baseline=BASELINE,
            calibration_result=pin(canonical(report["calibration"])),decision=decision,
            historical_cal_and_test_already_exposed=True)
        work["phase"]="selection_freeze"
        report["selection"]=_freeze(freeze_selection,selection,16384,work,"selection",checkpoint)
        report["calibration_certified_improvement"]=decision["certified_improvement"]
        if not decision["certified_improvement"]:
            need(work["inputs"]["test_rows"]==0 and
                 not any(a["name"].startswith("science/test_") for a in work["inputs"]["attempts"]),
                 "calibration_rejection_reads_no_test_shards")
            report.update(core_completed=True,status="no_certified_calibration_improvement",
                          fallback="unchanged baseline 2; no strict gain claimed")
            work["completed"]=True
            return report
        test_attempts=sum(a["name"].startswith("science/test_") for a in work["inputs"]["attempts"])
        admit_test_phase(decision,family_freeze_returns=work["family_freeze_returns"],
            selection_freeze_returns=work["selection_freeze_returns"],
            test_rows=work["inputs"]["test_rows"],test_read_attempts=test_attempts)
        work["phase"]="original_test_saved_validation"
        checker=Test(parent["data"]["exposed_test"],parent["raw"])
        work["test_validation"]=checker.work
        for row in saved_rows(reader,"test",parent["result"],checker):
            if row["arm"]==3:
                need(work["old_reference_score_attempts"]<384,"old_test_reference_cap")
                work["old_reference_score_attempts"]+=1
            checker(row)
            if row["arm"]==3:work["old_reference_score_returns"]+=1
        _old_test_join(parent,checker,work)
        work["phase"]="one_frozen_rule_exposed_test"
        scores=[]
        for row in checker.reference:
            scores.append(decode_scores(row["score_words"]));work["score_word_decodes"]+=3
        choices=[choose(s,decision["rule_id"]) for s in scores]
        work["controller_choices"]+=256;work["test_gate_calls"]+=1
        labels=parent["labels"]["exposed_test"]
        checked=gate(_errors(checker.classes,labels,[BASELINE]*256),
            _errors(checker.classes,labels,choices),parent["lower"],parent["upper"],
            checkpoint,work["quality_arithmetic"])
        report["test"]=dict(rule_id=decision["rule_id"],choices=choices,gate=checked,
            source="exposed saved test; never used to change the frozen rule",
            new_native_execution=False)
        report["operation_projection"]=_operations(checker.operations,choices,checkpoint,work)
        need(work["old_reference_score_attempts"]==work["old_reference_score_returns"]==384 and
             work["score_word_decodes"]==1152 and work["controller_choices"]==2304 and
             work["calibration_gate_calls"]==16 and work["test_gate_calls"]==1 and
             work["quality_arithmetic"]==dict(vertex_rows=2304,coefficient_terms=6912,error_terms=4608),
             "fixed_full_saved_consumer_work")
        checkpoint()
        report.update(core_completed=True,exposed_test_quality_passed=checked["quality_passed"],
            status="exposed_test_passed" if checked["quality_passed"] else "exposed_test_rejected")
        work["completed"]=True
        return report
    except BaseException as exc:
        work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,message=str(exc)[:2000])
        report["status"]="failed"
        raise
