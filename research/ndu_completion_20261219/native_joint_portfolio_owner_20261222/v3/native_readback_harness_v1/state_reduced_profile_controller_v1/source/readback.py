"""Consume the existing six prepared inputs with bounded streams; no solver rerun."""
import json
import os
from pathlib import Path
import sys
import traceback
from control_common import (BASE,ROOT,OWN,BUDGETS,need,identity,read_json,source_and_auth,
    locks,open_phase,git_check,receipt_and_binary,PROFILE,PROFILE_SHA,ADMISSION,ADMISSION_SHA)
from prerequisites import checked_manifest
CASES=("v3_adaptive_original","v3_clean_original","v3_committed_text_original",
       "v3_fee_variant","deterministic_gain","tiny_positive_gap")


def main():
    need(len(sys.argv)==2 and sys.argv[1] == "state_id","FIXED_READBACK_STAGE")
    stage,phase=sys.argv[1],"readback_"+sys.argv[1]
    auth,source_sha,config,manifest,prepared,bp,isolation,helpers=source_and_auth(phase)
    fd,logdir,guard,isolate_evidence=open_phase(phase,auth,source_sha,bp,isolation)
    try:
        cases,commands,evidence,failure,secondary=[],[],dict(isolation=isolate_evidence),None,[]
        try:
            receipt,binary=receipt_and_binary(auth,stage,source_sha)
            need(receipt["source_manifest_sha256"]==config["harness_manifest"]["sha256"]
                 and receipt["prepared_sha256"]==config["prepared"]["sha256"]
                 and receipt["native_commit"]==config["native_commit"] and receipt["toolchain"]=="1.96.0",
                 "HARNESS_COMPILE_IDENTITY")
            evidence["binary_before"]=identity(binary)
            evidence["native_before"]=helpers.native_snapshot(config)
            evidence["locks_before"]=locks(config)
            overrides=helpers.environment(config,ROOT,stage)
            git_check("before",logdir,commands,config,overrides,guard,bp)
            sys.path.insert(0,str(ROOT/"harness"))
            sys.path.insert(0,str(BASE/"source"))
            import bridge_io
            import readback_process
            need(Path(bridge_io.__file__).resolve()==ROOT/"harness/bridge_io.py"
                 and Path(readback_process.__file__).resolve()==BASE/"source/readback_process.py"
                 and tuple(bridge_io.CASES)==CASES,"PINNED_READBACK_HELPERS")
            pins={r["path"]:r for r in prepared["files"]}
            def pinned(relative):
                path=ROOT/"harness/prepared_v1"/relative
                actual=identity(path)
                need(actual["bytes"]==pins[relative]["bytes"]
                     and actual["sha256"]==pins[relative]["sha256"],"PREPARED_INPUT_PIN")
                return path
            for case in CASES:
                if failure is not None:
                    cases.append(dict(case=case,status="not_run_due_prior_failure"))
                    continue
                row=dict(case=case,status="failed",launch_status="not_requested")
                try:
                    input_path=pinned("cases/"+case+"/"+stage+".stdin")
                    need(input_path.stat().st_size<=131072,"INPUT_BYTE_LIMIT")
                    binding=read_json(pinned("cases/"+case+"/BINDING.json"))
                    name="case_"+case
                    row["launch_status"]="requested_outcome_pending"
                    command=readback_process.input_command(logdir,name,[str(binary)],ROOT/"harness",
                        overrides,BUDGETS[phase][4],guard,input_path)
                    commands.append(command)
                    row.update(launch_status="child_created" if command["child_created"] else "no_child_created",
                               actual_command=name)
                    need(command["succeeded"] and command["final_postcondition"]["passed"] is True
                         and command["timed_out"] is False and command["streams"]["stderr"]["bytes"]==0,
                         "ACTUAL_NATIVE_PROCESS")
                    stdout=(logdir/(name+".stdout")).read_bytes()
                    verify=bridge_io.target_readback if stage=="core" else bridge_io.state_readback
                    checks=verify(stdout,case,binding["graph"],binding["packet"],binding["producer_manifest_sha256"])
                    row.update(status="readback_verified",checks=checks)
                except Exception as error:
                    failure=dict(type=type(error).__name__,message=str(error),case=case,
                                 traceback=traceback.format_exc())
                    row["failure"]=failure
                cases.append(row)
            git_check("after",logdir,commands,config,overrides,guard,bp)
            helpers.frozen_inputs(config)
            helpers.owned_sources(ROOT,config,manifest,prepared)
            evidence["native_after"]=helpers.native_snapshot(config)
            evidence["locks_after"]=locks(config)
            evidence["binary_after"]=identity(binary)
            need(evidence["native_before"]==evidence["native_after"],"NATIVE_SOURCE_CHANGED")
            need(evidence["locks_before"]==evidence["locks_after"],"LOCK_CHANGED")
            need(evidence["binary_before"]==evidence["binary_after"],"BINARY_CHANGED")
            evidence["sources_after"]={"controller":checked_manifest(BASE,source_sha),
                "profile":checked_manifest(PROFILE,PROFILE_SHA),
                "admission":checked_manifest(ADMISSION,ADMISSION_SHA)}
            evidence["final_storage_before_report"]=guard.scan()
            guard.check()
        except Exception as error:
            item=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
            if failure is None:
                failure=item
            else:
                secondary.append(item)
        completed={r["case"] for r in cases}
        cases.extend(dict(case=c,status="not_run_due_prior_failure") for c in CASES if c not in completed)
        succeeded=failure is None and len(cases)==6 and all(r["status"]=="readback_verified" for r in cases)
        report=dict(schema="hepta.native-build-readback.readback-result.v1",phase=phase,stage=stage,
            controller_source_sha256=source_sha,profile_manifest_sha256=PROFILE_SHA,
            succeeded=succeeded,failure=failure,secondary_failures=secondary,
            cases=cases,actual_commands=commands,evidence=evidence,usage=guard.snapshot(),
            original_rust_tests=0,Cargo_builds=0,outer_H_terminal_still_required=True,
            native_numeric_error_verified=False,full_graph_model_materialized=False,
            actual_backend_verified=False,general_recursive_NDU_closed=False,
            prior_profile_core_readback_used_only_as_precondition=True,
            storage_scope="new owned ROOT only; historical failed target preserved and additional")
        result=bp.write_json(logdir/"RESULT.json",report)
        print(json.dumps(dict(result=result,succeeded=succeeded),sort_keys=True),flush=True)
        if succeeded:
            guard.check()
        return 0 if succeeded else 1

    finally:
        os.close(fd)


if __name__=="__main__":
    sys.exit(main())
