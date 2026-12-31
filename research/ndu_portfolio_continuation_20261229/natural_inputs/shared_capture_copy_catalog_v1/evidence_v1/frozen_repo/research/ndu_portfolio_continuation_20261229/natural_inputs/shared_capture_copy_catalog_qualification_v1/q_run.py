"""Fixed first Copy15 qualification: original models, all paths sealed before offline scoring."""
from pathlib import Path
import time
import torch
from joint_state_v1.joint_owner import JointOwner
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from .q_contract import *
from .q_io import decoded,read,write,identity,canonical,check_after,bound_time,preserve_failure
from .q_inputs import Inputs
from .q_session import model_flags
from .q_cases import run_case
from .q_owner_checks import run_owner_checks
from .q_raw_checks import run_raw_refusal
from .q_fault import run_fault
from .q_processes import recovery,launch,child_arguments
from .q_seal import seal_choices,verify_seal_files

def native_receipts(output):
    rows=[]
    for p in sorted(Path(output).rglob("RECEIPT.json")):
        if p.parent.parent.name!="native":continue
        raw=read(p);rows.append(dict(path=str(p.relative_to(output)),identity=identity(raw),receipt=decoded(raw)))
    return rows

def interface_guards(inputs,pool,output,cases,fixture,live,deadline):
    from .q_rejections import run_rejections
    from .q_meter import Meter
    actual,value,group,raw_output,_=fixture
    monitor=Meter(live["session"],deadline,output/"postseal_model_monitor");primary=None
    try:
        def observe():
            owners={}
            for item in cases:
                run_id="copy-catalog" if item["policy"]=="ndu" else "copy-fixed"
                view=JointOwner(output/item["directory"]/"owner.sqlite3").inspect(run_id)
                owners[item["directory"]]=identity(canonical(view))
            if (output/"recovery"/"owner.sqlite3").is_file():
                owners["recovery"]=identity(canonical(JointOwner(output/"recovery"/"owner.sqlite3").inspect("copy-catalog")))
            return decoded(canonical(dict(owners=owners,physical_meter=monitor.totals(),
                native_receipt_identities={r["path"]:r["identity"] for r in native_receipts(output)},
                model_parameters=pool.parameter_digests(),model_flags=model_flags(pool),
                rng_sha256=identity(bytes(torch.get_rng_state().tolist()))["sha256"])))
        pins=dict(model_generation=pool.generation,collector_sha=DATA_SOURCE_SHA,scorer_sha=DATA_SOURCE_SHA,
                  contract_sha="d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69")
        return run_rejections(decoded(inputs.load("train_bank.json")),pins,actual,value,group,raw_output,
                              observe,output/"interface_guards")
    except BaseException as error:primary=error;raise
    finally:
        try:monitor.close()
        except BaseException:
            if primary is None:raise

