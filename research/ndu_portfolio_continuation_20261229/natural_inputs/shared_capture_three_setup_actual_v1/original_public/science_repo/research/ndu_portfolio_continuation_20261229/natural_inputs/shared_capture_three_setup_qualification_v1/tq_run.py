"""One bounded three-member qualification. Later numbers cannot alter earlier choices."""
from pathlib import Path
import sys,time
import torch
from shared_capture_conditional_data_v1.capture_registry import ModelPool
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
from .tq_contract import *
from .tq_io import read,write,identity,canonical,decoded,check_after,bound_time,preserve_failure,deep
from .tq_inputs import Inputs
from .tq_session import model_flags
from .tq_evidence import Evidence
from .tq_cases import run_case
from .tq_processes import recovery
from .tq_faults import run_fault
from .tq_seal import seal,verify,inventory

def native_receipts(output):
    rows=[]
    for path in sorted(Path(output).rglob("RECEIPT.json")):
        if path.parent.parent.name!="native":continue
        raw=read(path);receipt=decoded(raw)
        rows.append(dict(path=str(path.relative_to(output)),identity=identity(raw),receipt=receipt))
    return rows

def common_output_prefix(fixed,other):
    left={(r["kind"],r["frame"]):r for r in fixed["output"]["entries"]}
    fields=("shape","encoding","bytes","sha256")
    return all((r["kind"],r["frame"]) in left and all(r[k]==left[(r["kind"],r["frame"])][k] for k in fields)
               for r in other["output"]["entries"])

