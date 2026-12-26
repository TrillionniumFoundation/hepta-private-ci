"""One saved-state readout/risk proposal. Uses the original pinned reader, Teacher,
Test, same-mu interval gate, and caller's create-only/fsync/full-readback writer.
No generator, child process, native Owner, exp, log, RNG, or automatic replay.
"""
from fractions import Fraction
import numpy as np
import pen_pair_critic as old_critic
from pen_pair_verify import Teacher, Test
from pen_backoff_saved_inputs import SavedInputs, metadata, saved_rows
from pen_constrained_backoff import canonical, pin, gate
from pen_backoff_saved import _errors, _old_test_join
import pen_stop_readout as core

need = core.need
OUTPUT_CAPS = {"FAMILY.json":16384, "HEADS.bin":core.HEAD_BYTES,
    "RISK.bin":core.RISK_BYTES, "FIT.json":1048576, "CALIBRATION.json":1048576,
    "SELECTION.json":16384, "TEST.json":2*1048576}

def family(input_pins):
    return dict(schema="hepta.pen-pair.stop-readout-family.v1",
        contract_sha256=core.CONTRACT_SHA,model_sha256=core.MODEL_SHA,
        source_data=input_pins["data/DATA_RECEIPT.json"],
        parent_critic=input_pins["science/critic.bin"],
        decoder_fit_pair_range=[0,256],risk_fit_pair_range=[256,512],
        original_fit_pairs=512,calibration_pairs=128,exposed_test_pairs=256,
        stops=core.STOPS,menu=core.MENU,lambda_value=1,intercept_penalized=False,
        decoder_features="F32(sum/8) and last, then binary64 normalization; 48 coordinates",
        critic_features="original observed common4 pair words, width 192",
        critic_targets="three actions times joint moment/left error/right error",
        head_retrain_after_freeze=False,candidates=1,
        policy="clip estimates; both risks <= new-head baseline action 2 estimates; min moment, low-index tie",
        acceptance_reference="original saved head, calibration-frozen static action 2",
        gate="same mu epsilon=1/512; strict moment improvement and both error supports <=0",
        calibration_adjustment=False,test_training=False,
        cal_static_diagnostics_do_not_change_adoption=True,
        prediction_profile="F64 separate multiply/add; not original F32 FMA head",
        native_candidate_executed=None,complete_physical_cost_passed=None,
        historical_cal_test_exposed=True,independent_generalization_passed=None)

def _write(write_once,name,value,work,checkpoint,binary=False):
    need(name in OUTPUT_CAPS and not any(x["name"]==name for x in work["writes"]),
         "one_fixed_create_only_output")
    raw=value if binary else canonical(value)
    need(type(raw) is bytes and 0<len(raw)<=OUTPUT_CAPS[name],"bounded_readout_output:"+name)
    item=dict(name=name,pin=pin(raw),returned=False)
    checkpoint();work["writes"].append(item)
    observed=write_once(name,raw,OUTPUT_CAPS[name])
    need(observed==item["pin"],"complete_fsync_readback_output:"+name)
    item["returned"]=True;checkpoint()
    return item["pin"]

class StateTeacher:
    def __init__(self,inputs):
        self.base=Teacher(inputs);self.work=self.base.work
        self.states=np.empty((1280,3,48),dtype="<u4")
        self.operations=np.empty((1280,3,15),dtype="<u8")
    def __call__(self,row):
        self.base(row);i=row["index"]
        for a,saved in enumerate(row["receipt"]["completed"]):
            state=saved["final_view"]["state"]
            self.states[i,a]=state["sum"]+state["last"]
            self.operations[i,a]=saved["final_view"]["used"]
    def arrays(self):
        features,classes=self.base.arrays()
        return features,classes,self.states,self.operations

class StateTest:
    def __init__(self,inputs,critic):
        self.base=Test(inputs,critic);self.work=self.base.work
        self.states=np.empty((512,3,48),dtype="<u4")
        self.common=np.empty((256,192),dtype="<u4")
        self.seen=np.zeros((512,3),dtype="u1")
    def __call__(self,row):
        self.base(row);i,a=row["index"],row["arm"]
        if a>=3:return
        self.common[i]=row["receipt"]["common_words"]
        for side,stop_index in enumerate(core.STOP_INDEX[a]):
            digit=2*i+side
            need(self.seen[digit,stop_index]==0,"one_saved_state_per_digit_and_stop")
            state=row["receipt"]["latest"]["children"][side]["state"]
            self.states[digit,stop_index]=state["sum"]+state["last"]
            self.seen[digit,stop_index]=1
    def complete(self):
        need(self.work["rows"]==1024 and bool((self.seen==1).all()),
             "all_static_saved_stop_states")

