"""Fixed teacher -> one ridge -> frozen calibration -> real paired test.
Called by the authenticated original source/runtime entry; this module creates no process owner.
"""
import io
import json
import time
import unittest
from fractions import Fraction
from pathlib import Path
import numpy as np
import interval_math as im
import canonical_reward_math as reward
import owned_command as owner
import pen_pair_critic as critic
import test_pen_pair_core as pure_cases
from pen_pair_transport import (bio, pin, read, save, Shards, SCIENCE_ROOT,
    canonical_bytes, admit_data, new_output_work, MODEL_SHA256)
from pen_pair_verify import Teacher, Test, footer

# Force these existing implementations to load before the caller's Epoch.before.
_PRELOADED = (np.linalg.solve, np.isfinite, unittest.TestSuite, unittest.TestResult)

def exact_json(value):
    if isinstance(value,Fraction):
        return dict(numerator=str(value.numerator),denominator=str(value.denominator))
    if type(value) is dict: return {k:exact_json(v) for k,v in value.items()}
    if type(value) in (list,tuple): return [exact_json(v) for v in value]
    return value

def qualification(record):
    names=unittest.defaultTestLoader.getTestCaseNames(pure_cases.FixedPenPairCases)
    bio.require(len(names)==8 and all(n.startswith("test_0") for n in names),"eight_fixed_pure_cases")
    result=unittest.TestResult()
    started=[]
    for name in names:
        started.append(name)
        pure_cases.FixedPenPairCases(name).run(result)
    record.update(names=names,started=started,testsRun=result.testsRun,
        failures=[(str(t),s) for t,s in result.failures],errors=[(str(t),s) for t,s in result.errors],
        skipped=[(str(t),s) for t,s in result.skipped],
        expectedFailures=[(str(t),s) for t,s in result.expectedFailures],
        unexpectedSuccesses=[str(t) for t in result.unexpectedSuccesses])
    bio.require(result.testsRun==8 and result.wasSuccessful() and not result.skipped and
                not result.expectedFailures and not result.unexpectedSuccesses,"eight_actual_pure_cases")

def native(phase,model,inputs,data_sha,critic_raw,executable,env,cwd,deadline,
           final_deadline,meter,output_work,checker,record):
    request=dict(schema="hepta.pen-pair.native-input.v1",phase=phase,
        data_sha256=data_sha,model=list(model),inputs=inputs)
    if phase=="test":
        request.update(critic=list(critic_raw),critic_sha256=pin(critic_raw)["sha256"])
    raw=canonical_bytes(request)
    bio.require(len(raw)<=262144,"complete_inference_only_stdin_bound")
    request_sha=pin(raw)["sha256"]
    sink=Shards(phase,output_work,deadline,request_sha,checker,final_deadline=final_deadline)
    record.update(started=True,completed=False,request=pin(raw),sink=None,receipt=None)
    try:
        answer=owner.run([executable,"--stdin-sha256",request_sha],cwd,env,
            SCIENCE_ROOT/"commands",phase,deadline,sink.limit,stdin=raw,sink=sink,
            disk_root=SCIENCE_ROOT,disk_limit=52*1024**2,
            stderr_limit=65536,disk_measure=meter)
        record["receipt"]=answer["receipt"]
        footer(sink,checker,data_sha)
        report=sink.record()
        bio.require(report["delivered_stdout_pin"]==dict(
            bytes=answer["receipt"]["observed_bytes"]["stdout"],
            sha256=answer["receipt"]["observed_sha256"]["stdout"]),"whole_Owner_stdout_vs_sink_join")
        record["completed"]=True
    finally:
        record["sink"]=sink.record()
        record["partial_native_work"]=dict(checker.work)
        record["partial_native_work_scope"]="parsed receipt prefix; failed raw row retained separately"