def full_run(args,source_pin,source_obj,sources,deadline,report):
    output=Path(args.output);inputs=Inputs(args.inputs,args.inputs_sha256)
    report["prerequisites"]=inputs.prerequisites()
    input_before=inputs.verify_all_after_seal()
    write(output/"INPUT_BEFORE.json",input_before)
    report["input_preflight_scope"]="byte identities only; no future target decoding or policy exposure"
    fixtures=Evidence(output/"structural_checks",deadline);cases=[];faults=[];report.update(cases=cases,faults=faults)
    live={};pool=None;started=time.perf_counter()
    try:
        from .tq_prefix import run as prefix_tests
        from .tq_storage import run_owner,run_envelopes,run_codec
        prefix_tests(fixtures);scope,t=run_owner(fixtures,output/"owner_fixtures")
        run_envelopes(fixtures,scope,t);run_codec(fixtures)
        structural=fixtures.summary()
        if structural["count"]!=68 or structural["rejections"]!=48 or not structural["passed"]:
            raise ValueError("predeclared 20 pure +22 owner +3 prefix +23 codec qualifications")
        report["structural_checks"]=structural;write(output/"STRUCTURAL_SUMMARY.json",structural)
        bank=PolicyInputs(inputs.root/"policy",inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],DATA_SOURCE_SHA)
        load_start=time.perf_counter();before_rng=identity(bytes(torch.get_rng_state().tolist()))
        pool=ModelPool(args.repo,bank)
        report.update(model_load_seconds=time.perf_counter()-load_start,model_family_generation=pool.generation,
            model_load_rng_before=before_rng,model_load_rng_after=identity(bytes(torch.get_rng_state().tolist())))
        rng=torch.get_rng_state().clone();flags=model_flags(pool);results=[]
        from .tq_value_checks import run_values
        value_checks={}
        def guards(session,meter,directory):
            start=time.perf_counter();result=run_values(session,meter,directory,deadline)
            result["qualification_only_wall_seconds"]=time.perf_counter()-start;value_checks.update(result)
        for index,policy in enumerate(POLICIES):
            name="ordinary_"+str(index)
            result=run_case(pool,bank,REQUEST,output/name,inputs,policy,deadline,live,
                guards if index==1 else None)
            results.append(result);cases.append(dict(directory=name,result=identity(read(output/name/"RESULT.json"))))
            write(output/("PATH_COMPLETE_"+str(index)+".json"),cases[-1])
        if (results[0]["common_problem"]!=results[1]["common_problem"] or results[0]["bindings"]==results[1]["bindings"]
                or not common_output_prefix(results[0],results[1])):
            raise ValueError("same task, honest different executor Binding, identical actual common outputs")
        report["value_rejections"]=value_checks
        if (value_checks["count"]!=25 or value_checks["rejections"]!=25 or value_checks["passed"] is not True):
            raise ValueError("all twenty-five value/query/current-owner refusals")
        recovered,recovery_gate=recovery(args,inputs,output,results[1],deadline)
        results.append(recovered);cases.append(dict(directory="recovery",result=identity(read(output/"recovery"/"RESULT.json"))))
        report["recovery"]=recovery_gate
        fault_results=[]
        for kind in ("bank_identity","malformed_native","post_w_persistence","post_video_stem"):
            bound_time(deadline);name="fault_"+kind
            row=run_fault(pool,bank,REQUEST,output/name,inputs,deadline,kind);fault_results.append(row)
            faults.append(dict(kind=kind,directory=name,result=identity(read(output/name/"FAULT_GATE.json"))))
            write(output/("FAULT_COMPLETE_"+kind+".json"),faults[-1])
        pool.verify_unchanged();bank.verify_unchanged()
        if model_flags(pool)!=flags or not torch.equal(rng,torch.get_rng_state()):
            raise ValueError("all inference, failures and guards preserve main-process parameters/flags/RNG")
        observed=native_receipts(output)
        totals={a:sum(r["actual_physical"][a] for r in results)+sum(r["actual_physical"][a] for r in fault_results)
                for a in AXES[:3]}
        logical=sum(r["logical_output_bytes"] for r in results)
        if (len(observed)>MAX_NATIVE_ATTEMPTS or sum(r["receipt"]["started"] is True for r in observed)!=len(observed)
                or totals["neural_calls"]>MAX_NEURAL_ROOTS or totals["dense_macs"]>MAX_DENSE_MACS
                or totals["events"]>MAX_BLOCK_EVENTS or logical>MAX_LOGICAL_OUTPUT_BYTES):
            raise ValueError("predeclared total actual native/model/output cap")
        expected=2+2*results[1]["value"]["native_successful_calls"]
        if len(observed)!=expected:raise ValueError("unique native invocation accounting, not repeated history sums")
        if sum(r["receipt"]["returncode"]==0 for r in observed)!=len(observed)-1:
            raise ValueError("one actual malformed process failure; post-W persistence fault has native exit0")
        report.update(unique_native_receipts=observed,actual_totals=totals,logical_output_bytes=logical,
            unique_native_invocations=len(observed),failed_native_work_unknown_attempts=1,
            total_native_work_including_failed_attempt=None,model_loading_and_host_work_not_zero=True)
        if any(k.endswith("qualification_reference") or k.endswith("tq_numeric") for k in sys.modules):
            raise ValueError("independent oracle imported before all choices and failures sealed")
        source_after=check_after(sources)
        write(output/"SOURCE_PRE_SEAL.json",source_after)
        input_after=inputs.verify_all_after_seal()
        if input_after!=input_before:raise ValueError("same complete actual input inventory before and after")
        write(output/"INPUT_PRE_SEAL.json",input_after)
        sealed,sealed_pin=seal(output,cases,faults);report["selection_seal"]=sealed_pin
        def observe():
            selected={n:p for n,p in sealed["files"].items() if n.endswith(".sqlite3") or "/native/" in n}
            return deep(dict(files={n:identity(read(output/n,p,empty=True)) for n,p in selected.items()},
                native_invocations=len(native_receipts(output)),parameters=pool.parameter_digests(),
                flags=model_flags(pool),rng=identity(bytes(torch.get_rng_state().tolist()))))
        from .tq_native_rejections import run as native_rejections
        report["native_result_rejections"]=native_rejections(output,sealed,inputs,observe,deadline)
        n=report["native_result_rejections"]
        if n["count"]!=9 or n["rejections"]!=9 or n["passed"] is not True:
            raise ValueError("all nine actual-group parser refusals")
        from .tq_numeric import run as numeric
        report["numeric_review_summary"]=numeric(output,sealed_pin,inputs)
        report["numeric_review_summary"]={k:v for k,v in report["numeric_review_summary"].items()
            if k not in ("roots","groups","checks")}
        report["original_seal_readback"]=verify(output,sealed)
        final_files=inventory(output)
        report.update(final_files_count=len(final_files),final_retained_bytes=sum(p["bytes"] for p in final_files.values()),
            source_and_input_after=check_after({**sources,**input_after}),fixed_capture=REQUEST,
            core_functionality_passed=True,empirical_value_precision_passed=True,
            analytical_branch_observed=results[1]["value"]["route"]=="analytic_direct",
            one_native_branch_observed=results[1]["value"]["route"]=="one_native",
            complete_algorithm_branch_coverage=False,missing_branch_is_not_replaced=True,
            complete_measured_host_cost_ticks=None,net_value_in_measured_cost_units=None,
            logical_forward_calls_are_not_total_CPU_work=True,passed=True,execution_complete=True,
            main_work_seconds=time.perf_counter()-started)
        report["missing_algorithm_branches"]=[k for k,seen in
            (("analytic_direct",report["analytical_branch_observed"]),("one_native",report["one_native_branch_observed"])) if not seen]
        return 0
    except BaseException as error:
        preserve_failure(output/"FAILED.json",error,{"report":lambda:report,"live":lambda:{
            k:v for k,v in live.items() if k not in ("session","meter")},
            "session":lambda:None if live.get("session") is None else live["session"].view(),
            "native":lambda:[] if live.get("session") is None else live["session"].native_history(),
            "meter":lambda:None if live.get("meter") is None else live["meter"].totals(),
            "structural_partial":fixtures.summary});raise
