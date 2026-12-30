"""Complete fixed qualification orchestration; invoked only by the frozen entry."""
from pathlib import Path
import time
import torch

from joint_state_v1.joint_owner import JointOwner
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from shared_capture_conditional_selector_v1.fixed_dispatch import BASELINES
from .qualification_inputs import ActualInputs, DATA_FREEZE, REQUESTS
from .qualification_io import (decoded,read,write,identity,canonical,check_after,bound_time,preserve_failure)
from .qualification_seal import prerequisites,seal_choices,verify_seal_files
from .qualification_cases import run_case
from .qualification_owner import model_flags
from .qualification_fault import run_fault
from .qualification_owner_checks import run_owner_checks
from .qualification_processes import recovery,launch,child_arguments

def native_receipts(output):
    rows=[]
    for p in sorted(Path(output).rglob("RECEIPT.json")):
        if p.parent.parent.name!="native":continue
        raw=read(p);row=decoded(raw)
        rows.append(dict(path=str(p.relative_to(output)),identity=identity(raw),receipt=row))
    return rows

def full_run(args,source_pin,source_obj,sources,deadline,report):
    output=Path(args.output);inputs=ActualInputs(args.inputs,args.inputs_sha256)
    report["prerequisites"]=prerequisites(inputs)
    bank=PolicyInputs(inputs.root/"policy",inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],DATA_FREEZE)
    rng=torch.get_rng_state().clone();started=time.perf_counter()
    pool=ModelPool(args.repo,bank)
    report["model_load_seconds"]=time.perf_counter()-started
    report["model_family_generation"]=pool.generation
    before_flags=model_flags(pool);report["model_flags_before"]=before_flags
    cases=[];values={};live={};recovered=None
    report["cases"]=cases
    try:
        for index,request in enumerate(REQUESTS):
            bound_time(deadline)
            directory=str(index)+"_ndu"
            result=run_case(pool,bank,request,output/directory,inputs,"ndu",deadline,live)
            complete=result.get("complete") is True
            filename="RESULT.json" if complete else "UNSUPPORTED.json"
            row=dict(directory=directory,request_id=request,policy="ndu",complete=complete,
                result=identity(read(output/directory/filename)))
            cases.append(row)
            write(output/("PROGRESS_"+str(len(cases)).zfill(2)+".json"),dict(cases=list(cases)))
            if not complete:continue
            values[request]=result
            for key in BASELINES:
                directory=str(index)+"_"+key
                fixed=run_case(pool,bank,request,output/directory,inputs,key,deadline,live)
                if canonical(fixed["common_problem"])!=canonical(result["common_problem"]):
                    raise ValueError("explicit same-capture payoff/feasibility projection differs")
                if fixed["bindings"]==result["bindings"]:
                    raise ValueError("independent executors must retain their own full binding")
                cases.append(dict(directory=directory,request_id=request,policy=key,complete=True,
                                  result=identity(read(output/directory/"RESULT.json"))))
                write(output/("PROGRESS_"+str(len(cases)).zfill(2)+".json"),dict(cases=list(cases)))
        if REQUESTS[0] in values:
            live["stage"]="recovery";recovered=recovery(args,inputs,output,values[REQUESTS[0]],deadline)
        report["recovery"]=recovered
        live["stage"]="owner_guards"
        owner_checks=run_owner_checks(pool,bank,REQUESTS[0],output/"owner_guards",inputs,deadline)
        report["owner_guard_count"]=len(owner_checks["records"])
        live["stage"]="paid_native_failure"
        fault=run_fault(pool,bank,REQUESTS[0],output/"charged_native_failure",inputs,deadline)
        report["charged_native_failure"]=dict(passed=fault["passed"],native_attempts=fault["actual_native_attempts"],
                                             failed_total_native_work=None)
        pool.verify_unchanged()
        if not torch.equal(rng,torch.get_rng_state()):raise ValueError("all frozen-model inference preserved RNG")
        write(output/"POLICY_READ_LOG.json",dict(reads=bank.read_log,
            feature_verifications=bank.feature_verifications,
            feature_verification_host_seconds=bank.feature_verification_seconds,
            current_future_values_read=False))
        write(output/"POLICY_INPUT_AFTER.json",bank.verify_unchanged())
        seal,seal_pin=seal_choices(output,cases,recovered,source_pin)
        report["selection_seal"]=seal_pin
        # No reference imports or roots occur before the complete immutable selection seal.
        live["stage"]="independent_numeric"
        from .qualification_numeric import audit_numeric
        numeric,fixture=audit_numeric(output,seal_pin,inputs.path("train_bank.json"),inputs.pin_for("train_bank.json"))
        report["numeric"]=dict(passed=numeric["passed"],cases_checked=numeric["cases_checked"],
            ten_plan_checks=numeric["ten_plan_checks"],k_zero_checks=numeric["k_zero_checks"],
            maximum_decimal_residual=numeric["maximum_decimal_residual"],
            report=identity(read(output/"NUMERIC_REVIEW.json")))
        guards=None
        if fixture is not None:
            live["stage"]="pure_interface_guards"
            from .qualification_rejections import run_rejections
            from .qualification_meter import Meter
            actual,value,group,raw_output,input_raw=fixture
            monitor=Meter(live["session"],deadline,output/"postseal_model_monitor")
            guard_primary=None
            try:
                def observe():
                    views={}
                    for item in cases:
                        path=output/item["directory"]/"owner.sqlite3"
                        state=JointOwner(path).inspect("conditional")
                        views[item["directory"]]=identity(canonical(state))
                    return dict(owners=views,physical_meter=monitor.totals(),
                        native_receipt_identities={r["path"]:r["identity"] for r in native_receipts(output)},
                        model_parameters=pool.parameter_digests(),model_flags=model_flags(pool),
                        rng_sha256=identity(bytes(torch.get_rng_state().tolist()))["sha256"])
                bank_value=decoded(inputs.load("train_bank.json"))
                pins=dict(model_generation=pool.generation,collector_sha=DATA_FREEZE,scorer_sha=DATA_FREEZE,
                    contract_sha="d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69")
                guards=run_rejections(bank_value,pins,actual,value,group,raw_output,observe,output/"interface_guards")
            except BaseException as error:
                guard_primary=error;raise
            finally:
                try:monitor.close()
                except BaseException:
                    if guard_primary is None:raise
        report["interface_guard_count"]=0 if guards is None else len(guards["records"])
        live["stage"]="isolated_terminal_scoring"
        entry=Path(__file__).with_name("qualify_selector.py")
        argv=child_arguments(args,"score",output)+["--inputs",str(inputs.root),
            "--inputs-sha256",args.inputs_sha256,"--selection-seal-sha256",seal_pin["sha256"]]
        score_child=launch(entry,argv,"terminal_score",output,deadline,120)
        if score_child["returncode"]!=0:raise ValueError("isolated actual-prefix terminal scoring failed")
        scored=decoded(read(output/"TERMINAL_AUDIT.json"))
        receipts=native_receipts(output)
        physical={axis:0 for axis in ("dense_macs","neural_calls","events")}
        for item in cases:
            if item["complete"]:
                row=decoded(read(output/item["directory"]/"RESULT.json",item["result"]))
                for axis in physical:physical[axis]+=row["actual_physical"][axis]
        if recovered:
            for axis in physical:physical[axis]+=recovered["physical"][axis]
        expected_calls=2*len(values)+(0 if recovered is None else recovered["native_calls"])+1
        if (len(receipts)!=expected_calls or not all(r["receipt"]["started"] is True for r in receipts)
                or len(receipts)>11 or physical["neural_calls"]>162):
            raise ValueError("complete actual native and original neural call caps")
        after_parameters=pool.parameter_digests();after_flags=model_flags(pool)
        rng_unchanged=torch.equal(rng,torch.get_rng_state())
        gates=dict(four_fixed_requests_supported=len(values)==4,
            frozen_parameters=after_parameters==pool.before_parameters,
            frozen_flags=after_flags==before_flags,rng_unchanged=rng_unchanged,
            real_prefix_owner_and_costs=True,numeric_intervals=numeric["passed"],
            all_requested_numeric_cases=numeric["cases_checked"]==len(values)+(1 if recovered else 0),
            owner_rejections=owner_checks["passed"],
            pure_rejections=guards is not None and guards["passed"],
            recovery=recovered is not None and recovered["passed"],
            charged_native_failure=fault["passed"],terminal_scoring=scored["passed"])
        report.update(execution_complete=True,passed=all(gates.values()),gates=gates,
            supported_requests=len(values),unsupported_requests=4-len(values),
            coverage_complete=len(values)==4 and recovered is not None,
            physical=physical,actual_native_attempts=len(receipts),native_receipts=receipts,
            maximum_native_attempts=11,maximum_neural_calls=162,
            all_sources_after=check_after(sources),all_inputs_after=inputs.verify_all_after_seal(),
            all_sealed_files_after=verify_seal_files(output,seal),
            model_parameters_unchanged=after_parameters==pool.before_parameters,
            model_flags_after=after_flags,model_flags_unchanged=after_flags==before_flags,
            rng_unchanged=rng_unchanged,
            terminal_audit=identity(read(output/"TERMINAL_AUDIT.json")),
            comparisons=scored["comparisons"],positive_advantage_required=False,
            independent_conditional_calibration_bound=None,training_updates=0)
        return 0 if report["passed"] else 1
    except BaseException as error:
        preserve_failure(output/"FULL_FAILED.json",error,{
            "report":lambda:report,"live":lambda:{k:v for k,v in live.items() if k not in ("session","meter")},
            "owner":lambda:None if live.get("session") is None else live["session"].view(),
            "physical":lambda:None if live.get("meter") is None else live["meter"].totals(),
            "native":lambda:native_receipts(output)})
        raise
