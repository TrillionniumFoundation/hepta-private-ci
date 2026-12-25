"""One published, separately authorized offline external-bin build."""
import json
import os
from pathlib import Path
import stat
import sys
import traceback
from control_common import (BASE,ROOT,OWN,BUDGETS,PROFILE,PROFILE_SHA,ADMISSION,ADMISSION_SHA,
    need,identity,read_json,source_and_auth,locks,open_phase,git_check)
from prerequisites import checked_manifest
from profile_gate import capture_profile,compare_profiles,environment_unchanged,cargo_argv


def main():
    need(len(sys.argv)==2 and sys.argv[1] == "state_id", "FIXED_BUILD_STAGE")
    stage,phase=sys.argv[1],"build_"+sys.argv[1]
    auth,source_sha,config,manifest,prepared,bp,isolation,helpers=source_and_auth(phase)
    fd,logdir,guard,isolate_evidence=open_phase(phase,auth,source_sha,bp,isolation)
    try:
        records,evidence,failure,candidate=[],dict(isolation=isolate_evidence),None,None
        try:
            evidence["prior_failed_build"]=read_json(BASE/"PREREQUISITES.json")["failed_previous_build"]
            evidence["native_before"]=helpers.native_snapshot(config)
            evidence["locks_before"]=locks(config)
            helpers.owned_sources(ROOT,config,manifest,prepared)
            overrides=helpers.environment(config,ROOT,stage)
            git_check("before",logdir,records,config,overrides,guard,bp)
            name="hepta-native-target-readback-reference" if stage=="core" else "hepta-native-state-id-readback-reference"
            binary=ROOT/(stage+"_target")/"debug"/name
            need(not binary.exists(),"NEW_BINARY_REQUIRED")
            argv=cargo_argv(config)
            before,profile_record=capture_profile("profile_before",logdir,config,helpers,guard,bp)
            evidence["profile_before"]=profile_record
            need(before["admitted"] is True,"PROFILE_SOURCE_ADMISSION")
            overrides=before["effective_overrides"]
            environment_unchanged(before)
            guard.check()
            command=bp.command(logdir,"cargo_build",argv,ROOT/"harness/prepared_v1",
                               overrides,BUDGETS[phase][4],guard)
            records.append(command)
            need(command["succeeded"] and command["final_postcondition"]["passed"] is True
                 and command["timed_out"] is False,"ACTUAL_BUILD_FAILED")
            git_check("after",logdir,records,config,overrides,guard,bp)
            helpers.frozen_inputs(config)
            helpers.owned_sources(ROOT,config,manifest,prepared)
            evidence["native_after"]=helpers.native_snapshot(config)
            evidence["locks_after"]=locks(config)
            need(evidence["native_before"]==evidence["native_after"],"NATIVE_SOURCE_CHANGED")
            need(evidence["locks_before"]==evidence["locks_after"],"EXTERNAL_LOCK_CHANGED")
            need(stat.S_ISREG(binary.stat(follow_symlinks=False).st_mode)
                 and os.access(binary,os.X_OK),"BUILT_EXECUTABLE_REQUIRED")
            evidence["binary"]=identity(binary)
            after,profile_record=capture_profile("profile_after",logdir,config,helpers,guard,bp)
            evidence["profile_after"]=profile_record
            compare_profiles(before,after)
            evidence["profile_sources_unchanged"]=True
            evidence["sources_after"]={"controller":checked_manifest(BASE,source_sha),
                "profile":checked_manifest(PROFILE,PROFILE_SHA),
                "admission":checked_manifest(ADMISSION,ADMISSION_SHA)}
            evidence["final_storage_before_report"]=guard.scan()
            guard.check()
            candidate=dict(schema="hepta.native-readback.compile-receipt.pending.v1",stage=stage,
                exit_code=0,binary_path=str(binary),binary_sha256=evidence["binary"]["sha256"],
                binary_bytes=evidence["binary"]["bytes"],source_manifest_sha256=config["harness_manifest"]["sha256"],
                prepared_sha256=config["prepared"]["sha256"],native_commit=config["native_commit"],
                toolchain="1.96.0",tests_executed=False,locked_dependency_identity_verified=True,
                native_sources_unchanged=True,controller_source_sha256=source_sha,
                profile_manifest_sha256=PROFILE_SHA,profile_sources_unchanged=True,
                profile_before_sha256=evidence["profile_before"]["private"]["sha256"],
                profile_after_sha256=evidence["profile_after"]["private"]["sha256"])
        except Exception as error:
            failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        report=dict(schema="hepta.native-build-readback.build-result.v1",phase=phase,stage=stage,
            controller_source_sha256=source_sha,profile_manifest_sha256=PROFILE_SHA,
            succeeded=failure is None,failure=failure,
            actual_commands=records,evidence=evidence,usage=guard.snapshot(),
            compile_receipt_pending_outer_h=candidate,outer_H_terminal_still_required=True,
            original_rust_tests=0,Native_harness_runs=0,network_downloads=0,
            native_numeric_error_verified=False,actual_backend_verified=False,
            prior_profile_compile_inherited=False,
            storage_scope="new owned ROOT only; historical failed target preserved and additional")
        item=bp.write_json(logdir/"RESULT.json",report)
        print(json.dumps(dict(result=item,succeeded=report["succeeded"]),sort_keys=True),flush=True)
        if report["succeeded"]:
            guard.check()
        return 0 if report["succeeded"] else 1

    finally:
        os.close(fd)


if __name__=="__main__":
    sys.exit(main())