def _decode(heads,states,phase,checkpoint,work):
    need(type(states) is np.ndarray and states.ndim==3 and
         states.shape[1:]==(3,48) and states.dtype==np.dtype("<u4") and
         states.shape[0] in (256,512),"fixed_saved_stop_state_slice")
    classes=np.empty((len(states),3),dtype="u1");records=[]
    work["head_output_prefix"]=dict(phase=phase,records=records,completed=False)
    for i in range(len(states)):
        checkpoint()
        for a,stop in enumerate(core.STOPS):
            selected,words=heads.predict(stop,states[i,a].tolist(),work["arithmetic"])
            classes[i,a]=selected
            records.append(dict(digit=i,stop=stop,selected=selected,score_words=words))
    work["head_output_prefix"]["completed"]=True
    return core.paired_classes(classes),records

def _risk_records(risk,common,checkpoint,work):
    need(common.shape in ((128,192),(256,192)) and common.dtype==np.dtype("<u4"),
         "fixed_calibration_or_test_common_states")
    records=[]
    work["risk_output_prefix"]=dict(records=records,completed=False)
    for i in range(len(common)):
        checkpoint();record=risk.predict(common[i].tolist(),work["arithmetic"])
        records.append(dict(pair=i,**record))
    work["risk_output_prefix"]["completed"]=True
    return records

def _project_ops(operations,choices,checkpoint,work):
    n=len(choices)
    need(operations.shape==(n,3,15) and n in (128,256),"original_selected_operation_shape")
    support=[]
    for j in range(15):
        checkpoint()
        need(work["original_operation_delta_terms"]+n<=5760,
             "bounded_original_operation_projection")
        work["original_operation_delta_terms"]+=n
        d=[int(operations[i,a,j])-int(operations[i,2,j]) for i,a in enumerate(choices)]
        support.append(Fraction(511*sum(d)+n*max(d),512*n))
    return dict(original_point_and_old_paid_head_same_mu_delta=support,
        post_paid_new_decoder_per_pair=dict(F32_divisions=48,F32_to_F64=96,
            F64_subtractions=96,F64_divisions=96,F64_multiplies=960,
            F64_additions=960,class_comparisons=18),
        new_risk_per_pair=dict(F32_to_F64=192,F64_subtractions=192,F64_divisions=192,
            F64_multiplies=1728,F64_additions=1728,
            controller_clip_bound_checks=18,controller_risk_comparisons=6,
            controller_moment_comparisons_upper=2),
        model_load_bytes=dict(new_heads=core.HEAD_BYTES,new_risk=core.RISK_BYTES),
        loading_frequency=None,native_candidate_execution=None,
        complete_operation_gate=None,physical_price=None,
        scope="old native operation vector plus separate new arithmetic; no omitted old decoder or free restore")

def _teacher_pair_operations(digit_operations):
    need(digit_operations.shape==(256,3,15),"fixed_calibration_digit_operations")
    paired=digit_operations.reshape(128,2,3,15)
    out=np.empty((128,3,15),dtype="<u8")
    for a,(left,right) in enumerate(core.STOP_INDEX):
        out[:,a]=paired[:,0,left]+paired[:,1,right]
    return out

def admit_saved_test(decision,writes,input_work):
    need(type(decision) is dict and decision.get("adopted") is True and
         type(writes) is list and type(input_work) is dict and
         input_work.get("test_rows")==0 and
         not any(x["name"].startswith("science/test_") for x in input_work["attempts"]) and
         all(sum(x["name"]==name and x["returned"] is True for x in writes)==1
             for name in ("FAMILY.json","HEADS.bin","RISK.bin","FIT.json",
                          "CALIBRATION.json","SELECTION.json")),
         "frozen_sole_candidate_before_first_test_read")
    return True