def run_science(inputs,env,cwd,epoch,deadline,final_deadline,meter,result):
    """All paths/pins/AUTH/compile qualification are bound by the parent entry before this call.
    epoch is the original Epoch object, already preflighted after all module imports.
    No payload is executed unless the actual numerical before snapshot succeeds.
    """
    bio.require(not SCIENCE_ROOT.exists() and SCIENCE_ROOT.resolve(strict=False)==SCIENCE_ROOT,
                "new_science_output_root")
    SCIENCE_ROOT.mkdir(mode=0o700); (SCIENCE_ROOT/"commands").mkdir(mode=0o700)
    output_work=new_output_work(); reads=[]; phase="admission"; current=None
    result.update(schema="hepta.pen-pair.science-result.v1",completed=False,first_error=None,
        cleanup_errors=[],phase=phase,qualification={},teacher={},test={},fit_work={},
        exp_work=None,quality=None,inputs_before=reads,inputs_after=[],output_work=output_work,
        numerical_epoch=epoch.obs,physical_price=None,independent_generalization_passed=None)
    def checkpoint(): bio.check_time(deadline)
    try:
        values,originals=admit_data(inputs["data_manifest"],deadline,reads)
        model,observed=read(inputs["model"],deadline,10664);reads.append(observed)
        bio.require(pin(model)==dict(bytes=10664,sha256=MODEL_SHA256),"original_frozen_PEN")
        _,binary=read(inputs["binary"],deadline,512*1024**2,keep=False);reads.append(binary)
        executable=inputs["binary"]["path"]
        receipt_raw=originals["DATA_RECEIPT.json"]
        data_sha=pin(receipt_raw)["sha256"]
        save(SCIENCE_ROOT,"DATA_RECEIPT.json",receipt_raw,1048576,deadline,output_work)
        epoch.snapshot("before")
        phase="qualification";result["phase"]=phase
        qualification(result["qualification"]);checkpoint()
        data=values["INFERENCE.json"];labels=values["LABELS.json"]
        teacher_inputs=[digit for split in ("critic_fit","baseline_calibration")
                        for pair in data[split] for digit in pair]
        current=Teacher(teacher_inputs);phase="teacher";result["phase"]=phase
        native("teacher",model,teacher_inputs,data_sha,None,executable,env,cwd,deadline,
               final_deadline,meter,output_work,current,result["teacher"])
        feature,classes=current.arrays()
        phase="fit";result["phase"]=phase;checkpoint()
        fitted,fit=critic.fit_once(feature[:512].copy(),classes[:512].copy(),
            np.asarray(labels["critic_fit"],dtype="u1"),data_sha,checkpoint,result["fit_work"])
        artifact=save(SCIENCE_ROOT,"critic.bin",fitted,7776,deadline,output_work)
        selected,sums=critic.select_fixed_baseline(classes[512:].copy(),
            np.asarray(labels["baseline_calibration"],dtype="u1"),fit["target_words"])
        calibration=[]
        for i in range(512,640):
            checkpoint()
            a,scores=critic.predict_words(fitted,feature[i].tolist())
            calibration.append(dict(pair=i-512,selected=a,score_words=scores))
        fit_record=dict(fit=fit,artifact=artifact,calibration_baseline=selected,
            calibration_fixed_sums=sums,calibration_critic_proposals=calibration,
            calibration_proposals_used_to_refit=False,test_model_calls_before_freeze=0)
        result["fit"]=save(SCIENCE_ROOT,"FIT.json",canonical_bytes(fit_record),
                           1048576,deadline,output_work)
        phase="test";result["phase"]=phase;checkpoint()
        current=Test(data["exposed_test"],fitted)
        native("test",model,data["exposed_test"],data_sha,fitted,executable,env,cwd,deadline,
               final_deadline,meter,output_work,current,result["test"])
        phase="certified_scoring";result["phase"]=phase;checkpoint()
        ew=reward.new_work();result["exp_work"]=ew
        account=reward.Account(ew,deadline)
        atoms=[None,None]
        for i,(n,d) in enumerate(((-5,2),(-5,1))):
            checkpoint();atoms[i]=account.exponential(n,d)
        bio.require(ew["reward_moment_exp_started"]==ew["reward_moment_exp_returned"]==2 and
            ew["attempted"]["reward_moment_exp_reserved"]==ew["returned"]["reward_moment_exp_reserved"]==2,
            "only_two_fixed_certified_exponents")
        ew["completed"]=True
        lower=[Fraction(1)]+[a.lower() for a in atoms]
        upper=[Fraction(1)]+[a.upper() for a in atoms]
        test_labels=np.asarray(labels["exposed_test"],dtype="u1")
        quality=critic.evaluate_test(current.classes,test_labels,selected,lower,upper)
        quality["actual_terminal_counts"]=critic.exact_counts(current.classes,test_labels)
        quality["actual_test_operations"]=current.operations.tolist()
        supports=[]
        for j in range(15):
            delta=[Fraction(int(row[3,j])-int(row[selected,j])) for row in current.operations]
            mean=sum(delta,Fraction(0))/256
            supports.append(mean+critic.EPS*(max(delta)-mean))
        quality["per_operation_same_mu_support"]=supports
        quality["operation_receipt_passed"]=True
        quality["physical_price"]=None
        quality["certified_atoms"]=[dict(argument=[-5,2],interval=atoms[0].record()),
                                    dict(argument=[-5,1],interval=atoms[1].record())]
        quality["fitted_moment_scores_are_not_certified_bounds"]=True
        quality["learned_choices"]=[r["selected"] for r in current.reference]
        quality["sequential_reference"]=current.reference
        quality["static_choice_is_not_assumed_equal_to_calibration_baseline"]=True
        upper_work=[70656,5888,847872,1695744,1695744,847872,847872,847872,847872,
                    2826240,141312,847872,847872,35328,3391488]
        observed=[x+y for x,y in zip(result["teacher"]["partial_native_work"]["used"],current.work["used"])]
        bio.require(all(0<=x<=y for x,y in zip(observed,upper_work)) and
            all(observed[i]==upper_work[i] for i in range(15) if i not in (6,7,8)) and
            result["teacher"]["partial_native_work"]["rows"]==1280 and current.work["rows"]==1024 and
            current.work["critic_work"]==[256*x for x in (192,192,192,576,576,2)],
            "complete_fixed_neural_work_not_a_physical_price")
        result["work_summary"]=dict(point_operations=observed,point_operations_upper=upper_work,
            native_sessions=5888,point_steps=35328,paid_heads=5888,native_model_loads=2,
            learned_native_critic_calls=256,saved_reference_critic_calls=384,
            saved_reference_class_comparisons=34560+18432,native_class_comparisons=34560+18432,
            ridge_solves=1,ordinary_fit_exp_calls=2,certified_exp_calls=2,
            neural_backward_calls=0,generator_updates=0,physical_price=None)
        result["quality"]=save(SCIENCE_ROOT,"QUALITY.json",canonical_bytes(exact_json(quality)),
                               1048576,deadline,output_work)
        result["quality_passed"]=quality["quality_passed"]
        # A scientifically negative result is retained; it is not an execution error.
        result["all_fixed_work_returned"]=True
    except BaseException as exc:
        result["first_error"]=dict(phase=phase,type=type(exc).__name__,message=str(exc)[:2000])
        if (result["exp_work"] is not None and not result["exp_work"]["completed"]
                and result["exp_work"]["first_error"] is None):
            result["exp_work"]["first_error"]=dict(result["first_error"])
    finally:
        result["phase"]=phase
        for before in reads:
            try:
                _,after=read(dict(path=before["path"],pin=before["pin"]),final_deadline,
                              max(1,before["pin"]["bytes"]),keep=False)
                result["inputs_after"].append(after)
                bio.require(after==before,"whole_input_first_last_identity")
            except BaseException as exc:
                result["cleanup_errors"].append(dict(stage="input_after",path=before["path"],
                    type=type(exc).__name__,message=str(exc)[:2000]))
        if epoch.obs["snapshots"].get("before",{}).get("complete") is True:
            try: epoch.snapshot("after")
            except BaseException as exc:
                result["cleanup_errors"].append(dict(stage="epoch_after",type=type(exc).__name__,
                                                     message=str(exc)[:2000]))
        result["byte_IO"]=dict(bio.IO)
        result["byte_cleanup"]=list(bio.CLEANUP)
        result["completed"]=(result.get("all_fixed_work_returned") is True and
            result["first_error"] is None and not result["cleanup_errors"] and not bio.CLEANUP and
            epoch.obs["snapshots"].get("after",{}).get("complete") is True)
    return result
