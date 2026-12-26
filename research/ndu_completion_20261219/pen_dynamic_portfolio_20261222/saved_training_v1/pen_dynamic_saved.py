"""Saved-only adapter for frozen a66856 two-stage training. No model, process,
Owner, RNG, exp/log or UJI/test-shard read. Original Teacher/metadata gates retained.
The caller supplies the original Reader and a real create-only fsync/full-readback writer.
"""
import struct
import numpy as np
from pen_pair_verify import Teacher
from pen_backoff_saved_inputs import SavedInputs, metadata, saved_rows, loads
from pen_constrained_backoff import canonical, pin
import pen_stop_readout as head_core
import pen_dynamic_two_stage as core

need=core.need
OUTPUT_CAPS={"FAMILY.json":16384,"PROJECTION.json":131072,
    "STAGE64.bin":14552,"STAGE46.bin":14552,"STAGE44.bin":14552,"DYNAMIC.bin":43312,
    "FIT.json":4194304,"CALIBRATION.json":2097152,"ADOPTION.json":65536,
    "SAVED_PARITY.json":262144}
STAGE_ORDER=("STAGE64.bin","STAGE46.bin","STAGE44.bin","DYNAMIC.bin")
TARGET_WORDS=("000000000000f03f","25f494c08503b53f","76530de03f997b3f")

def write(write_once,name,value,work,checkpoint,binary=False):
    need(name in OUTPUT_CAPS and not any(x["name"]==name for x in work["writes"]),
         "one_fixed_dynamic_output")
    raw=value if binary else canonical(value)
    need(type(raw) is bytes and 0<len(raw)<=OUTPUT_CAPS[name],"bounded_dynamic_output:"+name)
    item=dict(name=name,pin=pin(raw),returned=False)
    work["writes"].append(item);checkpoint()
    got=write_once(name,raw,OUTPUT_CAPS[name])
    need(got==item["pin"],"complete_fsync_full_readback:"+name)
    item["returned"]=True;checkpoint()
    return dict(item["pin"])

class Projection:
    def __init__(self,inputs):
        self.base=Teacher(inputs);self.work=self.base.work
        self.states=np.empty((1280,3,96),dtype="<u4")
        self.logits=np.empty((1280,3,10),dtype="<u4")
        self.operations=np.empty((1280,3,15),dtype="<u8")
    def __call__(self,row):
        self.base(row);i=row["index"]
        for a,part in enumerate(row["receipt"]["completed"]):
            state=part["final_view"]["state"]
            words=[v for key in ("voltage","filtered","sum","last") for v in state[key]]
            need(len(words)==96 and (a!=0 or words==part["common_four"]),
                 "paid_stop4_state_equals_real_common_four")
            self.states[i,a]=words;self.logits[i,a]=part["logits"]
            self.operations[i,a]=part["final_view"]["used"]
    def finish(self):
        self.base.arrays()
        return (self.states.reshape(640,2,3,96),
                self.base.classes.reshape(640,2,3),
                self.logits.reshape(640,2,3,10),
                self.operations.reshape(640,2,3,15))

def array_pin(value):
    need(type(value) is np.ndarray and value.flags.c_contiguous,"C_projection")
    return dict(shape=list(value.shape),dtype=value.dtype.str,
                payload=pin(value.tobytes(order="C")))

def _divide8_word(v):
    need(type(v) is int and 0<=v<2**32 and ((v>>23)&255)!=255,"finite_F32_for_reference")
    sign=v&(1<<31);e=(v>>23)&255;m=v&((1<<23)-1)
    if e>=4:return v-(3<<23)
    n=m|(1<<23) if e else m;shift=4-e if e else 3
    q,r=divmod(n,1<<shift);half=1<<(shift-1)
    q+=int(r>half or (r==half and q&1))
    return sign|q