def full_run(args,source_pin,source_obj,sources,deadline,report):
    output=Path(args.output);inputs=Inputs(args.inputs,args.inputs_sha256)
    report["prerequisites"]=inputs.prerequisites()
    bank=PolicyInputs(inputs.root/"policy",inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],DATA_SOURCE_SHA)
    rng=torch.get_rng_state().clone();started=time.perf_counter();pool=ModelPool(args.repo,bank)
    report.update(model_load_seconds=time.perf_counter()-started,model_family_generation=pool.generation)
    flags=model_flags(pool);cases=[];values={};live={};recovered=None;report["cases"]=cases
    def record(directory,result,key,request):
        complete=result.get("complete") is True
        name="RESULT.json" if complete else "UNSUPPORTED.json"
        row=dict(directory=directory,request_id=request,policy=key,complete=complete,
            result=identity(read(output/directory/name)))
        cases.append(row);write(output/("PROGRESS_"+str(len(cases)).zfill(2)+".json"),dict(cases=list(cases)))
    try:
        for index,request in enumerate(REQUESTS):
            for key in ("ndu","direct_copy_and_video"):
                bound_time(deadline);directory=str(index)+"_"+key
                result=run_case(pool,bank,request,output/directory,inputs,key,deadline,live)
                record(directory,result,key,request)
                if key=="ndu" and result.get("complete"):values[request]=result
                if key!="ndu" and request in values:
                    if canonical(result["common_problem"])!=canonical(values[request]["common_problem"]):
                        raise ValueError("same declared payoff/feasibility projection")
                    if result["bindings"]==values[request]["bindings"]:
                        raise ValueError("honest different executor support and setup identities")
        for key in ("functional_learned_and_video","functional_absent_and_video"):
            result=run_case(pool,bank,REQUESTS[0],output/key,inputs,key,deadline,live)
            record(key,result,key,REQUESTS[0])
        if REQUESTS[0] in values:
            live["stage"]="two_crash_recovery";recovered=recovery(args,inputs,output,values[REQUESTS[0]],deadline)
        report["recovery"]=recovered
        live["stage"]="owner_guards"
        guards=run_owner_checks(pool,bank,REQUESTS[0],output/"owner_guards",inputs,deadline)
        raw_guard=run_raw_refusal(pool,bank,REQUESTS[0],output/"raw_refusal",inputs,deadline)
        failures=[]
        for kind in ("native","post_video_stem"):
            live["stage"]="charged_"+kind
            failures.append(run_fault(pool,bank,REQUESTS[0],output/("charged_"+kind),inputs,deadline,kind))
        report.update(owner_guard_count=len(guards["records"]),raw_before_admit=raw_guard,
                      charged_failures=failures)
        pool.verify_unchanged()
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("all frozen inference RNG")
        write(output/"POLICY_READ_LOG.json",dict(reads=bank.read_log,current_future_values_read=False,
            feature_verifications=bank.feature_verifications,feature_verification_host_seconds=bank.feature_verification_seconds))
        write(output/"POLICY_INPUT_AFTER.json",bank.verify_unchanged())
        seal,seal_pin=seal_choices(output,cases,recovered,source_pin);report["selection_seal"]=seal_pin
        live["stage"]="postseal_independent_numeric"
        from .q_numeric import audit_numeric
        numeric,fixture=audit_numeric(output,seal_pin,inputs.path("train_bank.json"),inputs.pin_for("train_bank.json"))
        pure=None if fixture is None else interface_guards(inputs,pool,output,cases,fixture,live,deadline)
        live["stage"]="isolated_terminal_score"
        entry=Path(__file__).with_name("qualify_copy.py")
        child=launch(entry,child_arguments(args,"score",output)+["--inputs",str(inputs.root),
            "--inputs-sha256",args.inputs_sha256,"--selection-seal-sha256",seal_pin["sha256"]],
            "terminal_score",output,deadline,150)
        if child["returncode"]!=0:raise ValueError("postseal isolated terminal score")
        scored=decoded(read(output/"TERMINAL_AUDIT.json"));receipts=native_receipts(output)
        physical=dict.fromkeys(AXES[:3],0);logical=0;completed=0
        for item in cases:
            if not item["complete"]:continue
            actual=decoded(read(output/item["directory"]/"RESULT.json",item["result"]));completed+=1
            for axis in physical:physical[axis]+=actual["actual_physical"][axis]
            logical+=actual["logical_output_bytes"]
        if recovered is not None:
            completed+=1;logical+=recovered["logical_output_bytes"]
            for axis in physical:physical[axis]+=recovered["physical"][axis]
        for fault in failures:
            for axis in physical:physical[axis]+=fault["actual_physical"][axis]
        expected_native=3*len(values)+(0 if recovered is None else recovered["native_calls"])+1
        if (len(receipts)!=expected_native or len(receipts)>MAX_NATIVE_ATTEMPTS
                or not all(r["receipt"]["started"] is True for r in receipts)
                or physical["neural_calls"]>MAX_MODEL_ROOTS or physical["dense_macs"]>MAX_MODEL_MACS
                or physical["events"]>MAX_MODEL_EVENTS or logical>MAX_LOGICAL_OUTPUT_BYTES):
            raise ValueError("all actual invocations and physical/output caps")
        total_decimal=numeric["decimal_root_evaluations"]+scored["decimal_root_evaluations"]
        if total_decimal>MAX_DECIMAL_ROOTS:raise ValueError("postseal Decimal work cap")
        after_flags=model_flags(pool);after_parameters=pool.parameter_digests()
        gates=dict(four_fixed_requests_supported=len(values)==4,
            eleven_completed_paths=completed==EXPECTED_FULL_PATHS,
            original_parameters=after_parameters==pool.before_parameters,original_flags=after_flags==flags,
            rng_unchanged=torch.equal(rng,torch.get_rng_state()),actual_paid_hooks_and_costs=True,
            numerical_intervals=numeric["passed"],all_fifteen_plans=numeric["fifteen_plan_checks"]==15*(len(values)+int(recovered is not None)),
            pure37=pure is not None and pure["passed"] and len(pure["records"])==37,
            owner20=guards["passed"] and len(guards["records"])==20,raw_before_pending=raw_guard["passed"],
            double_recovery=recovered is not None and recovered["passed"],
            actual_copy_crash_coverage=recovered is not None and recovered["coverage_complete"],
            charged_native_failure=failures[0]["passed"],charged_model_failure=failures[1]["passed"],
            terminal_scoring=scored["passed"])
        report.update(execution_complete=True,passed=all(gates.values()),gates=gates,
            original_parameters_unchanged=gates["original_parameters"],model_flags_after=after_flags,
            actual_physical=physical,actual_logical_output_bytes=logical,
            maximum_physical=dict(dense_macs=MAX_MODEL_MACS,neural_calls=MAX_MODEL_ROOTS,events=MAX_MODEL_EVENTS),
            maximum_logical_output_bytes=MAX_LOGICAL_OUTPUT_BYTES,complete_paths=completed,
            actual_native_attempts=len(receipts),native_receipts=receipts,
            successful_native_attempts=expected_native-1,failed_native_work=None,
            decimal_root_evaluations=total_decimal,maximum_decimal_roots=MAX_DECIMAL_ROOTS,
            decimal_work_is_postseal_audit_not_online_setup=True,training_updates=0,
            numeric_review=identity(read(output/"NUMERIC_REVIEW.json")),
            terminal_audit=identity(read(output/"TERMINAL_AUDIT.json")),comparisons=scored["comparisons"],
            positive_advantage_required=False,true_conditional_calibration_bound=None,
            sources_after=check_after(sources),inputs_after=inputs.verify_all_after_seal(),
            sealed_files_after=verify_seal_files(output,seal))
        return 0 if report["passed"] else 1
    except BaseException as error:
        preserve_failure(output/"FULL_FAILED.json",error,{
            "report":lambda:report,"live":lambda:{k:v for k,v in live.items() if k not in ("session","meter")},
            "owner":lambda:None if live.get("session") is None else live["session"].view(),
            "physical":lambda:None if live.get("meter") is None else live["meter"].totals(),
            "native":lambda:native_receipts(output)});raise