def run_saved_stop_readout(read_saved,write_once,*,input_pins,accepted_reconciliation,
                           checkpoint,work):
    need(type(work) is dict and not work and callable(read_saved) and
         callable(write_once) and callable(checkpoint),"fresh_saved_readout")
    work.update(phase="family_freeze",completed=False,first_error=None,writes=[],inputs={},
        arithmetic=core.fresh_work(),head_fit={},risk_fit={},head_output_prefix=None,
        risk_output_prefix=None,teacher_validation=None,test_validation=None,
        quality_arithmetic=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),
        calibration_gate_calls=0,test_gate_calls=0,old_count_comparisons=0,
        original_operation_delta_terms=0,new_model_calls=0,new_Owner_calls=0,
        new_native_candidate_calls=0,new_exp_calls=0,new_log_calls=0,
        old_sequential_critic_references=0)
    report=dict(schema="hepta.pen-pair.saved-stop-readout.v1",core_completed=False,
        status="started",family=None,heads=None,risk=None,fit=None,calibration=None,
        selection=None,test=None,parent_H_exit_code=1,parent_quality_passed=False,
        calibration_certified_improvement=False,exposed_test_quality_passed=None,
        native_candidate_executed=None,complete_physical_cost_passed=None,
        independent_generalization_passed=None,caller_final_acceptance=None)
    work["report_prefix"]=report
    try:
        report["family"]=_write(write_once,"FAMILY.json",family(input_pins),work,checkpoint)
        work["phase"]="original_admission"
        reader=SavedInputs(input_pins,read_saved,checkpoint,work["inputs"])
        parent=metadata(reader,accepted_reconciliation);reader.data_sha=parent["data_sha"]
        report.update(reconciliation=accepted_reconciliation,
            parent_critic=pin(parent["raw"]),data_receipt_sha256=parent["data_sha"],
            inherited_exp_intervals=parent["quality"]["certified_atoms"],
            inherited_exp_work=parent["result"]["exp_work"],
            original_paid_work=parent["result"]["work_summary"],
            exposure="Original LABELS/QUALITY and official test previously exposed; fit APIs receive only fixed disjoint fit slices.")
        work["phase"]="complete_original_teacher_stream"
        digits=[digit for split in ("critic_fit","baseline_calibration")
                for pair in parent["data"][split] for digit in pair]
        teacher=StateTeacher(digits);work["teacher_validation"]=teacher.work
        for row in saved_rows(reader,"teacher",parent["result"],teacher):teacher(row)
        common,old_classes,states,operations=teacher.arrays()
        fit_labels=np.asarray(parent["labels"]["critic_fit"],dtype="u1")
        work["phase"]="three_heads_fit_first_256_pairs"
        raw_heads,head_report=core.fit_heads(
            states[:512].copy(order="C"),fit_labels.reshape(1024)[:512].copy(order="C"),
            parent["data_sha"],checkpoint,work["arithmetic"],work["head_fit"])
        report["heads"]=_write(write_once,"HEADS.bin",raw_heads,work,checkpoint,binary=True)
        heads=core.StopHeads(raw_heads,parent["data_sha"])
        work["phase"]="same_frozen_heads_second_256_fit_pairs"
        risk_classes,fit_head_records=_decode(
            heads,states[512:1024],"risk_fit_digits_512_1023",checkpoint,work)
        work["phase"]="one_nine_target_risk_fit"
        raw_risk,risk_report=core.fit_risk(
            common[256:512].copy(order="C"),risk_classes,
            fit_labels[256:512].copy(order="C"),parent["fit"]["fit"]["target_words"],
            report["heads"],parent["data_sha"],checkpoint,work["risk_fit"])
        report["risk"]=_write(write_once,"RISK.bin",raw_risk,work,checkpoint,binary=True)
        risk=core.RiskCritic(raw_risk,report["heads"],parent["data_sha"],
                             parent["fit"]["fit"]["target_words"])
        fit_report=dict(schema="hepta.pen-pair.stop-readout-fit-bundle.v1",
            head_fit=head_report,risk_fit=risk_report,
            risk_training_head_outputs=fit_head_records,
            risk_training_classes=risk_classes.tolist(),
            same_final_head_targets=True,head_refits=0,calibration_adjustments=0,
            source_state_words="verified paid original teacher; no native re-execution",
            fit_exposure="first 256 pair labels for heads, disjoint last 256 for critic")
        report["fit"]=_write(write_once,"FIT.json",fit_report,work,checkpoint)
        work["phase"]="sole_candidate_calibration"
        cal_classes,cal_head_records=_decode(
            heads,states[1024:1280],"calibration_digits_0_255",checkpoint,work)
        cal_predictions=_risk_records(risk,common[512:640],checkpoint,work)
        choices=[x["selected"] for x in cal_predictions]
        labels=parent["labels"]["baseline_calibration"]
        base=_errors(old_classes[512:640],labels,[2]*128)
        diagnostics=[]
        for a in range(3):
            work["calibration_gate_calls"]+=1
            checked=gate(base,_errors(cal_classes,labels,[a]*128),parent["lower"],
                         parent["upper"],checkpoint,work["quality_arithmetic"])
            diagnostics.append(dict(action=a,gate=checked,can_be_adopted=False))
        work["calibration_gate_calls"]+=1
        checked=gate(base,_errors(cal_classes,labels,choices),parent["lower"],
                     parent["upper"],checkpoint,work["quality_arithmetic"])
        cal_report=dict(schema="hepta.pen-pair.stop-readout-calibration.v1",
            baseline="original saved head and fixed action 2",candidate_count=1,
            static_new_head_diagnostics=diagnostics,head_outputs=cal_head_records,
            candidate_predictions=cal_predictions,candidate_gate=checked,
            operation_projection=_project_ops(_teacher_pair_operations(operations[1024:]),
                                              choices,checkpoint,work))
        report["calibration"]=_write(write_once,"CALIBRATION.json",cal_report,work,checkpoint)
        report["calibration_certified_improvement"]=checked["quality_passed"]
        decision=dict(schema="hepta.pen-pair.stop-readout-selection.v1",
            family=report["family"],heads=report["heads"],risk=report["risk"],
            fit=report["fit"],calibration=report["calibration"],
            adopted=checked["quality_passed"],fallback="unchanged original baseline 2",
            candidate_count=1,threshold_tuning=False,head_refits=0,
            historical_cal_test_exposed=True)
        work["phase"]="selection_freeze"
        report["selection"]=_write(write_once,"SELECTION.json",decision,work,checkpoint)
        if not checked["quality_passed"]:
            need(work["inputs"]["test_rows"]==0 and not any(
                x["name"].startswith("science/test_") for x in work["inputs"]["attempts"]),
                "calibration_rejection_reads_zero_test_shards")
            report.update(core_completed=True,status="calibration_rejected")
            work["completed"]=True;return report
        admit_saved_test(decision,work["writes"],work["inputs"])
        work["phase"]="original_test_stream_validation"
        tester=StateTest(parent["data"]["exposed_test"],parent["raw"])
        work["test_validation"]=tester.work
        for row in saved_rows(reader,"test",parent["result"],tester):
            if row["arm"]==3:work["old_sequential_critic_references"]+=1
            tester(row)
        tester.complete();_old_test_join(parent,tester.base,work)
        work["phase"]="one_frozen_candidate_exposed_test"
        test_classes,test_head_records=_decode(
            heads,tester.states,"exposed_test_digits_0_511",checkpoint,work)
        predictions=_risk_records(risk,tester.common,checkpoint,work)
        choices=[x["selected"] for x in predictions]
        labels=parent["labels"]["exposed_test"];work["test_gate_calls"]+=1
        checked=gate(_errors(tester.base.classes,labels,[2]*256),
            _errors(test_classes,labels,choices),parent["lower"],parent["upper"],
            checkpoint,work["quality_arithmetic"])
        test_report=dict(schema="hepta.pen-pair.stop-readout-exposed-test.v1",
            baseline="original saved head and fixed action 2",
            head_outputs=test_head_records,candidate_predictions=predictions,
            candidate_gate=checked,
            operation_projection=_project_ops(tester.base.operations[:,:3].copy(order="C"),
                                              choices,checkpoint,work),
            original_quality_unchanged=True,
            saved_replay_of_point_states=True,new_native_execution=False,
            independent_generalization_passed=None)
        report["test"]=_write(write_once,"TEST.json",test_report,work,checkpoint)
        need(work["arithmetic"]["head_predictions"]==work["arithmetic"]["head_prediction_returns"]==3840 and
             work["arithmetic"]["feature_calls"]==5376 and
             work["arithmetic"]["risk_predictions"]==work["arithmetic"]["risk_prediction_returns"]==384 and
             work["calibration_gate_calls"]==4 and work["test_gate_calls"]==1 and
             work["quality_arithmetic"]==dict(vertex_rows=768,coefficient_terms=2304,
                                               error_terms=1536) and
             work["old_sequential_critic_references"]==256,
             "fixed_full_readout_and_risk_work")
        report.update(core_completed=True,exposed_test_quality_passed=checked["quality_passed"],
            status="exposed_test_passed" if checked["quality_passed"] else "exposed_test_rejected")
        work["completed"]=True;return report
    except BaseException as exc:
        if work["first_error"] is None:
            work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,
                                    message=str(exc)[:2000])
        report["status"]="failed"
        raise