def parity_references(raw,states,old,logits,bundle,fit_work,static_arm,rows,checkpoint,work):
    """Four fixed B pairs. No labels, head prediction or model call.
    Reuse this exact run's final-head predictions; derive original F32 feature words by integer RNE.
    """
    need(raw.shape==(256,2,16) and states.shape==(256,2,3,96)
         and old.shape==(256,2,3) and logits.shape==(256,2,3,10)
         and static_arm in (0,1,2) and set(rows)==set(range(512,520)),
         "fixed_four_B_reference_domain")
    work.update(arithmetic=core.fresh_work(),head_feature_integer_transforms=0,
        head_feature_word_copies=0,reused_head_records=0,feature_serialization_raw_widen=0,
        feature_serialization_state_widen=0,feature_F64_words_packed=0,reference_rows=[],completed=False,
        first_error=None,new_head_predictions=0,new_model_calls=0,new_label_reads=0)
    try:
        weights=core.Dynamic(bundle)
        records=fit_work["head_records"]
        need(len(records)==1024,"complete_fit_head_records")
        lookup={}
        for r in records:
            key=(r["pair"],r["side"],r["stop"])
            need(key not in lookup and type(r["pair"]) is int and 0<=r["pair"]<256
                 and r["side"] in (0,1) and r["stop"] in (4,6)
                 and type(r["selected"]) is int and 0<=r["selected"]<10
                 and len(r["score_words"])==10,"unique_fixed_final_head_record")
            lookup[key]=r
        def output(i,arm):
            new_heads=[];classes=[];old_words=[]
            for side,stop_index in enumerate(core.SIDE_STOP[arm]):
                stop=(4,6,8)[stop_index]
                old_words.append(logits[i,side,stop_index].tolist())
                if stop==8:
                    new_heads.append(None);classes.append(int(old[i,side,stop_index]))
                else:
                    r=lookup[(i,side,stop)]
                    words=states[i,side,stop_index,48:96].tolist()
                    feature=[_divide8_word(x) for x in words[:24]]+words[24:]
                    work["head_feature_integer_transforms"]+=24
                    work["head_feature_word_copies"]+=48;work["reused_head_records"]+=1
                    new_heads.append(dict(feature_words=feature,score_words=r["score_words"]))
                    classes.append(r["selected"])
            return dict(original_words=old_words,classes=classes,new_heads=new_heads)
        for i in range(4):
            checkpoint();pred=weights.decide_saved(raw[i],states[i],work["arithmetic"])
            decisions=[]
            for n,d in enumerate(pred["decisions"]):
                stage=d["stage"];li,ri={44:(0,0),64:(1,0),46:(0,1)}[stage]
                source=raw[i].reshape(32).tolist()+[
                    float(struct.unpack("<f",struct.pack("<I",int(x)))[0])
                    for x in np.concatenate((states[i,0,li],states[i,1,ri]))]
                # Raw32 must be widened too. This serialization repeats only conversion work, not prediction.
                work["feature_serialization_raw_widen"]+=32
                work["feature_serialization_state_widen"]+=192
                work["feature_F64_words_packed"]+=224
                words=[struct.pack("<d",float(x)).hex() for x in source]
                decisions.append(dict(stage=stage,feature_f64_le=words,
                    raw_score_words=d["raw_words"],clipped_score_words=d["clipped_words"],side=d["side"]))
            item=dict(pair=256+i,global_digits=[512+2*i,513+2*i],
                source_teacher_rows=[rows[512+2*i],rows[513+2*i]],
                input=raw[i].tolist(),parity=dict(input_sha256=pin(raw[i].tobytes())["sha256"],
                    static_arm=static_arm,candidate_arm=pred["arm"],decisions=decisions,
                    reference=output(i,static_arm),candidate=output(i,pred["arm"])))
            work["reference_rows"].append(item)
        work["completed"]=True
        return dict(schema="hepta.pen-dynamic.saved-parity.v1",contract_sha256=core.CONTRACT_SHA,
            artifact=weights.identity,static_arm=static_arm,fixed_pairs=[256,257,258,259],
            records=work["reference_rows"],trained_native_execution=None,
            original_paid_work_reused_only=True,no_label_selection=True)
    except Exception as exc:
        work["first_error"]=type(exc).__name__+":"+str(exc);raise

def run_saved_dynamic(read_saved,write_once,*,head_raw,input_pins,
                      accepted_reconciliation,checkpoint,work):
    need(type(work) is dict and not work and callable(read_saved) and callable(write_once)
         and callable(checkpoint),"fresh_dynamic_saved_run")
    work.update(phase="family_freeze",completed=False,first_error=None,writes=[],inputs={},
        teacher_validation=None,projection={},fit_work={},cal_work={},parity_work={},
        new_model_calls=0,new_Owner_calls=0,new_exp_calls=0,new_log_calls=0,
        old_fit_replayed=False,new_test_shard_reads=0,projection_extra_JSON_documents=0)
    report=dict(schema="hepta.pen-dynamic.saved-result.v1",status="started",core_completed=False,
        family=None,projection=None,fit=None,calibration=None,adoption=None,saved_parity=None,
        original_H_exit_code=1,original_quality_passed=False,trained_native_execution=None,
        UJI_evaluation=None,complete_physical_cost_passed=None,population_confidence=None)
    work["report_prefix"]=report;reference_rows={}
    try:
        need(type(head_raw) is bytes and pin(head_raw)==dict(bytes=14168,sha256=core.HEAD_SHA),
             "one_permanently_frozen_actual_HEADS")
        family=dict(schema="hepta.pen-dynamic.saved-family.v1",contract_sha256=core.CONTRACT_SHA,
            HEADS=pin(head_raw),fixed_fit_pairs=[256,512],cal_pairs=[512,640],
            teacher_digits=[0,1280],parity_pairs=[256,257,258,259],
            fits=3,lambda_value=1,stages=[64,46,44],head_refits=0,exposed_test_read=False,
            UJI_read=False,calibration_already_exposed=True,
            input_pins=input_pins,physical_prices=None)
        report["family"]=write(write_once,"FAMILY.json",family,work,checkpoint)
        def capture(name,expected,cap):
            data,obs=read_saved(name,expected,cap)
            if name=="science/teacher_06.jsonl":
                lines=data.splitlines(keepends=True)
                need(len(lines)==80,"teacher06_exact80")
                for offset in range(32,40):
                    work["projection_extra_JSON_documents"]+=1
                    value=loads(lines[offset]);index=480+offset
                    need(value["index"]==index and value["phase"]=="teacher",
                         "reference_global512_through519")
                    reference_rows[index]=dict(global_digit=index,shard=name,
                        shard_pin=expected,shard_row=offset,raw_row_pin=pin(lines[offset]),
                        input=value["input"])
            return data,obs
        work["phase"]="original_metadata"
        reader=SavedInputs(input_pins,capture,checkpoint,work["inputs"])
        parent=metadata(reader,accepted_reconciliation);reader.data_sha=parent["data_sha"]
        need(parent["data_sha"]==core.DATA_SHA
             and parent["fit"]["fit"]["target_words"]==list(TARGET_WORDS),
             "original_data_and_reward_target_identity")
        report.update(original_paid_work=parent["result"]["work_summary"],
            inherited_exp_atoms=parent["quality"]["certified_atoms"],
            inherited_exp_work=parent["result"]["exp_work"],reconciliation=accepted_reconciliation)
        work["phase"]="whole_original_teacher"
        digits=[v for split in ("critic_fit","baseline_calibration")
                for pair in parent["data"][split] for v in pair]
        teacher=Projection(digits);work["teacher_validation"]=teacher.work
        for row in saved_rows(reader,"teacher",parent["result"],teacher):teacher(row)
        states,old,logits,operations=teacher.finish()
        raw=np.ascontiguousarray(digits,dtype="u1").reshape(640,2,16)
        labels=np.ascontiguousarray(parent["labels"]["critic_fit"][256:512],dtype="u1")
        for i in range(8):
            need(reference_rows[512+i]["input"]==raw[256+i//2,i%2].tolist(),
                 "raw_reference_input_global_to_pair")
        projection=dict(schema="hepta.pen-dynamic.teacher-projection.v1",
            data_receipt_sha256=parent["data_sha"],teacher_rows=1280,raw=array_pin(raw),
            all_states=array_pin(states),old_classes=array_pin(old),old_logits=array_pin(logits),
            original_operations=array_pin(operations),
            B=dict(pairs=[256,512],global_digits=[512,1024],
                raw=array_pin(raw[256:512]),states=array_pin(states[256:512]),
                old=array_pin(old[256:512]),labels=array_pin(labels)),
            cal=dict(pairs=[512,640],global_digits=[1024,1280],
                raw=array_pin(raw[512:640]),states=array_pin(states[512:640]),old=array_pin(old[512:640])),
            reference_rows=list(reference_rows.values()),
            Ready_projection="four arrays unchanged by original paid Emit; observation-only training data, never a restored live session",
            full_raw_stdout_footer_checked=True,no_UJI_no_test_shards=True)
        work["projection"]=projection
        report["projection"]=write(write_once,"PROJECTION.json",projection,work,checkpoint)
        work["phase"]="B256_three_stage_fit"
        def freeze(name,data):
            previous=[x["name"] for x in work["writes"] if x["name"] in STAGE_ORDER]
            need(len(previous)<4 and name==STAGE_ORDER[len(previous)]
                 and all(x["returned"] for x in work["writes"] if x["name"] in STAGE_ORDER),
                 "real_suffix_freeze_before_root")
            return write(write_once,name,data,work,checkpoint,binary=True)
        bundle,fit=core.fit_dynamic(raw[256:512].copy(order="C"),states[256:512].copy(order="C"),
            old[256:512].copy(order="C"),labels,head_raw,checkpoint,freeze,work["fit_work"])
        need(work["fit_work"]["completed"] is True and
             [x["name"] for x in work["fit_work"]["freezes"]]==list(STAGE_ORDER)
             and all(x["returned"] for x in work["fit_work"]["freezes"]),
             "all_actual_stage_freezes_returned")
        fit_bundle=dict(schema="hepta.pen-dynamic.fit-bundle.v1",fit=fit,
            work=work["fit_work"],global_pair_offset=256,global_digit_offset=512,
            states_projection=report["projection"],HEADS=pin(head_raw))
        report["fit"]=write(write_once,"FIT.json",fit_bundle,work,checkpoint)
        work["phase"]="sole_candidate_cal128"
        cal=core.evaluate_cal(raw[512:640].copy(order="C"),states[512:640].copy(order="C"),
            old[512:640].copy(order="C"),
            np.ascontiguousarray(parent["labels"]["baseline_calibration"],dtype="u1"),
            head_raw,bundle,parent["lower"],parent["upper"],checkpoint,work["cal_work"])
        report["calibration"]=write(write_once,"CALIBRATION.json",
            dict(schema="hepta.pen-dynamic.cal-bundle.v1",calibration=cal,work=work["cal_work"]),
            work,checkpoint)
        selection=dict(schema="hepta.pen-dynamic.adoption.v1",family=report["family"],
            projection=report["projection"],artifact=pin(bundle),fit=report["fit"],
            calibration=report["calibration"],adopted=cal["adopted"],
            static_arm=cal["static_comparator"],candidate_count=1,head_refits=0,
            cal_parameter_fit_calls=0,original_failed_quality_unchanged=True,
            requires_new_native_protocol_and_parity=True,UJI_actual=None)
        report["adoption"]=write(write_once,"ADOPTION.json",selection,work,checkpoint)
        work["phase"]="four_fixed_B_saved_parity_references"
        refs=parity_references(raw[256:512],states[256:512],old[256:512],logits[256:512],
            bundle,work["fit_work"],cal["static_comparator"],reference_rows,checkpoint,work["parity_work"])
        refs.update(fit=report["fit"],calibration=report["calibration"],adoption=report["adoption"],
                    candidate_adopted=cal["adopted"])
        report["saved_parity"]=write(write_once,"SAVED_PARITY.json",refs,work,checkpoint)
        need(work["inputs"]["teacher_rows"]==1280 and work["inputs"]["test_rows"]==0
             and len(work["inputs"]["attempts"])==29
             and not any(x["name"].startswith("science/test_") for x in work["inputs"]["attempts"]),
             "exact29_saved_reads_zero_test_UJI")
        need(len(work["fit_work"]["fits"])==3
             and all(x["ridge"]["attempts"]==x["ridge"]["returns"]==1 for x in work["fit_work"]["fits"])
             and work["fit_work"]["arithmetic"]["predictions"]==512
             and work["cal_work"]["arithmetic"]["predictions"]==256
             and work["parity_work"]["arithmetic"]["predictions"]==8
             and work["fit_work"]["head_arithmetic"]["head_predictions"]==1024
             and work["cal_work"]["head_arithmetic"]["head_predictions"]==512,
             "one_frozen_finite_training_and_evaluation")
        report.update(core_completed=True,status="cal_adopted_native_pending" if cal["adopted"]
                      else "cal_rejected_parked",calibration_adopted=cal["adopted"])
        work["completed"]=True;return report
    except BaseException as exc:
        work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,message=str(exc)[:2000])
        report["status"]="failed";raise
